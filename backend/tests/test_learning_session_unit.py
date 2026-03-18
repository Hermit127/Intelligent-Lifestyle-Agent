"""Unit tests for LearningSessionService helper methods."""

import pytest
from datetime import date

from app.schemas.common.planning import PlanningPayload, ValidationCheck, PlanningSection, PlanningItem
from app.schemas.common.reasoning import ReasoningPayload, ReasoningLayer, ReasoningFactor
from app.schemas.learning import LearningDomain, LearningStage
from app.services.learning.session_service import LearningSessionService


class TestNextStage:
    def test_cycle_through_stages(self):
        assert LearningSessionService._next_stage(LearningStage.REQUIREMENT_ANALYSIS) == LearningStage.RESOURCE_RETRIEVAL
        assert LearningSessionService._next_stage(LearningStage.RESOURCE_RETRIEVAL) == LearningStage.DECISION_MAKING
        assert LearningSessionService._next_stage(LearningStage.DECISION_MAKING) == LearningStage.VALIDATION
        assert LearningSessionService._next_stage(LearningStage.VALIDATION) == LearningStage.REQUIREMENT_ANALYSIS


class TestLoadJson:
    def test_valid_json(self):
        assert LearningSessionService._load_json('{"a": 1}', {}) == {"a": 1}

    def test_empty_string(self):
        assert LearningSessionService._load_json("", []) == []

    def test_none(self):
        assert LearningSessionService._load_json(None, "default") == "default"

    def test_invalid_json(self):
        assert LearningSessionService._load_json("not json", {}) == {}


class TestParseDate:
    def test_none(self):
        assert LearningSessionService._parse_date(None) is None

    def test_empty(self):
        assert LearningSessionService._parse_date("") is None

    def test_valid_iso(self):
        assert LearningSessionService._parse_date("2025-06-15") == date(2025, 6, 15)

    def test_invalid(self):
        assert LearningSessionService._parse_date("bad") is None

    def test_date_object(self):
        d = date(2025, 1, 1)
        assert LearningSessionService._parse_date(d) is d


class TestParseInt:
    def test_none(self):
        assert LearningSessionService._parse_int(None) is None

    def test_empty(self):
        assert LearningSessionService._parse_int("") is None

    def test_valid(self):
        assert LearningSessionService._parse_int("42") == 42

    def test_invalid(self):
        assert LearningSessionService._parse_int("abc") is None


class TestNormalizeDiningDailyStatus:
    def test_none_payload(self):
        assert LearningSessionService._normalize_dining_daily_status({}) is None

    def test_dict_daily_status(self):
        payload = {"daily_status": {"key": "value"}}
        assert LearningSessionService._normalize_dining_daily_status(payload) == {"key": "value"}

    def test_list_daily_status(self):
        payload = {"daily_status": ["tired"]}
        result = LearningSessionService._normalize_dining_daily_status(payload)
        assert result["status_list"] == ["tired"]

    def test_mood_only(self):
        payload = {"mood": "happy"}
        result = LearningSessionService._normalize_dining_daily_status(payload)
        assert result["mood"] == "happy"

    def test_energy_only(self):
        payload = {"energy_level": "low"}
        result = LearningSessionService._normalize_dining_daily_status(payload)
        assert result["energy_level"] == "low"


class TestSuggestConstraintAction:
    def test_walk_constraint(self):
        result = LearningSessionService._suggest_constraint_action("少走路", True)
        assert "少走路" in result or "低强度" in result

    def test_walk_english(self):
        result = LearningSessionService._suggest_constraint_action("walk_distance", "low")
        assert "少走路" in result or "低强度" in result

    def test_rain_constraint(self):
        result = LearningSessionService._suggest_constraint_action("weather", "下雨")
        assert "天气" in result or "雨天" in result

    def test_rain_english(self):
        result = LearningSessionService._suggest_constraint_action("rain_sensitivity", True)
        assert "天气" in result or "雨天" in result

    def test_budget_constraint(self):
        result = LearningSessionService._suggest_constraint_action("budget_limit", 500)
        assert "预算" in result

    def test_generic_constraint(self):
        result = LearningSessionService._suggest_constraint_action("unknown", "value")
        assert "约束已记录" in result


class TestApplyConstraints:
    def test_travel_walk_constraint(self):
        result = LearningSessionService._apply_constraints(
            domain=LearningDomain.TRAVEL,
            task_payload={"preferences": ["自然"]},
            constraints={"walk_distance": "少走路"},
        )
        assert "少走路" in result["preferences"]

    def test_travel_rain_constraint(self):
        result = LearningSessionService._apply_constraints(
            domain=LearningDomain.TRAVEL,
            task_payload={"preferences": []},
            constraints={"weather": "下雨"},
        )
        assert result.get("plan_type") == "rainy"

    def test_dining_budget(self):
        result = LearningSessionService._apply_constraints(
            domain=LearningDomain.DINING,
            task_payload={},
            constraints={"meal_budget": 100},
        )
        assert result["meal_budget"] == 100

    def test_dining_calories(self):
        result = LearningSessionService._apply_constraints(
            domain=LearningDomain.DINING,
            task_payload={},
            constraints={"target_calories": 500},
        )
        assert result["target_calories"] == 500

    def test_dining_allergy(self):
        result = LearningSessionService._apply_constraints(
            domain=LearningDomain.DINING,
            task_payload={},
            constraints={"allergy_海鲜": True},
        )
        assert "True" in result.get("user_tags", [])


