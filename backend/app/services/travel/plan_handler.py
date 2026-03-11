"""
创建旅游规划并持久化，供出行 API 与语音助手复用。
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.travel import TravelPlan
from app.models.user import User, TokenRecord
from app.schemas.travel import TravelPlanResponse
from app.services.travel.travel_service import TravelService
from app.services.user.user_context_service import UserContextService
from app.services.user.ai_client import DeepSeekClient


async def create_travel_plan_for_user(
    user_id: int,
    db: AsyncSession,
    *,
    text_input: Optional[str] = None,
    voice_input: Optional[str] = None,
    destination: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    days: Optional[int] = None,
    preferences: Optional[List[str]] = None,
    plan_type: str = "auto",
    attraction_mode: str = "balanced",
    learning_mode: bool = False,
) -> Dict[str, Any]:
    """
    生成规划、扣 Token、落库，返回可直接构造 TravelPlanResponse 的字典。
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )
    if user.token_balance < settings.TOKEN_TRAVEL_PLANNING:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Token 余额不足，需要 {settings.TOKEN_TRAVEL_PLANNING} Tokens",
        )
    # 根据用户自定义 AI 配置构建客户端
    ds_client = await DeepSeekClient.from_user_config(user_id, db)
    svc = TravelService(deepseek_client=ds_client)
    # 构建用户个性化上下文 (RAG)
    user_ctx = await UserContextService.build_travel_context(user_id, db)
    user_context_snippet = user_ctx.get("prompt_snippet", "")

    plan_result = await svc.generate_plan(
        voice_input=voice_input,
        text_input=text_input,
        destination=destination,
        start_date=start_date,
        end_date=end_date,
        days=days,
        preferences=preferences,
        learning_mode=learning_mode,
        plan_type=plan_type or "auto",
        attraction_mode=attraction_mode or "balanced",
        user_context_snippet=user_context_snippet,
    )
    token_cost = settings.TOKEN_TRAVEL_PLANNING
    if plan_result.get("has_dual_plan", False):
        token_cost = settings.TOKEN_TRAVEL_PLANNING * 2
    plan_desc = f"旅游规划 - {plan_result['destination']}"
    if plan_result.get("has_dual_plan", False):
        plan_desc += "（双方案）"
    user.token_balance -= token_cost
    token_record = TokenRecord(
        user_id=user.id,
        amount=-token_cost,
        balance_after=user.token_balance,
        transaction_type="travel_planning",
        description=plan_desc,
    )
    db.add(token_record)
    travel_plan = TravelPlan(
        user_id=user.id,
        title=plan_result["title"],
        destination=plan_result["destination"],
        start_date=start_date,
        end_date=end_date,
        user_input=voice_input or text_input,
        itinerary=plan_result["itinerary_json"],
        weather_info=plan_result.get("weather_json"),
        route_info=plan_result.get("route_json"),
        ticket_links=plan_result.get("tickets_json"),
        tokens_used=token_cost,
    )
    db.add(travel_plan)
    await db.commit()
    await db.refresh(travel_plan)
    resp = TravelPlanResponse(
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
        weather_forecast=plan_result.get("weather_forecast"),
        has_dual_plan=plan_result.get("has_dual_plan", False),
        sunny_plan=plan_result.get("sunny_plan"),
        rainy_plan=plan_result.get("rainy_plan"),
        current_plan_type=plan_result.get("current_plan_type", "sunny"),
        learning_insights=plan_result.get("learning_insights"),
        is_learning_mode=plan_result.get("is_learning_mode", False),
        map_config=plan_result.get("map_config"),
        attractions=plan_result.get("attractions"),
        route=plan_result.get("route"),
        real_time_weather=plan_result.get("real_time_weather"),
        timeline=plan_result.get("timeline"),
    )
    return resp.model_dump()
