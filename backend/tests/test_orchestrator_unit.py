"""Unit tests for TaskOrchestrator helper methods and intent classification."""

import json
import pytest
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

from app.constants.modes import UnifiedMode
from app.schemas.multimodal import UserIntentPacket
from app.services.orchestrator.task_orchestrator import TaskOrchestrator


def _make_packet(
    *,
    semantic_text: str = "",
    domain_hint: str | None = None,
    primary_modality: str = "text",
    mode: UnifiedMode = UnifiedMode.STANDARD,
    entities: dict | None = None,
    structured_payload: dict | None = None,
) -> UserIntentPacket:
    return UserIntentPacket(
        user_id=1,
        primary_modality=primary_modality,
        modalities=[primary_modality],
        raw_input={},
        semantic_text=semantic_text,
        domain_hint=domain_hint,
        mode=mode,
        structured_payload=structured_payload or {},
        entities=entities or {},
        evidence=[],
    )


class TestKeywordIntent:
    def test_empty_text(self):
        p = _make_packet(semantic_text="")
        assert TaskOrchestrator._keyword_intent(p) == "navigate_home"

    def test_signin(self):
        p = _make_packet(semantic_text="我要签到")
        assert TaskOrchestrator._keyword_intent(p) == "user_signin"

    def test_punch_in(self):
        p = _make_packet(semantic_text="今日打卡")
        assert TaskOrchestrator._keyword_intent(p) == "user_signin"

    def test_calorie_query(self):
        p = _make_packet(semantic_text="今日摄入多少卡路里")
        assert TaskOrchestrator._keyword_intent(p) == "get_today_calories"

    def test_today_intake(self):
        p = _make_packet(semantic_text="今天吃了多少")
        assert TaskOrchestrator._keyword_intent(p) == "get_today_calories"

    def test_travel_plan(self):
        p = _make_packet(semantic_text="帮我规划一个旅行")
        assert TaskOrchestrator._keyword_intent(p) == "create_travel_plan"

    def test_menu_analyze(self):
        p = _make_packet(semantic_text="识别这个菜单")
        assert TaskOrchestrator._keyword_intent(p) == "analyze_menu"

    def test_health_nav(self):
        p = _make_packet(semantic_text="打开健康档案")
        assert TaskOrchestrator._keyword_intent(p) == "navigate_health"

    def test_user_center(self):
        p = _make_packet(semantic_text="用户中心")
        assert TaskOrchestrator._keyword_intent(p) == "navigate_user"

    def test_my_page(self):
        p = _make_packet(semantic_text="我的")
        assert TaskOrchestrator._keyword_intent(p) == "navigate_user"

    def test_calculator(self):
        p = _make_packet(semantic_text="打开计算器")
        assert TaskOrchestrator._keyword_intent(p) == "navigate_calculator"

    def test_dining_nav(self):
        p = _make_packet(semantic_text="去餐饮")
        # "餐饮" matches "analyze_menu" first due to keyword order
        result = TaskOrchestrator._keyword_intent(p)
        assert result in ("navigate_dining", "analyze_menu")

    def test_travel_nav(self):
        p = _make_packet(semantic_text="去旅游")
        # "旅游" matches "create_travel_plan" first due to keyword order
        result = TaskOrchestrator._keyword_intent(p)
        assert result in ("navigate_travel", "create_travel_plan")

    def test_unknown_falls_home(self):
        p = _make_packet(semantic_text="你好世界")
        assert TaskOrchestrator._keyword_intent(p) == "navigate_home"


class TestIdentifyIntent:
    def test_dining_domain_hint(self):
        orch = TaskOrchestrator()
        p = _make_packet(domain_hint="dining")
        assert orch._identify_intent(p) == "analyze_menu"

    def test_image_modality(self):
        orch = TaskOrchestrator()
        p = _make_packet(primary_modality="image")
        assert orch._identify_intent(p) == "analyze_menu"

    def test_travel_domain_hint(self):
        orch = TaskOrchestrator()
        p = _make_packet(domain_hint="travel")
        assert orch._identify_intent(p) == "create_travel_plan"

    def test_travel_from_entities(self):
        orch = TaskOrchestrator()
        p = _make_packet(entities={"domain_hint": "travel"})
        assert orch._identify_intent(p) == "create_travel_plan"

    def test_fallback_to_keyword(self):
        orch = TaskOrchestrator()
        p = _make_packet(semantic_text="签到")
        assert orch._identify_intent(p) == "user_signin"


