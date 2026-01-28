"""
智能出行助手 API
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.db.session import get_db
from app.models.user import User, TokenRecord
from app.models.travel import TravelPlan
from app.schemas.travel import TravelPlanRequest, TravelPlanResponse, TravelPlanHistory
from app.core.security import get_current_user_id
from app.services.travel.travel_service import TravelService
from app.core.config import settings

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
    # 获取用户信息
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 检查 Token 余额
    if user.token_balance < settings.TOKEN_TRAVEL_PLANNING:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Token 余额不足，需要 {settings.TOKEN_TRAVEL_PLANNING} Tokens"
        )
    
    # 调用 AI 服务生成规划
    travel_service = TravelService()
    try:
        plan_result = await travel_service.generate_plan(
            voice_input=request.voice_input,
            text_input=request.text_input,
            destination=request.destination,
            start_date=request.start_date,
            end_date=request.end_date,
            days=request.days,  # 新增:旅游天数
            preferences=request.preferences,
            learning_mode=learning_mode,
            plan_type=request.plan_type or "auto",
            attraction_mode=request.attraction_mode or "balanced",  # 新增景点推荐模式
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"规划生成失败: {str(e)}"
        )
    
    # 计算Token消费（双方案加倍）
    token_cost = settings.TOKEN_TRAVEL_PLANNING
    if plan_result.get("has_dual_plan", False):
        token_cost = settings.TOKEN_TRAVEL_PLANNING * 2
    
    # 扣除 Token 并记录（添加事务保护）
    try:
        user.token_balance -= token_cost
        
        # 记录消费
        plan_desc = f"旅游规划 - {plan_result['destination']}"
        if plan_result.get("has_dual_plan", False):
            plan_desc += "（双方案）"
        
        token_record = TokenRecord(
            user_id=user.id,
            amount=-token_cost,
            balance_after=user.token_balance,
            transaction_type="travel_planning",
            description=plan_desc
        )
        db.add(token_record)
        
        # 保存规划记录
        travel_plan = TravelPlan(
            user_id=user.id,
            title=plan_result["title"],
            destination=plan_result["destination"],
            start_date=request.start_date,
            end_date=request.end_date,
            user_input=request.voice_input or request.text_input,
            itinerary=plan_result["itinerary_json"],
            weather_info=plan_result.get("weather_json"),
            route_info=plan_result.get("route_json"),
            ticket_links=plan_result.get("tickets_json"),
            tokens_used=token_cost,
        )
        db.add(travel_plan)
        await db.commit()
        await db.refresh(travel_plan)
        
        return TravelPlanResponse(
            success=True,
            plan_id=travel_plan.id,
            title=plan_result["title"],
            destination=plan_result["destination"],
            itinerary=plan_result["itinerary"],
            weather_summary=plan_result.get("weather_summary"),
            route_info=plan_result.get("route_summary"),
            estimated_cost=plan_result.get("cost_estimate"),
            tips=plan_result.get("tips"),
            tokens_used=token_cost,
            remaining_balance=user.token_balance,
            
            # 天气相关
            weather_forecast=plan_result.get("weather_forecast"),
            has_dual_plan=plan_result.get("has_dual_plan", False),
            sunny_plan=plan_result.get("sunny_plan"),
            rainy_plan=plan_result.get("rainy_plan"),
            current_plan_type=plan_result.get("current_plan_type", "sunny"),
            
            # 学习模式相关
            learning_insights=plan_result.get("learning_insights"),
            is_learning_mode=plan_result.get("is_learning_mode", False),
            
            # 新增地图相关
            map_config=plan_result.get("map_config"),
            attractions=plan_result.get("attractions"),
            route=plan_result.get("route"),
            real_time_weather=plan_result.get("real_time_weather"),
            
            # 新增时间轴
            timeline=plan_result.get("timeline"),
        )
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"保存规划记录失败: {str(e)}"
        )


@router.get("/history", response_model=List[TravelPlanHistory])
async def get_travel_history(
    limit: int = 10,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取旅游规划历史"""
    result = await db.execute(
        select(TravelPlan)
        .where(TravelPlan.user_id == user_id)
        .order_by(desc(TravelPlan.created_at))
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
