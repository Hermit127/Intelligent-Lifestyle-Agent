"""
智能出行助手 API
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.constants.modes import UnifiedMode, normalize_mode
from app.db.session import get_db
from app.models.travel import TravelPlan
from app.schemas.travel import TravelPlanRequest, TravelPlanResponse, TravelPlanHistory
from app.core.security import get_current_user_id
from app.services.travel.plan_handler import create_travel_plan_for_user

router = APIRouter()


@router.post("/plan", response_model=TravelPlanResponse)
async def create_travel_plan(
    request: TravelPlanRequest,
    learning_mode: bool = False,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """
    创建旅游规划
    - 扣除 50 Tokens（双方案扣除 100 Tokens）
    - 支持学习模式 (learning_mode=true)
    - 支持方案选择 (plan_type: auto/sunny/rainy/both)
    - 支持统一模式 (mode: conservative/standard/exploratory)
    - 兼容旧参数 attraction_mode: explorer/normal/balanced
    """
    try:
        normalized_mode = normalize_mode(
            request.mode or request.attraction_mode,
            default=UnifiedMode.STANDARD,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    try:
        data = await create_travel_plan_for_user(
            user_id,
            db,
            text_input=request.text_input,
            voice_input=request.voice_input,
            destination=request.destination,
            start_date=request.start_date,
            end_date=request.end_date,
            days=request.days,
            preferences=request.preferences,
            plan_type=request.plan_type or "auto",
            mode=normalized_mode.value,
            learning_mode=learning_mode,
            constraint_set=request.constraint_set,
        )
        return TravelPlanResponse(**data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"规划生成或保存失败: {str(e)}",
        )


@router.get("/history", response_model=List[TravelPlanHistory])
async def get_travel_history(
    limit: int = 10,
    offset: int = 0,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取旅游规划历史（支持分页）"""
    import json
    
    result = await db.execute(
        select(TravelPlan)
        .where(TravelPlan.user_id == user_id)
        .order_by(desc(TravelPlan.created_at))
        .offset(offset)
        .limit(limit)
    )
    plans = result.scalars().all()
    
    # 转换为列表并返回
    history_list = []
    for plan in plans:
        try:
            # 安全地解析 itinerary JSON
            itinerary_data = []
            if plan.itinerary:
                try:
                    parsed = json.loads(plan.itinerary)
                    itinerary_data = parsed if isinstance(parsed, list) else [parsed]
                except (json.JSONDecodeError, ValueError):
                    # JSON 解析失败时使用空列表
                    itinerary_data = []
            
            history_list.append({
                "id": plan.id,
                "title": plan.title,
                "destination": plan.destination,
                "start_date": plan.start_date,
                "end_date": plan.end_date,
                "itinerary": itinerary_data,
                "tokens_used": plan.tokens_used,
                "is_saved_locally": bool(plan.is_saved_locally),
                "created_at": plan.created_at,
            })
        except Exception as e:
            # 跳过有问题的记录
            continue
    
    return history_list


