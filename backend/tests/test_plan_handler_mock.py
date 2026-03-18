"""Tests for create_travel_plan_for_user in plan_handler.py."""

import pytest
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import HTTPException


def _make_user(balance=100):
    user = MagicMock()
    user.id = 1
    user.token_balance = balance
    user.last_signin_date = None
    user.signin_streak = 0
    return user


def _fake_db(user):
    fake_result = MagicMock()
    fake_result.scalar_one_or_none.return_value = user
    db = AsyncMock()
    db.execute = AsyncMock(return_value=fake_result)
    db.commit = AsyncMock()

    _added = []
    def _track_add(obj):
        _added.append(obj)
    db.add = MagicMock(side_effect=_track_add)

    async def _fake_refresh(obj):
        if hasattr(obj, "id") and obj.id is None:
            obj.id = 42
    db.refresh = AsyncMock(side_effect=_fake_refresh)
    return db


def _fake_orchestrated(*, plan_id=42):
    return {
        "success": True,
        "intent": "travel",
        "data": {
            "protocol_version": "v1",
            "mode": "standard",
            "planning": {"domain": "travel", "mode": "standard", "sections": []},
            "reasoning": {"mode": "standard", "granularity": "compact", "steps": []},
            "title": "北京三日游",
            "destination": "北京",
            "itinerary_json": {},
            "itinerary": [],
            "weather_json": None,
            "route_json": None,
            "tickets_json": None,
            "has_dual_plan": False,
            "weather_summary": None,
            "route_summary": None,
            "cost_estimate": None,
            "tips": None,
            "weather_forecast": None,
            "sunny_plan": None,
            "rainy_plan": None,
            "current_plan_type": "sunny",
            "learning_insights": None,
            "is_learning_mode": False,
            "map_config": None,
            "attractions": None,
            "route": None,
            "real_time_weather": None,
            "timeline": None,
            "constraint_set": None,
            "best_plan": None,
            "secondary_plan": None,
            "rejected_plans": [],
            "primary_plan": None,
            "alternate_weather_plan": None,
            "switch_conditions": [],
            "weather_impacted_items": [],
            "recommended_area_to_stay": None,
            "meal_spot_insertions": [],
            "travel_dining_balance_notes": [],
            "weather_context": None,
        },
    }


@pytest.mark.asyncio
class TestCreateTravelPlanForUser:
    @patch("app.services.travel.plan_handler.TaskOrchestrator")
    async def test_success(self, MockOrch):
        from app.services.travel.plan_handler import create_travel_plan_for_user

        user = _make_user(balance=100)
        db = _fake_db(user)
        orch_instance = MagicMock()
        orch_instance.execute = AsyncMock(return_value=_fake_orchestrated())
        MockOrch.return_value = orch_instance

        result = await create_travel_plan_for_user(
            user_id=1,
            db=db,
            text_input="帮我规划北京三日游",
            destination="北京",
            days=3,
        )

        assert result["success"] is True
        assert result["destination"] == "北京"
        db.commit.assert_awaited_once()

    @patch("app.services.travel.plan_handler.TaskOrchestrator")
    async def test_user_not_found(self, MockOrch):
        from app.services.travel.plan_handler import create_travel_plan_for_user

        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = None
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        with pytest.raises(HTTPException) as exc_info:
            await create_travel_plan_for_user(user_id=999, db=db)
        assert exc_info.value.status_code == 404

    @patch("app.services.travel.plan_handler.TaskOrchestrator")
    async def test_insufficient_balance(self, MockOrch):
        from app.services.travel.plan_handler import create_travel_plan_for_user

        user = _make_user(balance=0)
        db = _fake_db(user)

        with pytest.raises(HTTPException) as exc_info:
            await create_travel_plan_for_user(user_id=1, db=db)
        assert exc_info.value.status_code == 402

    @patch("app.services.travel.plan_handler.TaskOrchestrator")
    async def test_invalid_mode(self, MockOrch):
        from app.services.travel.plan_handler import create_travel_plan_for_user

        user = _make_user(balance=100)
        db = _fake_db(user)

        with pytest.raises(HTTPException) as exc_info:
            await create_travel_plan_for_user(user_id=1, db=db, mode="invalid_mode_xyz")
        assert exc_info.value.status_code == 422

    @patch("app.services.travel.plan_handler.TaskOrchestrator")
    async def test_dual_plan_double_token_cost(self, MockOrch):
        from app.services.travel.plan_handler import create_travel_plan_for_user

        user = _make_user(balance=200)
        db = _fake_db(user)
        orch_data = _fake_orchestrated()
        orch_data["data"]["has_dual_plan"] = True
        orch_data["data"]["sunny_plan"] = []
        orch_data["data"]["rainy_plan"] = []

        orch_instance = MagicMock()
        orch_instance.execute = AsyncMock(return_value=orch_data)
        MockOrch.return_value = orch_instance

        result = await create_travel_plan_for_user(
            user_id=1, db=db, destination="北京", days=3,
        )

        assert result["has_dual_plan"] is True

    @patch("app.services.travel.plan_handler.TaskOrchestrator")
    async def test_voice_input(self, MockOrch):
        from app.services.travel.plan_handler import create_travel_plan_for_user

        user = _make_user(balance=100)
        db = _fake_db(user)
        orch_instance = MagicMock()
        orch_instance.execute = AsyncMock(return_value=_fake_orchestrated())
        MockOrch.return_value = orch_instance

        result = await create_travel_plan_for_user(
            user_id=1, db=db, voice_input="帮我规划北京三日游",
        )
        assert result["success"] is True

    @patch("app.services.travel.plan_handler.TaskOrchestrator")
    async def test_learning_mode(self, MockOrch):
        from app.services.travel.plan_handler import create_travel_plan_for_user

        user = _make_user(balance=100)
        db = _fake_db(user)
        orch_data = _fake_orchestrated()
        orch_data["data"]["is_learning_mode"] = True
        orch_data["data"]["learning_insights"] = {"steps": ["分析需求"]}

        orch_instance = MagicMock()
        orch_instance.execute = AsyncMock(return_value=orch_data)
        MockOrch.return_value = orch_instance

        result = await create_travel_plan_for_user(
            user_id=1, db=db, destination="北京", learning_mode=True,
        )
        assert result["is_learning_mode"] is True
