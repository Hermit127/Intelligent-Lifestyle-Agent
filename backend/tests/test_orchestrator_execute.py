"""Tests for TaskOrchestrator.execute with mocked service dependencies."""

import json
import pytest
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

from app.constants.modes import UnifiedMode
from app.schemas.common.planning import PlanningPayload
from app.services.orchestrator.task_orchestrator import TaskOrchestrator


def _mock_planning(domain="dining", mode="standard", needs_replan=False):
    return {
        "domain": domain,
        "mode": mode,
        "validation_checks": [],
        "sections": [],
        "needs_replan": needs_replan,
    }


def _mock_dining_result():
    return {
        "planning": _mock_planning("dining"),
        "reasoning": {"mode": "standard"},
        "dishes": [{"name": "鱼香肉丝"}],
        "warnings": [],
        "recommendations": [{"name": "鱼香肉丝"}],
        "recommendation_reason": "好吃",
    }


def _mock_travel_result(needs_replan=False, weather_fail=False, route_fail=False):
    checks = []
    if weather_fail:
        checks.append({
            "key": "weather_conflict",
            "label": "天气冲突",
            "status": "failed",
            "source": "weather_api",
            "detail": "暴雨",
        })
    if route_fail:
        checks.append({
            "key": "route_timeout",
            "label": "路线超时",
            "status": "failed",
            "source": "route_api",
            "detail": "超时",
        })
    return {
        "planning": {
            "domain": "travel",
            "mode": "standard",
            "validation_checks": checks,
            "sections": [],
            "needs_replan": needs_replan,
        },
        "reasoning": {"mode": "standard"},
        "itinerary": [],
    }


@pytest.mark.asyncio
class TestOrchestratorExecuteSignin:
    @patch("app.services.orchestrator.task_orchestrator.do_daily_signin")
    async def test_signin_intent(self, mock_signin):
        mock_signin.return_value = {
            "success": True,
            "tokens_gained": 10,
            "streak": 3,
            "new_balance": 110,
        }
        orch = TaskOrchestrator()
        db = AsyncMock()
        result = await orch.execute(
            user_id=1,
            db=db,
            payload={"text": "签到"},
            primary_modality="text",
        )
        assert result["success"] is True
        assert result["intent"] == "user_signin"


@pytest.mark.asyncio
class TestOrchestratorExecuteCalories:
    @patch("app.services.orchestrator.task_orchestrator.get_today_calories_for_user")
    async def test_calorie_intent(self, mock_calories):
        mock_calories.return_value = {"total_calories": 500, "meal_count": 2}
        orch = TaskOrchestrator()
        db = AsyncMock()
        result = await orch.execute(
            user_id=1,
            db=db,
            payload={"text": "今日摄入多少卡路里"},
            primary_modality="text",
        )
        assert result["intent"] == "get_today_calories"


@pytest.mark.asyncio
class TestOrchestratorExecuteNavigation:
    async def test_navigate_home(self):
        orch = TaskOrchestrator()
        db = AsyncMock()
        result = await orch.execute(
            user_id=1,
            db=db,
            payload={"text": "你好"},
            primary_modality="text",
        )
        assert result["intent"] == "navigate_home"
        assert result["route"] == "/home"


@pytest.mark.asyncio
class TestOrchestratorExecuteDining:
    @patch("app.services.orchestrator.task_orchestrator.UserContextService.build_dining_context")
    @patch("app.services.orchestrator.task_orchestrator.DiningService")
    @patch("app.services.orchestrator.task_orchestrator.DeepSeekClient")
    async def test_dining_pipeline(self, MockDS, MockDining, mock_ctx):
        mock_ctx.return_value = {
            "profile": {"allergies": [], "dietary_preferences": []},
            "prompt_snippet": "test context",
            "resolved_constraints": [],
        }
        mock_ds_instance = AsyncMock()
        mock_ds_instance.from_user_config = AsyncMock(return_value=mock_ds_instance)
        MockDS.return_value = mock_ds_instance
        MockDS.from_user_config = AsyncMock(return_value=mock_ds_instance)

        mock_dining_instance = AsyncMock()
        mock_dining_instance.recognize_and_analyze = AsyncMock(return_value=_mock_dining_result())
        MockDining.return_value = mock_dining_instance

        orch = TaskOrchestrator()
        db = AsyncMock()
        result = await orch.execute(
            user_id=1,
            db=db,
            payload={"image_base64": "test", "skip_user_config_query": True},
            primary_modality="image",
            domain_hint="dining",
        )
        assert result["intent"] == "analyze_menu"


