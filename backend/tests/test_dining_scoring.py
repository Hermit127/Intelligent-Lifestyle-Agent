"""Tests for DiningService._generate_recommendations mode-specific branches."""

import pytest
from unittest.mock import MagicMock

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
    svc.safety_filter = SafetyFilter()
    svc.health_profile_parser = HealthProfileParser()
    svc.ranker = MultiObjectiveRanker()
    svc.explanation_service = ExplanationService()
    svc.meal_logging_service = MealLoggingService()
    svc.gier_pipeline = MagicMock()
    svc.tool_registry = MagicMock()
    svc.tool_executor = MagicMock()
    return svc


class TestGenerateRecommendations:
    def _recommend(self, svc, dishes, **kwargs):
        defaults = dict(
            mode=UnifiedMode.STANDARD.value,
            user_tags=None,
            preferences=None,
            daily_status=None,
            target_calories=None,
            meal_budget=None,
        )
        defaults.update(kwargs)
        return svc._generate_recommendations(dishes, **defaults)

    def test_exploratory_favors_creative(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="创意菜", estimated_calories=300, tags=["创新", "特色"]),
            DishInfo(name="家常菜", estimated_calories=300, tags=["家常"]),
        ]
        result = self._recommend(svc, dishes, mode=UnifiedMode.EXPLORATORY.value)
        assert result[0].name == "创意菜"

    def test_conservative_favors_matched_prefs(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="素食A", estimated_calories=200, tags=["素食", "低脂"]),
            DishInfo(name="随机B", estimated_calories=300, tags=["重口味"]),
        ]
        result = self._recommend(svc, dishes, mode=UnifiedMode.CONSERVATIVE.value, preferences=["素食"])
        assert result[0].name == "素食A"

    def test_standard_nutrition_boost(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="健康A", estimated_calories=250, tags=["低脂", "高蛋白", "营养均衡"]),
            DishInfo(name="普通B", estimated_calories=300, tags=[]),
        ]
        result = self._recommend(svc, dishes)
        assert result[0].name == "健康A"

    def test_sick_status_prefers_light(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="清淡粥", estimated_calories=150, tags=["清淡", "易消化"]),
            DishInfo(name="麻辣火锅", estimated_calories=800, tags=["重口味"]),
        ]
        result = self._recommend(svc, dishes, daily_status={"status_list": ["生病"]})
        assert result[0].name == "清淡粥"

    def test_training_day_prefers_protein(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="鸡胸肉", estimated_calories=300, tags=["高蛋白"]),
            DishInfo(name="白米饭", estimated_calories=300, tags=["主食"]),
        ]
        result = self._recommend(svc, dishes, daily_status={"status_list": ["训练日"]})
        assert result[0].name == "鸡胸肉"

    def test_party_prefers_special(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="招牌菜", estimated_calories=400, tags=["特色", "招牌"]),
            DishInfo(name="普通菜", estimated_calories=300, tags=[]),
        ]
        result = self._recommend(svc, dishes, daily_status={"status_list": ["聚餐"]})
        assert result[0].name == "招牌菜"

    def test_calorie_target_prefers_low(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="低卡菜", estimated_calories=200, tags=[]),
            DishInfo(name="高卡菜", estimated_calories=500, tags=[]),
        ]
        result = self._recommend(svc, dishes, target_calories=600)
        assert result[0].name == "低卡菜"

    def test_budget_prefers_cheap(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="便宜菜", estimated_calories=200, price="15元", tags=[]),
            DishInfo(name="贵菜", estimated_calories=200, price="80元", tags=[]),
        ]
        result = self._recommend(svc, dishes, meal_budget=100)
        assert result[0].name == "便宜菜"

    def test_overtime_energy_boost(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="能量餐", estimated_calories=400, tags=["高能量"]),
            DishInfo(name="普通菜", estimated_calories=300, tags=[]),
        ]
        result = self._recommend(svc, dishes, daily_status={"status_list": ["熬夜"]})
        assert result[0].name == "能量餐"

    def test_conservative_penalizes_creative(self):
        svc = _build_service()
        dishes = [
            DishInfo(name="创新菜", estimated_calories=300, tags=["创新", "特色"]),
            DishInfo(name="家常菜", estimated_calories=300, tags=["家常", "素食"]),
        ]
        result = self._recommend(svc, dishes, mode=UnifiedMode.CONSERVATIVE.value, preferences=["家常", "素食"])
        assert result[0].name == "家常菜"

    def test_empty_dishes(self):
        svc = _build_service()
        result = self._recommend(svc, [])
        assert result == []

    def test_returns_all_sorted(self):
        svc = _build_service()
        dishes = [DishInfo(name=f"菜{i}", estimated_calories=200, tags=[]) for i in range(10)]
        result = self._recommend(svc, dishes)
        assert len(result) == 10