class TestExtractValidationResult:
    def test_basic_extraction(self):
        planning = PlanningPayload(
            domain="travel",
            mode="standard",
            validation_checks=[
                ValidationCheck(key="weather_conflict", label="天气冲突", status="passed", source="weather_api", detail="OK"),
            ],
            sections=[],
        )
        result = LearningSessionService._extract_validation_result(planning)
        assert len(result["validation_checks"]) == 1
        assert result["failed_checks"] == []
        assert result["needs_replan"] is False


class TestBuildState:
    def test_basic_state(self):
        planning = PlanningPayload(domain="travel", mode="standard")
        reasoning = ReasoningPayload(mode="standard")
        state = LearningSessionService._build_state(planning, reasoning)
        assert "planning" in state
        assert "reasoning" in state
        assert "validation_checks" in state


class TestBuildWhyAnswer:
    def _make_planning(self, checks=None, sections=None):
        return PlanningPayload(
            domain="travel",
            mode="standard",
            validation_checks=checks or [],
            sections=sections or [],
        )

    def _make_reasoning(self, layers=None):
        return ReasoningPayload(mode="standard", layers=layers or {})

    def test_rain_question(self):
        planning = self._make_planning(
            checks=[ValidationCheck(key="weather_conflict", label="天气冲突", status="failed", source="weather_api", detail="暴雨警告")]
        )
        reasoning = self._make_reasoning()
        answer, cited, next_stage = LearningSessionService._build_why_answer(
            question="如果下雨怎么办",
            target_option=None,
            planning=planning,
            reasoning=reasoning,
            domain=LearningDomain.TRAVEL,
        )
        assert "下雨" in answer or "天气" in answer
        assert LearningStage.VALIDATION.value in cited

    def test_not_recommended_with_target(self):
        planning = self._make_planning(
            sections=[
                PlanningSection(
                    key="recommended_dishes",
                    title="推荐菜品",
                    items=[PlanningItem(item_type="dish", title="鱼香肉丝")],
                )
            ]
        )
        reasoning = self._make_reasoning()
        answer, cited, next_stage = LearningSessionService._build_why_answer(
            question="为什么不推荐宫保鸡丁",
            target_option="宫保鸡丁",
            planning=planning,
            reasoning=reasoning,
            domain=LearningDomain.DINING,
        )
        assert "宫保鸡丁" in answer
        assert LearningStage.DECISION_MAKING.value in cited

    def test_not_recommended_without_target(self):
        planning = self._make_planning()
        reasoning = self._make_reasoning()
        answer, cited, _ = LearningSessionService._build_why_answer(
            question="为什么不推荐",
            target_option="",
            planning=planning,
            reasoning=reasoning,
            domain=LearningDomain.DINING,
        )
        assert "推荐" in answer

    def test_walk_question(self):
        planning = self._make_planning(
            checks=[ValidationCheck(key="route_timeout", label="路线超时", status="failed", source="route_api", detail="路线超时")]
        )
        reasoning = self._make_reasoning()
        answer, cited, _ = LearningSessionService._build_why_answer(
            question="走太多路了",
            target_option=None,
            planning=planning,
            reasoning=reasoning,
            domain=LearningDomain.TRAVEL,
        )
        assert "走路" in answer or "走太多路" in answer or "约束" in answer

    def test_fallback_with_layers(self):
        planning = self._make_planning()
        reasoning = self._make_reasoning(
            layers={
                LearningStage.REQUIREMENT_ANALYSIS.value: ReasoningLayer(
                    title="需求分析",
                    summary="分析了用户需求",
                    items=[],
                ),
                LearningStage.DECISION_MAKING.value: ReasoningLayer(
                    title="决策",
                    summary="做出了决策",
                    items=[],
                ),
            }
        )
        answer, cited, _ = LearningSessionService._build_why_answer(
            question="请解释一下",
            target_option=None,
            planning=planning,
            reasoning=reasoning,
            domain=LearningDomain.TRAVEL,
        )
        assert "分析了用户需求" in answer or "做出了决策" in answer

    def test_fallback_no_layers(self):
        planning = self._make_planning()
        reasoning = self._make_reasoning()
        answer, cited, _ = LearningSessionService._build_why_answer(
            question="能说说吗",
            target_option=None,
            planning=planning,
            reasoning=reasoning,
            domain=LearningDomain.DINING,
        )
        assert "dining" in answer or "学习会话" in answer
