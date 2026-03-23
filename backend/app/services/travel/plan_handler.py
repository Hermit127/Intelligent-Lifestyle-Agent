"""
创建旅游规划并持久化，供出行 API 与语音助手复用。
"""
from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.modes import UnifiedMode, normalize_mode
from app.core.config import settings
from app.models.travel import TravelPlan
from app.models.user import User, TokenRecord
from app.schemas.travel import TravelPlanResponse
from app.services.orchestrator.task_orchestrator import TaskOrchestrator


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
    mode: str = UnifiedMode.STANDARD.value,
    learning_mode: bool = False,
    constraint_set: Optional[Dict[str, Any]] = None,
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
    try:
        normalized_mode = normalize_mode(mode, default=UnifiedMode.STANDARD)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    orchestrator = TaskOrchestrator()
    orchestrated = await orchestrator.execute(
        user_id=user_id,
        db=db,
        payload={
            "voice_input": voice_input,
            "transcript": voice_input,
            "text_input": text_input,
            "destination": destination,
            "start_date": start_date,
            "end_date": end_date,
            "days": days,
            "preferences": preferences,
            "plan_type": plan_type or "auto",
            "mode": normalized_mode.value,
            "constraint_set": constraint_set,
        },
        primary_modality="voice" if voice_input and not text_input else "text",
        domain_hint="travel",
        learning_mode=learning_mode,
        mode=normalized_mode.value,
    )
    plan_result = orchestrated["data"]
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
    def _jsonable(value: Any) -> Any:
        if value is None:
            return None
        if hasattr(value, "model_dump"):
            return value.model_dump(mode="json")
        if isinstance(value, list):
            return [_jsonable(item) for item in value]
        if isinstance(value, dict):
            return {k: _jsonable(v) for k, v in value.items()}
        return value

    weather_payload = {}
    if plan_result.get("weather_json"):
        try:
            weather_payload = json.loads(plan_result.get("weather_json") or "{}")
        except json.JSONDecodeError:
            weather_payload = {}
    weather_payload.update(
        {
            "mode": plan_result.get("mode"),
            "cost_estimate": plan_result.get("cost_estimate"),
            "tips_snapshot": plan_result.get("tips") or [],
            "planning_snapshot": _jsonable(plan_result.get("planning")),
            "reasoning_snapshot": _jsonable(plan_result.get("reasoning")),
            "constraint_set": _jsonable(plan_result.get("constraint_set")),
            "best_plan": _jsonable(plan_result.get("best_plan")),
            "secondary_plan": _jsonable(plan_result.get("secondary_plan")),
            "rejected_plans": _jsonable(plan_result.get("rejected_plans") or []),
            "current_plan_type": plan_result.get("current_plan_type", "sunny"),
            "has_dual_plan": bool(plan_result.get("has_dual_plan", False)),
            "sunny_plan": _jsonable(plan_result.get("sunny_plan")),
            "rainy_plan": _jsonable(plan_result.get("rainy_plan")),
            "primary_plan": _jsonable(plan_result.get("primary_plan")),
            "alternate_weather_plan": _jsonable(plan_result.get("alternate_weather_plan")),
            "switch_conditions": _jsonable(plan_result.get("switch_conditions") or []),
            "weather_impacted_items": _jsonable(plan_result.get("weather_impacted_items") or []),
        }
    )

    route_payload = {}
    if plan_result.get("route_json"):
        try:
            route_payload = json.loads(plan_result.get("route_json") or "{}")
        except json.JSONDecodeError:
            route_payload = {}
    route_payload.update(
        {
            "summary": plan_result.get("route_summary") or route_payload.get("summary"),
            "map_config": _jsonable(plan_result.get("map_config")),
            "attractions": _jsonable(plan_result.get("attractions")),
            "route": _jsonable(plan_result.get("route")),
            "real_time_weather": _jsonable(plan_result.get("real_time_weather")),
            "timeline": _jsonable(plan_result.get("timeline")),
            "weather_context": _jsonable(plan_result.get("weather_context")),
            "recommended_area_to_stay": _jsonable(plan_result.get("recommended_area_to_stay")),
            "meal_spot_insertions": _jsonable(plan_result.get("meal_spot_insertions") or []),
            "travel_dining_balance_notes": _jsonable(plan_result.get("travel_dining_balance_notes") or []),
        }
    )

    travel_plan = TravelPlan(
        user_id=user.id,
        title=plan_result["title"],
        destination=plan_result["destination"],
        start_date=start_date,
        end_date=end_date,
        user_input=voice_input or text_input,
        itinerary=plan_result["itinerary_json"],
        weather_info=json.dumps(weather_payload, ensure_ascii=False),
        route_info=json.dumps(route_payload, ensure_ascii=False),
        ticket_links=plan_result.get("tickets_json"),
        tokens_used=token_cost,
    )
    db.add(travel_plan)
    await db.commit()
    await db.refresh(travel_plan)
    resp = TravelPlanResponse(
        success=True,
        protocol_version=plan_result.get("protocol_version", "v1"),
        mode=plan_result["mode"],
        planning=plan_result["planning"],
        reasoning=plan_result["reasoning"],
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
        constraint_set=plan_result.get("constraint_set"),
        best_plan=plan_result.get("best_plan"),
        secondary_plan=plan_result.get("secondary_plan"),
        rejected_plans=plan_result.get("rejected_plans", []),
        primary_plan=plan_result.get("primary_plan"),
        alternate_weather_plan=plan_result.get("alternate_weather_plan"),
        switch_conditions=plan_result.get("switch_conditions", []),
        weather_impacted_items=plan_result.get("weather_impacted_items", []),
        recommended_area_to_stay=plan_result.get("recommended_area_to_stay"),
        meal_spot_insertions=plan_result.get("meal_spot_insertions", []),
        travel_dining_balance_notes=plan_result.get("travel_dining_balance_notes", []),
        weather_context=plan_result.get("weather_context"),
    )
    return resp.model_dump()