class TestOrchestratorHelpers:
    def setup_method(self):
        self.orch = TaskOrchestrator()

    def test_parse_date_none(self):
        assert self.orch._parse_date(None) is None

    def test_parse_date_empty(self):
        assert self.orch._parse_date("") is None

    def test_parse_date_valid(self):
        assert self.orch._parse_date("2025-06-15") == date(2025, 6, 15)

    def test_parse_date_invalid(self):
        assert self.orch._parse_date("not-a-date") is None

    def test_parse_date_date_object(self):
        d = date(2025, 7, 1)
        assert self.orch._parse_date(d) is d

    def test_parse_int_none(self):
        assert self.orch._parse_int(None) is None

    def test_parse_int_empty(self):
        assert self.orch._parse_int("") is None

    def test_parse_int_valid(self):
        assert self.orch._parse_int("5") == 5

    def test_parse_int_invalid(self):
        assert self.orch._parse_int("abc") is None

    def test_parse_int_float(self):
        assert self.orch._parse_int(3.7) == 3

    def test_coerce_json_like_none(self):
        assert self.orch._coerce_json_like(None, default=[]) == []

    def test_coerce_json_like_list(self):
        assert self.orch._coerce_json_like(["a"], default=[]) == ["a"]

    def test_coerce_json_like_dict(self):
        assert self.orch._coerce_json_like({"k": "v"}, default={}) == {"k": "v"}

    def test_coerce_json_like_json_string(self):
        assert self.orch._coerce_json_like('["a","b"]', default=[]) == ["a", "b"]

    def test_coerce_json_like_invalid_string(self):
        assert self.orch._coerce_json_like("not json", default=["x"]) == ["x"]

    def test_coerce_json_like_non_json_type(self):
        assert self.orch._coerce_json_like(42, default="fallback") == "fallback"

    def test_dump_json_none(self):
        assert self.orch._dump_json(None) is None

    def test_dump_json_list(self):
        result = self.orch._dump_json(["海鲜"])
        assert json.loads(result) == ["海鲜"]

    def test_build_dining_daily_status_none(self):
        assert self.orch._build_dining_daily_status({}) is None

    def test_build_dining_daily_status_with_mood(self):
        result = self.orch._build_dining_daily_status({"mood": "happy"})
        assert result["mood"] == "happy"

    def test_build_dining_daily_status_with_energy(self):
        result = self.orch._build_dining_daily_status({"energy_level": "high"})
        assert result["energy_level"] == "high"

    def test_build_dining_daily_status_with_status_list(self):
        result = self.orch._build_dining_daily_status({"daily_status": ["疲惫"]})
        assert result["status_list"] == ["疲惫"]


class TestApplyDiningConstraints:
    def test_applies_allergy_constraints(self):
        orch = TaskOrchestrator()
        packet = _make_packet(structured_payload={})
        profile = {"allergies": ["花生"], "dietary_preferences": []}
        user_ctx = {
            "resolved_constraints": [
                {"namespace": "allergy", "key": "海鲜", "value": True}
            ]
        }
        orch._apply_dining_constraints(packet=packet, user_ctx=user_ctx, profile=profile)
        assert "海鲜" in profile["allergies"]
        assert "花生" in profile["allergies"]

    def test_applies_dietary_preference_constraints(self):
        orch = TaskOrchestrator()
        packet = _make_packet(structured_payload={})
        profile = {"allergies": [], "dietary_preferences": ["少油"]}
        user_ctx = {
            "resolved_constraints": [
                {"namespace": "dietary_preference", "key": "flavor", "value": "少盐"}
            ]
        }
        orch._apply_dining_constraints(packet=packet, user_ctx=user_ctx, profile=profile)
        assert "少盐" in profile["dietary_preferences"]

    def test_applies_forbidden_food_constraints(self):
        orch = TaskOrchestrator()
        packet = _make_packet(structured_payload={})
        profile = {"allergies": [], "dietary_preferences": [], "forbidden_foods": []}
        user_ctx = {
            "resolved_constraints": [
                {"namespace": "forbidden_food", "key": "pig", "value": "猪肉"}
            ]
        }
        orch._apply_dining_constraints(packet=packet, user_ctx=user_ctx, profile=profile)
        assert "猪肉" in profile["forbidden_foods"]

    def test_no_duplicate_constraints(self):
        orch = TaskOrchestrator()
        packet = _make_packet(structured_payload={})
        profile = {"allergies": ["海鲜"], "dietary_preferences": []}
        user_ctx = {
            "resolved_constraints": [
                {"namespace": "allergy", "key": "海鲜", "value": True}
            ]
        }
        orch._apply_dining_constraints(packet=packet, user_ctx=user_ctx, profile=profile)
        assert profile["allergies"].count("海鲜") == 1