@router.get("/{plan_id}", response_model=TravelPlanResponse)
async def get_travel_plan_detail(
    plan_id: int,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取旅游规划详情"""
    import json

    def _safe_json_load(raw_value, default):
        if not raw_value:
            return default
        try:
            return json.loads(raw_value)
        except Exception:
            return default

    result = await db.execute(
        select(TravelPlan)
        .where(TravelPlan.id == plan_id, TravelPlan.user_id == user_id)
    )
    plan = result.scalar_one_or_none()
    
    if not plan:
        exists = await db.execute(select(TravelPlan).where(TravelPlan.id == plan_id))
        if exists.scalar_one_or_none():
            detail_msg = f"权限错误：记录 {plan_id} 不属于用户 {user_id}"
        else:
            detail_msg = f"记录 {plan_id} 在数据库中不存在"
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="规划不存在"
        )
    
    # 解析 JSON 数据（兼容历史旧结构）
    itinerary = _safe_json_load(plan.itinerary, [])
    weather_info = _safe_json_load(plan.weather_info, {})
    route_info_data = _safe_json_load(plan.route_info, {})

    mode_value = weather_info.get("mode") or UnifiedMode.STANDARD.value
    try:
        normalized_mode = normalize_mode(mode_value, default=UnifiedMode.STANDARD)
    except Exception:
        normalized_mode = UnifiedMode.STANDARD

    planning_snapshot = weather_info.get("planning_snapshot")
    if not planning_snapshot:
        planning_snapshot = {
            "protocol_version": "v1",
            "domain": "travel",
            "mode": normalized_mode.value,
            "headline": plan.title,
            "summary": weather_info.get("summary"),
            "sections": [
                {
                    "key": "itinerary",
                    "title": "行程安排",
                    "items": [
                        {
                            "id": item.get("date") or str(idx + 1),
                            "item_type": "day_itinerary",
                            "title": item.get("day_title", ""),
                            "summary": item.get("weather"),
                            "payload": item,
                        }
                        for idx, item in enumerate(itinerary)
                    ],
                }
            ],
            "metrics": [],
            "notices": [],
            "extras": {},
        }

    reasoning_snapshot = weather_info.get("reasoning_snapshot")
    if not reasoning_snapshot:
        summary = weather_info.get("summary")
        reasoning_snapshot = {
            "protocol_version": "v1",
            "mode": normalized_mode.value,
            "granularity": "compact",
            "summary": summary,
            "decision_tags": ["history_replay"],
            "key_factors": [],
            "steps": [summary] if summary else [],
            "alternatives": [],
        }

    replan_info = weather_info.get("replan") or {}
    switch_conditions = weather_info.get("switch_conditions") or replan_info.get("switch_conditions") or []
    weather_impacted_items = weather_info.get("weather_impacted_items") or replan_info.get("weather_impacted_items") or []
    primary_plan = weather_info.get("primary_plan") or replan_info.get("primary_plan")
    alternate_weather_plan = weather_info.get("alternate_weather_plan") or replan_info.get("alternate_weather_plan")
    has_dual_plan = bool(weather_info.get("has_dual_plan") or alternate_weather_plan)

    route_summary = (
        route_info_data.get("summary")
        or (route_info_data.get("route") or {}).get("summary")
        or "路线信息暂无"
    )
    
    return TravelPlanResponse(
        success=True,
        protocol_version="v1",
        mode=normalized_mode,
        planning=planning_snapshot,
        reasoning=reasoning_snapshot,
        plan_id=plan.id,
        title=plan.title,
        destination=plan.destination,
        itinerary=itinerary,
        weather_summary=weather_info.get("summary"),
        route_info=route_summary,
        estimated_cost=weather_info.get("cost_estimate") or "预计花费待确认",
        tips=weather_info.get("tips_snapshot") or ["建议提前预订景点门票", "注意交通高峰期"],
        tokens_used=plan.tokens_used,
        remaining_balance=0,  # 历史记录不显示余额
        weather_forecast=weather_info.get("forecast"),
        has_dual_plan=has_dual_plan,
        sunny_plan=weather_info.get("sunny_plan"),
        rainy_plan=weather_info.get("rainy_plan"),
        current_plan_type=weather_info.get("current_plan_type", "sunny"),
        map_config=route_info_data.get("map_config"),
        attractions=route_info_data.get("attractions"),
        route=route_info_data.get("route"),
        real_time_weather=route_info_data.get("real_time_weather"),
        timeline=route_info_data.get("timeline"),
        constraint_set=weather_info.get("constraint_set"),
        best_plan=weather_info.get("best_plan"),
        secondary_plan=weather_info.get("secondary_plan"),
        rejected_plans=weather_info.get("rejected_plans") or [],
        primary_plan=primary_plan,
        alternate_weather_plan=alternate_weather_plan,
        switch_conditions=switch_conditions,
        weather_impacted_items=weather_impacted_items,
        recommended_area_to_stay=route_info_data.get("recommended_area_to_stay"),
        meal_spot_insertions=route_info_data.get("meal_spot_insertions") or [],
        travel_dining_balance_notes=route_info_data.get("travel_dining_balance_notes") or [],
        weather_context=route_info_data.get("weather_context"),
    )


@router.put("/{plan_id}/save-locally")
async def mark_as_saved_locally(
    plan_id: int,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """标记行程已保存到本地"""
    result = await db.execute(
        select(TravelPlan)
        .where(TravelPlan.id == plan_id, TravelPlan.user_id == user_id)
    )
    plan = result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="规划不存在"
        )
    
    plan.is_saved_locally = 1
    await db.commit()
    
    return {"success": True, "message": "已标记为本地保存"}


@router.delete("/{plan_id}")
async def delete_travel_plan(
    plan_id: int,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """删除旅游规划记录"""
    result = await db.execute(
        select(TravelPlan)
        .where(TravelPlan.id == plan_id, TravelPlan.user_id == user_id)
    )
    plan = result.scalar_one_or_none()

    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="规划不存在"
        )

    await db.delete(plan)
    await db.commit()

    return {"success": True, "message": "规划已删除"}