@pytest.mark.asyncio
class TestOrchestratorExecuteTravel:
    @patch("app.services.orchestrator.task_orchestrator.UserContextService.build_travel_context")
    @patch("app.services.orchestrator.task_orchestrator.TravelService")
    @patch("app.services.orchestrator.task_orchestrator.DeepSeekClient")
    async def test_travel_pipeline(self, MockDS, MockTravel, mock_ctx):
        mock_ctx.return_value = {
            "profile": {},
            "prompt_snippet": "test context",
            "resolved_constraints": [],
        }
        mock_ds_instance = AsyncMock()
        MockDS.return_value = mock_ds_instance
        MockDS.from_user_config = AsyncMock(return_value=mock_ds_instance)

        mock_travel_instance = AsyncMock()
        mock_travel_instance.generate_plan = AsyncMock(return_value=_mock_travel_result())
        MockTravel.return_value = mock_travel_instance

        orch = TaskOrchestrator()
        db = AsyncMock()
        result = await orch.execute(
            user_id=1,
            db=db,
            payload={
                "text_input": "去北京3天",
                "destination": "北京",
                "days": "3",
            },
            primary_modality="text",
            domain_hint="travel",
        )
        assert result["intent"] == "create_travel_plan"

    @patch("app.services.orchestrator.task_orchestrator.UserContextService.build_travel_context")
    @patch("app.services.orchestrator.task_orchestrator.TravelService")
    @patch("app.services.orchestrator.task_orchestrator.DeepSeekClient")
    async def test_travel_replan_on_weather(self, MockDS, MockTravel, mock_ctx):
        mock_ctx.return_value = {
            "profile": {},
            "prompt_snippet": "",
            "resolved_constraints": [],
        }
        mock_ds_instance = AsyncMock()
        MockDS.return_value = mock_ds_instance
        MockDS.from_user_config = AsyncMock(return_value=mock_ds_instance)

        call_count = 0

        async def mock_generate_plan(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _mock_travel_result(needs_replan=True, weather_fail=True)
            return _mock_travel_result(needs_replan=False)

        mock_travel_instance = AsyncMock()
        mock_travel_instance.generate_plan = AsyncMock(side_effect=mock_generate_plan)
        MockTravel.return_value = mock_travel_instance

        orch = TaskOrchestrator()
        db = AsyncMock()
        result = await orch.execute(
            user_id=1,
            db=db,
            payload={"text_input": "去杭州", "destination": "杭州"},
            primary_modality="text",
            domain_hint="travel",
        )
        assert call_count == 2


@pytest.mark.asyncio
class TestOrchestratorVoiceIntent:
    @patch("app.services.orchestrator.task_orchestrator.DeepSeekClient")
    async def test_voice_with_llm_intent(self, MockDS):
        mock_ds_instance = AsyncMock()
        mock_ds_instance.chat_completion = AsyncMock(return_value="navigate_health")
        MockDS.return_value = mock_ds_instance

        orch = TaskOrchestrator()
        db = AsyncMock()
        result = await orch.execute(
            user_id=1,
            db=db,
            payload={"text": "查看健康数据", "transcript": "查看健康数据"},
            primary_modality="voice",
        )
        assert result["intent"] == "navigate_health"
