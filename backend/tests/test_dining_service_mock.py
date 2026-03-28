"""Mocked tests for DiningService.recognize_and_analyze and related methods."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.constants.modes import UnifiedMode
from app.schemas.dining import DishInfo
from app.services.dining.dining_service import DiningService


def _build_service():
    svc = DiningService.__new__(DiningService)
    svc.qwen_client = MagicMock()
    svc.deepseek_client = MagicMock()

    from app.services.dining.safety_filter import SafetyFilter
    from app.services.dining.health_profile_parser import HealthProfileParser
    from app.services.dining.multi_objective_ranker import MultiObjectiveRanker
    from app.services.dining.explanation_service import ExplanationService
    from app.services.health.meal_logging_service import MealLoggingService
    from app.services.generation.gier_pipeline import GIERPipeline
    from app.core.tools.registry import ToolRegistry
    from app.core.tools.executor import ToolExecutor

    svc.safety_filter = SafetyFilter()
    svc.health_profile_parser = HealthProfileParser()
    svc.ranker = MultiObjectiveRanker()
    svc.explanation_service = ExplanationService()
    svc.meal_logging_service = MealLoggingService()
    svc.gier_pipeline = MagicMock()
    svc.tool_registry = ToolRegistry()
    svc.tool_executor = MagicMock()
    return svc


@pytest.mark.asyncio
class TestRecognizeAndAnalyze:
    async def test_with_pre_recognized_text(self):
        svc = _build_service()

        class FakeTextOutput:
            text = ""
        class FakeAnalysisOutput:
            data = {
                "宫保鸡丁": {
                    "ingredients": ["鸡肉", "花生"],
                    "allergens": ["花生"],
                    "calories": 380,
                    "calories_per_100g": 190,
                    "macros_g": {"protein": 22, "carbs": 15, "fat": 26},
                    "tags": ["高蛋白"],
                    "score": 0.7,
                },
                "蒜蓉西兰花": {
                    "ingredients": ["西兰花"],
                    "allergens": [],
                    "calories": 80,
                    "calories_per_100g": 40,
                    "macros_g": {"protein": 4, "carbs": 8, "fat": 3},
                    "tags": ["素食", "低脂"],
                    "score": 0.95,
                },
            }

        svc.tool_executor.execute = AsyncMock(side_effect=[FakeAnalysisOutput()])
        svc.gier_pipeline.run = AsyncMock(return_value=MagicMock(
            final_text="推荐理由",
            model_dump=MagicMock(return_value={"enabled": False}),
        ))

        result = await svc.recognize_and_analyze(
            image_base64="fake",
            recognized_menu_text="宫保鸡丁 | 38元\n蒜蓉西兰花 | 18元",
            mode="standard",
        )

        assert result["mode"] == "standard"
        assert len(result["dishes"]) == 2
        assert len(result["recommendations"]) <= 5
        assert "planning" in result
        assert "reasoning" in result

    async def test_with_allergies_blocks_dishes(self):
        svc = _build_service()

        class FakeAnalysisOutput:
            data = {
                "花生鸡丁": {
                    "ingredients": ["花生", "鸡肉"],
                    "allergens": ["花生"],
                    "calories": 350,
                    "tags": [],
                    "score": 0.7,
                },
            }

        svc.tool_executor.execute = AsyncMock(side_effect=[FakeAnalysisOutput()])
        svc.gier_pipeline.run = AsyncMock(return_value=MagicMock(
            final_text="过滤完成",
            model_dump=MagicMock(return_value={"enabled": False}),
        ))

        result = await svc.recognize_and_analyze(
            image_base64="fake",
            recognized_menu_text="花生鸡丁 | 30元",
            user_allergies='["花生"]',
            mode="standard",
            user_context={
                "profile": {"allergies": ["花生"], "dietary_preferences": []},
                "health": {},
            },
        )

        assert len(result["blocked_dishes"]) >= 1 or len(result["warnings"]) >= 1

    async def test_learning_mode(self):
        svc = _build_service()

        class FakeAnalysisOutput:
            data = {
                "白米饭": {
                    "ingredients": ["大米"],
                    "allergens": [],
                    "calories": 150,
                    "tags": ["主食"],
                    "score": 0.8,
                },
            }

        svc.tool_executor.execute = AsyncMock(side_effect=[FakeAnalysisOutput()])
        svc.gier_pipeline.run = AsyncMock(return_value=MagicMock(
            final_text="学习模式输出",
            model_dump=MagicMock(return_value={"enabled": False}),
        ))

        result = await svc.recognize_and_analyze(
            image_base64="fake",
            recognized_menu_text="白米饭 | 5元",
            learning_mode=True,
            mode="standard",
        )

        assert result["is_learning_mode"] is True
        assert "learning_insights" in result

    async def test_with_budget_and_calories(self):
        svc = _build_service()

        class FakeAnalysisOutput:
            data = {
                "菜A": {"ingredients": [], "allergens": [], "calories": 300,
                         "tags": [], "score": 0.7},
            }

        svc.tool_executor.execute = AsyncMock(side_effect=[FakeAnalysisOutput()])
        svc.gier_pipeline.run = AsyncMock(return_value=MagicMock(
            final_text="预算内",
            model_dump=MagicMock(return_value={"enabled": False}),
        ))

        result = await svc.recognize_and_analyze(
            image_base64="fake",
            recognized_menu_text="菜A | 30元",
            meal_budget=100,
            target_calories=600,
            mode="standard",
        )

        assert result["budget_summary"] is not None
        assert result["calorie_summary"] is not None

    async def test_exploratory_mode(self):
        svc = _build_service()

        class FakeAnalysisOutput:
            data = {
                "特色菜": {"ingredients": [], "allergens": [], "calories": 300,
                           "tags": ["特色", "创新"], "score": 0.8},
            }

        svc.tool_executor.execute = AsyncMock(side_effect=[FakeAnalysisOutput()])
        svc.gier_pipeline.run = AsyncMock(return_value=MagicMock(
            final_text="探索推荐",
            model_dump=MagicMock(return_value={"enabled": False}),
        ))

        result = await svc.recognize_and_analyze(
            image_base64="fake",
            recognized_menu_text="特色菜 | 50元",
            mode="exploratory",
        )

        assert result["mode"] == "exploratory"

    async def test_with_weather_context(self):
        svc = _build_service()

        class FakeAnalysisOutput:
            data = {
                "热汤面": {"ingredients": [], "allergens": [], "calories": 300,
                           "tags": ["汤", "热"], "score": 0.8},
            }

        svc.tool_executor.execute = AsyncMock(side_effect=[FakeAnalysisOutput()])
        svc.gier_pipeline.run = AsyncMock(return_value=MagicMock(
            final_text="天气推荐",
            model_dump=MagicMock(return_value={"enabled": False}),
        ))

        result = await svc.recognize_and_analyze(
            image_base64="fake",
            recognized_menu_text="热汤面 | 20元",
            mode="standard",
            weather_context={"condition": "寒冷", "temperature_c": 3, "is_cold": True,
                             "dining_weights": {"hot_food_boost": 1.18, "soup_boost": 1.2}},
        )

        assert result["weather_context"] is not None

    async def test_with_user_context(self):
        svc = _build_service()

        class FakeAnalysisOutput:
            data = {
                "菜B": {"ingredients": [], "allergens": [], "calories": 200,
                         "tags": [], "score": 0.6},
            }

        svc.tool_executor.execute = AsyncMock(side_effect=[FakeAnalysisOutput()])
        svc.gier_pipeline.run = AsyncMock(return_value=MagicMock(
            final_text="ok",
            model_dump=MagicMock(return_value={"enabled": False}),
        ))

        result = await svc.recognize_and_analyze(
            image_base64="fake",
            recognized_menu_text="菜B | 25元",
            mode="standard",
            user_context={
                "profile": {"allergies": [], "dietary_preferences": ["素食"]},
                "health": {"target_calories": 2000},
                "dining_history": [{"dishes": ["旧菜"]}],
                "calorie_today": {"total_calories": 500},
                "resolved_constraints": [
                    {"namespace": "health_goal", "value": "控糖"},
                ],
            },
        )

        assert result["nutrition_constraints"]["health_goals"]


class TestGenerateLearningInsights:
    @pytest.mark.asyncio
    async def test_basic_insights(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="A", estimated_calories=300, tags=["高蛋白"]),
            DishInfo(name="B", estimated_calories=200, tags=["素食"]),
        ]
        result = await svc._generate_learning_insights(
            dishes=dishes,
            recommendations=dishes[:1],
            mode="standard",
            user_tags=["低脂"],
            preferences=["素食"],
            daily_status={"status_list": ["训练日"]},
            target_calories=600,
            meal_budget=80,
        )
        assert "decision_tags" in result
        assert "reasoning_steps" in result
        assert len(result["reasoning_steps"]) > 3

    @pytest.mark.asyncio
    async def test_exploratory_insights(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="特色菜", estimated_calories=400, tags=["特色", "创新"]),
        ]
        result = await svc._generate_learning_insights(
            dishes=dishes,
            recommendations=dishes,
            mode="exploratory",
            user_tags=None,
            preferences=None,
            daily_status=None,
            target_calories=None,
            meal_budget=None,
        )
        assert "探索新菜" in result["decision_tags"]

    @pytest.mark.asyncio
    async def test_conservative_insights(self):
        svc = _build_service()
        dishes = [DishInfo(name="家常菜", estimated_calories=300, tags=["素食"])]
        result = await svc._generate_learning_insights(
            dishes=dishes,
            recommendations=dishes,
            mode="conservative",
            user_tags=["素食"],
            preferences=None,
            daily_status=None,
            target_calories=None,
            meal_budget=None,
        )
        assert "个性化推荐" in result["decision_tags"]

    @pytest.mark.asyncio
    async def test_sick_status_insights(self):
        svc = _build_service()
        dishes = [DishInfo(name="A", estimated_calories=200, tags=["清淡"])]
        result = await svc._generate_learning_insights(
            dishes=dishes,
            recommendations=dishes,
            mode="standard",
            user_tags=None,
            preferences=None,
            daily_status={"status_list": ["生病"]},
            target_calories=None,
            meal_budget=None,
        )
        assert "清淡饮食" in result["decision_tags"]


class TestBuildReasoningPayload:
    def test_compact_reasoning(self):
        svc = _build_service()
        dishes = [DishInfo(name="A", estimated_calories=300, tags=[])]
        constraints = svc.health_profile_parser.parse(
            profile=None, health=None, daily_status=None,
            user_tags=None, preferences=None, meal_budget=None, target_calories=None,
        )
        result = svc._build_reasoning_payload(
            mode=UnifiedMode.STANDARD,
            learning_mode=False,
            summary="测试",
            learning_details=None,
            dishes=dishes,
            recommendations=dishes,
            daily_status=None,
            preferences=None,
            meal_budget=None,
            target_calories=None,
            user_context=None,
            validation_result={"validation_checks": [], "failed_checks": [], "needs_replan": False},
            nutrition_constraints=constraints,
            blocked_dishes=[],
            generation_trace={"enabled": False},
        )
        assert result.granularity == "compact"
        assert result.mode == UnifiedMode.STANDARD

    @pytest.mark.asyncio
    async def test_analyze_food_photo_parses_json_response(self):
        svc = _build_service()
        svc.qwen_client.recognize_image = AsyncMock(return_value=json.dumps(
            {
                "items": [
                    {
                        "food_name": "鸡胸肉沙拉",
                        "estimated_ingredients": ["鸡胸肉", "生菜", "番茄"],
                        "nutrition_sources": {
                            "protein": ["鸡胸肉"],
                            "carbohydrates": ["番茄"],
                            "fat": ["沙拉酱"],
                            "fiber": ["生菜"],
                            "vitamins_minerals": ["番茄", "生菜"],
                        },
                        "estimated_price_range": [28, 42],
                        "currency": "CNY",
                        "confidence": 0.86,
                        "notes": "门店不同会有波动",
                    }
                ],
                "scene_summary": "轻食沙拉套餐",
            },
            ensure_ascii=False,
        ))

        result = await svc.analyze_food_photo(
            image_base64="fake",
            user_question="估计成分和价格",
            currency="cny",
        )

        assert result["question"] == "估计成分和价格"
        assert result["scene_summary"] == "轻食沙拉套餐"
        assert len(result["items"]) == 1
        assert result["items"][0]["food_name"] == "鸡胸肉沙拉"
        assert result["items"][0]["estimated_price_range"] == [28.0, 42.0]

    @pytest.mark.asyncio
    async def test_analyze_food_photo_extracts_json_from_wrapped_text(self):
        svc = _build_service()
        svc.qwen_client.recognize_image = AsyncMock(return_value=(
            "分析如下：\n"
            "{\n"
            "  \"items\": [{\"food_name\": \"牛肉饭\", \"estimated_ingredients\": [\"牛肉\", \"米饭\"],"
            " \"nutrition_sources\": {\"protein\": [\"牛肉\"], \"carbohydrates\": [\"米饭\"],"
            " \"fat\": [], \"fiber\": [], \"vitamins_minerals\": []},"
            " \"estimated_price_range\": [35, 25], \"confidence\": 1.3}],"
            "  \"scene_summary\": \"盖饭\"\n"
            "}\n"
            "谢谢"
        ))

        result = await svc.analyze_food_photo(image_base64="fake")

        assert len(result["items"]) == 1
        assert result["items"][0]["food_name"] == "牛肉饭"
        assert result["items"][0]["estimated_price_range"] == [25.0, 35.0]
        assert result["items"][0]["confidence"] == 1.0


class TestBuildPlanningPayload:
    def test_basic_planning(self):
        svc = _build_service()
        dishes = [DishInfo(name="A", estimated_calories=300, tags=[])]
        constraints = svc.health_profile_parser.parse(
            profile=None, health=None, daily_status=None,
            user_tags=None, preferences=None, meal_budget=None, target_calories=None,
        )
        result = svc._build_planning_payload(
            mode=UnifiedMode.STANDARD,
            dishes=dishes,
            recommendations=dishes,
            warnings=[],
            blocked_dishes=[],
            recommendation_reason="测试",
            budget_summary={"estimated_cost": 30, "budget": 100, "within_budget": True, "message": "ok"},
            calorie_summary={"estimated_total": 300, "target": 600, "within_target": True, "message": "ok"},
            validation_result={"validation_checks": [], "failed_checks": [], "needs_replan": False},
            source_evidence=None,
            user_context=None,
            nutrition_constraints=constraints,
            generation_trace={"enabled": False},
        )
        assert result.domain == "dining"
        assert len(result.sections) >= 2