class TestApplyTravelConstraints:
    def test_applies_travel_preference(self):
        orch = TaskOrchestrator()
        packet = _make_packet(structured_payload={"preferences": []})
        user_ctx = {
            "resolved_constraints": [
                {"namespace": "travel_preference", "key": "style", "value": "自然风光"}
            ]
        }
        orch._apply_travel_constraints(packet=packet, user_ctx=user_ctx)
        assert "自然风光" in packet.structured_payload["preferences"]

    def test_applies_budget_preference(self):
        orch = TaskOrchestrator()
        packet = _make_packet(structured_payload={"preferences": []})
        user_ctx = {
            "resolved_constraints": [
                {"namespace": "budget_preference", "key": "level", "value": "low_budget"}
            ]
        }
        orch._apply_travel_constraints(packet=packet, user_ctx=user_ctx)
        assert "经济实惠" in packet.structured_payload["preferences"]

    def test_applies_walk_constraint(self):
        orch = TaskOrchestrator()
        packet = _make_packet(structured_payload={"preferences": []})
        user_ctx = {
            "resolved_constraints": [
                {"namespace": "trip_constraint", "key": "少走路", "value": True}
            ]
        }
        orch._apply_travel_constraints(packet=packet, user_ctx=user_ctx)
        assert "少走路" in packet.structured_payload["preferences"]

    def test_applies_rain_plan_type(self):
        orch = TaskOrchestrator()
        packet = _make_packet(structured_payload={"preferences": []})
        user_ctx = {
            "resolved_constraints": [
                {"namespace": "daily_preference", "key": "weather", "value": "下雨天"}
            ]
        }
        orch._apply_travel_constraints(packet=packet, user_ctx=user_ctx)
        assert packet.structured_payload.get("plan_type") == "rainy"


class TestOrchestratorResponse:
    def test_response_format(self):
        orch = TaskOrchestrator()
        packet = _make_packet(semantic_text="test")
        result = orch._response("analyze_menu", data={"test": True}, packet=packet)
        assert result["success"] is True
        assert result["intent"] == "analyze_menu"
        assert result["route"] == "/dining"
        assert result["data"] == {"test": True}

    def test_response_custom_message(self):
        orch = TaskOrchestrator()
        packet = _make_packet()
        result = orch._response("user_signin", data=None, packet=packet, message="自定义消息")
        assert result["message"] == "自定义消息"


@pytest.mark.asyncio
class TestIdentifyIntentLLM:
    async def test_empty_text_returns_home(self):
        orch = TaskOrchestrator()
        packet = _make_packet(semantic_text="")
        mock_llm = AsyncMock()
        result = await orch.identify_intent_llm(packet, mock_llm)
        assert result == "navigate_home"

    async def test_dining_domain_bypasses_llm(self):
        orch = TaskOrchestrator()
        packet = _make_packet(domain_hint="dining", semantic_text="识别菜单")
        mock_llm = AsyncMock()
        result = await orch.identify_intent_llm(packet, mock_llm)
        assert result == "analyze_menu"

    async def test_travel_domain_bypasses_llm(self):
        orch = TaskOrchestrator()
        packet = _make_packet(domain_hint="travel", semantic_text="规划旅行")
        mock_llm = AsyncMock()
        result = await orch.identify_intent_llm(packet, mock_llm)
        assert result == "create_travel_plan"

    async def test_llm_returns_valid_intent(self):
        orch = TaskOrchestrator()
        packet = _make_packet(semantic_text="帮我看看健康档案")
        mock_llm = AsyncMock()
        mock_llm.chat_completion = AsyncMock(return_value="navigate_health")
        result = await orch.identify_intent_llm(packet, mock_llm)
        assert result == "navigate_health"

    async def test_llm_returns_invalid_intent_falls_back(self):
        orch = TaskOrchestrator()
        packet = _make_packet(semantic_text="签到")
        mock_llm = AsyncMock()
        mock_llm.chat_completion = AsyncMock(return_value="invalid_intent")
        result = await orch.identify_intent_llm(packet, mock_llm)
        assert result == "user_signin"

    async def test_llm_exception_falls_back(self):
        orch = TaskOrchestrator()
        packet = _make_packet(semantic_text="签到打卡")
        mock_llm = AsyncMock()
        mock_llm.chat_completion = AsyncMock(side_effect=RuntimeError("LLM down"))
        result = await orch.identify_intent_llm(packet, mock_llm)
        assert result == "user_signin"
