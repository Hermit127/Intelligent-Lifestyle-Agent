"""
智能出行助手 API
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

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
    - 支持景点推荐模式 (attraction_mode: explorer/normal/balanced)
        * explorer: 尝鲜模式（新景点、小众景点）
        * normal: 普通模式（根据用户偏好推荐）
        * balanced: 平衡模式（一部分新景点一部分偏好景点）
    """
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
            attraction_mode=request.attraction_mode or "balanced",
            learning_mode=learning_mode,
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
    result = await db.execute(
        select(TravelPlan)
        .where(TravelPlan.user_id == user_id)
        .order_by(desc(TravelPlan.created_at))
        .offset(offset)
        .limit(limit)
    )
    plans = result.scalars().all()
    
    # 转换 JSON 字段
    import json
    history_list = []
    for plan in plans:
        history_list.append({
            "id": plan.id,
            "title": plan.title,
            "destination": plan.destination,
            "start_date": plan.start_date,
            "end_date": plan.end_date,
            "itinerary": json.loads(plan.itinerary) if plan.itinerary else [],
            "tokens_used": plan.tokens_used,
            "is_saved_locally": bool(plan.is_saved_locally),
            "created_at": plan.created_at,
        })
    
    return history_list


@router.get("/{plan_id}", response_model=TravelPlanResponse)
async def get_travel_plan_detail(
    plan_id: int,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取旅游规划详情"""
    import json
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
    
    # 解析 JSON 数据
    itinerary = json.loads(plan.itinerary) if plan.itinerary else []
    weather_info = json.loads(plan.weather_info) if plan.weather_info else {}
    route_info_data = json.loads(plan.route_info) if plan.route_info else {}
    
    return TravelPlanResponse(
        success=True,
        plan_id=plan.id,
        title=plan.title,
        destination=plan.destination,
        itinerary=itinerary,
        weather_summary=weather_info.get("summary"),
        route_info=route_info_data.get("summary"),
        estimated_cost="预计花费：500-800元/人",
        tips=[
            "建议提前预订景点门票",
            "携带防晒用品",
            "注意交通高峰期"
        ],
        tokens_used=plan.tokens_used,
        remaining_balance=0,  # 历史记录不显示余额
        weather_forecast=None,
        has_dual_plan=False,
        current_plan_type="sunny",
        map_config=None,
        attractions=None,
        route=None,
        real_time_weather=None,
        timeline=None,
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
