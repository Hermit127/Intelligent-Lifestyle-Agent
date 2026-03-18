"""Comprehensive tests for WeatherContextService, ModePolicyService, PlanningValidator, MealLoggingService."""

import pytest
from datetime import date

from app.constants.modes import UnifiedMode
from app.schemas.dining import AllergyWarning, DishInfo, NutritionEstimate
from app.schemas.travel import ActivityItem, DayItinerary, RouteInfo
from app.services.context.weather_context_service import WeatherContext, WeatherContextService, DayWeatherContext
from app.services.health.meal_logging_service import MealLoggingService
from app.services.policy.mode_policy_service import ModePolicyService
from app.services.validation.planning_validator import PlanningValidator


def _dish(name="测试", calories=300, tags=None, price=None, nutrition=None):
    return DishInfo(
        name=name, estimated_calories=calories, tags=tags or [], price=price,
        nutrition=nutrition,
    )


# ═══════════════════════════════════════════════════════════════════════
# WeatherContextService
# ═══════════════════════════════════════════════════════════════════════

class TestWeatherContextService:
    def test_build_unknown(self):
        ctx = WeatherContextService.build()
        assert ctx.condition == "unknown"
        assert ctx.is_hot is False
        assert ctx.is_cold is False

    def test_build_from_hint_rainy(self):
        ctx = WeatherContextService.build(weather_hint="小雨转中雨")
        assert ctx.is_rainy is True
        assert "rainy" in ctx.summary

    def test_build_from_real_time(self):
        ctx = WeatherContextService.build(
            real_time_weather={"weather": "晴", "temperature": "32"},
        )
        assert ctx.condition == "晴"
        assert ctx.temperature_c == 32.0
        assert ctx.is_hot is True

    def test_build_from_forecast(self):
        ctx = WeatherContextService.build(
            weather_forecast={
                "forecast_days": [
                    {"weather_type": "多云", "temperature_range": "5-8", "date": "2025-05-01"},
                ],
            },
        )
        assert ctx.temperature_c is not None
        assert ctx.is_cold is True

    def test_build_extreme_typhoon(self):
        ctx = WeatherContextService.build(weather_hint="台风")
        assert ctx.is_extreme is True
        assert "extreme" in ctx.summary

    def test_rain_probability_threshold(self):
        ctx = WeatherContextService.build(
            weather_forecast={"overall_rain_probability": 50},
        )
        assert ctx.is_rainy is True

    def test_rain_probability_below_threshold(self):
        ctx = WeatherContextService.build(
            weather_forecast={"overall_rain_probability": 20},
        )
        assert ctx.is_rainy is False

    def test_dining_weights_hot(self):
        ctx = WeatherContextService.build(
            real_time_weather={"weather": "晴", "temperature": "35"},
        )
        assert ctx.dining_weights["light_food_boost"] > 1.0
        assert ctx.dining_weights["hydration_boost"] > 1.0

    def test_dining_weights_cold(self):
        ctx = WeatherContextService.build(
            real_time_weather={"weather": "阴", "temperature": "5"},
        )
        assert ctx.dining_weights["hot_food_boost"] > 1.0
        assert ctx.dining_weights["soup_boost"] > 1.0

    def test_dining_weights_rainy(self):
        ctx = WeatherContextService.build(weather_hint="暴雨")
        assert ctx.dining_weights["nearby_restaurant_boost"] > 1.0
        assert ctx.dining_weights["indoor_restaurant_boost"] > 1.0

    def test_travel_weights_rainy(self):
        ctx = WeatherContextService.build(weather_hint="中雨")
        assert ctx.travel_weights["outdoor_boost"] < 1.0
        assert ctx.travel_weights["indoor_boost"] > 1.0

    def test_travel_weights_extreme(self):
        ctx = WeatherContextService.build(weather_hint="台风")
        assert ctx.travel_weights["weather_safety_boost"] > 1.0
        assert ctx.travel_weights["distance_penalty"] > 1.0

    def test_travel_weights_sunny(self):
        ctx = WeatherContextService.build(
            real_time_weather={"weather": "晴", "temperature": "25"},
        )
        assert ctx.travel_weights["outdoor_boost"] > 1.0

    def test_per_day_contexts(self):
        ctx = WeatherContextService.build(
            weather_forecast={
                "forecast_days": [
                    {"date": "2025-05-01", "weather_type": "晴", "temperature_range": "20-28"},
                    {"date": "2025-05-02", "weather_type": "暴雨", "temperature_range": "18-22", "rain_probability": 80},
                ],
            },
        )
        assert len(ctx.per_day) == 2
        assert ctx.per_day[0].is_rainy is False
        assert ctx.per_day[1].is_rainy is True

    def test_extract_temperature_from_range(self):
        assert WeatherContextService._extract_temperature_from_range("20-28") == 24.0
        assert WeatherContextService._extract_temperature_from_range("") is None
        assert WeatherContextService._extract_temperature_from_range("30") == 30.0

    def test_summary_format(self):
        ctx = WeatherContextService.build(
            real_time_weather={"weather": "晴", "temperature": "25"},
            weather_forecast={"overall_rain_probability": 10},
        )
        assert "晴" in ctx.summary
        assert "25C" in ctx.summary

    def test_pick_temperature_priority(self):
        temp = WeatherContextService._pick_temperature(
            weather_forecast={
                "forecast_days": [{"temperature_range": "20-28"}],
            },
            real_time_weather={"temperature": "30"},
        )
        assert temp == 30.0

    def test_pick_temperature_forecast_fallback(self):
        temp = WeatherContextService._pick_temperature(
            weather_forecast={
                "forecast_days": [{"temperature_range": "20-28"}],
            },
            real_time_weather=None,
        )
        assert temp == 24.0


# ═══════════════════════════════════════════════════════════════════════
# ModePolicyService
# ═══════════════════════════════════════════════════════════════════════

class TestModePolicyService:
    def test_conservative_policy(self):
        p = ModePolicyService.get_policy(mode="conservative", domain="dining")
        assert p["mode"] == "conservative"
        assert p["safety_multiplier"] > 1.0
        assert p["novelty_multiplier"] < 1.0

    def test_standard_policy(self):
        p = ModePolicyService.get_policy(mode="standard", domain="dining")
        assert p["mode"] == "standard"
        assert p["safety_multiplier"] == 1.0

    def test_exploratory_policy(self):
        p = ModePolicyService.get_policy(mode="exploratory", domain="dining")
        assert p["mode"] == "exploratory"
        assert p["novelty_multiplier"] > 1.0
        assert p["diversity_multiplier"] > 1.0

    def test_dining_score_weights_sum_to_one(self):
        for mode_name in ["conservative", "standard", "exploratory"]:
            p = ModePolicyService.get_policy(mode=mode_name, domain="dining")
            total = sum(p["dining_score_weights"].values())
            assert abs(total - 1.0) < 0.01, f"{mode_name} dining weights sum={total}"

    def test_travel_score_weights_reasonable(self):
        for mode_name in ["conservative", "standard", "exploratory"]:
            p = ModePolicyService.get_policy(mode=mode_name, domain="travel")
            total = sum(p["travel_score_weights"].values())
            assert 0.85 <= total <= 1.05, f"{mode_name} travel weights sum={total}"

    def test_enum_mode_input(self):
        p = ModePolicyService.get_policy(mode=UnifiedMode.CONSERVATIVE, domain="dining")
        assert p["mode"] == "conservative"

    def test_none_mode_defaults_to_standard(self):
        p = ModePolicyService.get_policy(mode=None, domain="dining")
        assert p["mode"] == "standard"


# ═══════════════════════════════════════════════════════════════════════
# PlanningValidator - Dining
# ═══════════════════════════════════════════════════════════════════════

class TestPlanningValidatorDining:
    def test_all_passed(self):
        dishes = [_dish("A")]
        result = PlanningValidator.validate_dining_plan(
            recommendations=dishes, warnings=[], budget_summary=None, calorie_summary=None,
        )
        assert result["needs_replan"] is False
        assert not result["failed_checks"]

    def test_allergy_warning_non_blocked(self):
        warning = AllergyWarning(
            dish_name="虾", allergens=["海鲜"], severity="high",
            highlight="red", message="潜在过敏风险", blocked=False,
            rule_type="allergy",
        )
        result = PlanningValidator.validate_dining_plan(
            recommendations=[_dish("虾")], warnings=[warning],
            budget_summary=None, calorie_summary=None,
        )
        assert "allergy_safety" in result["failed_checks"]
        assert result["needs_replan"] is True

    def test_calorie_within_target(self):
        result = PlanningValidator.validate_dining_plan(
            recommendations=[_dish("A")], warnings=[],
            budget_summary=None,
            calorie_summary={"within_target": True, "message": "ok"},
        )
        checks = {c["key"]: c for c in result["validation_checks"]}
        assert checks["nutrition_limit"]["status"] == "passed"

    def test_calorie_over_target(self):
        result = PlanningValidator.validate_dining_plan(
            recommendations=[_dish("A")], warnings=[],
            budget_summary=None,
            calorie_summary={"within_target": False, "message": "超标"},
        )
        assert "nutrition_limit" in result["failed_checks"]
        assert any("热量" in a for a in result["adjustment_actions"])

    def test_budget_within(self):
        result = PlanningValidator.validate_dining_plan(
            recommendations=[_dish("A")], warnings=[],
            budget_summary={"within_budget": True, "message": "ok"},
            calorie_summary=None,
        )
        checks = {c["key"]: c for c in result["validation_checks"]}
        assert checks["budget_limit"]["status"] == "passed"

    def test_budget_over(self):
        result = PlanningValidator.validate_dining_plan(
            recommendations=[_dish("A")], warnings=[],
            budget_summary={"within_budget": False, "message": "超出"},
            calorie_summary=None,
        )
        assert "budget_limit" in result["failed_checks"]

    def test_blocked_dishes_passed(self):
        result = PlanningValidator.validate_dining_plan(
            recommendations=[_dish("A")], warnings=[],
            budget_summary=None, calorie_summary=None,
            blocked_dishes=[_dish("B")],
        )
        checks = {c["key"]: c for c in result["validation_checks"]}
        assert checks["allergy_safety"]["status"] == "passed"
        assert "前置剔除" in checks["allergy_safety"]["detail"]


# ═══════════════════════════════════════════════════════════════════════
# PlanningValidator - Travel
# ═══════════════════════════════════════════════════════════════════════

class TestPlanningValidatorTravel:
    def _day(self, activities):
        return DayItinerary(
            date="2025-05-01",
            day_title="Day 1",
            activities=[
                ActivityItem(time=a[0], title=a[1], location="loc", duration="2h")
                for a in activities
            ],
        )

    def test_all_passed(self):
        day = self._day([
            ("09:00", "景点"), ("12:30", "午餐"), ("15:30", "休息/自由活动"),
        ])
        result = PlanningValidator.validate_travel_plan(
            itinerary=[day], weather_forecast=None, route=None,
            current_plan_type="sunny",
        )
        assert result["needs_replan"] is False

    def test_weather_conflict(self):
        day = self._day([("09:00", "景点"), ("12:30", "午餐")])
        result = PlanningValidator.validate_travel_plan(
            itinerary=[day],
            weather_forecast={"overall_rain_probability": 80},
            route=None, current_plan_type="sunny",
        )
        assert "weather_conflict" in result["failed_checks"]
        assert result["needs_replan"] is True

    def test_route_timeout(self):
        day = self._day([("09:00", "景点"), ("12:30", "午餐")])
        result = PlanningValidator.validate_travel_plan(
            itinerary=[day],
            weather_forecast=None,
            route=None, current_plan_type="sunny",
            route_distance_hint_km=50,
        )
        assert "route_timeout" in result["failed_checks"]

    def test_must_visit_coverage_failed(self):
        day = self._day([("09:00", "颐和园"), ("12:30", "午餐")])
        result = PlanningValidator.validate_travel_plan(
            itinerary=[day], weather_forecast=None, route=None,
            current_plan_type="sunny",
            constraint_set={"hard": {"must_visit_pois": ["故宫"]}},
        )
        assert "must_visit_coverage" in result["failed_checks"]

    def test_must_visit_coverage_passed(self):
        day = self._day([("09:00", "故宫"), ("12:30", "午餐")])
        result = PlanningValidator.validate_travel_plan(
            itinerary=[day], weather_forecast=None, route=None,
            current_plan_type="sunny",
            constraint_set={"hard": {"must_visit_pois": ["故宫"]}},
        )
        checks = {c["key"]: c for c in result["validation_checks"]}
        assert checks["must_visit_coverage"]["status"] == "passed"

    def test_rest_balance_failed(self):
        day = self._day([("09:00", "景点A"), ("14:00", "景点B")])
        result = PlanningValidator.validate_travel_plan(
            itinerary=[day], weather_forecast=None, route=None,
            current_plan_type="sunny",
        )
        assert "rest_balance" in result["failed_checks"]

    def test_budget_check_passed(self):
        day = self._day([("09:00", "景点"), ("12:30", "午餐"), ("15:30", "休息/自由活动")])
        result = PlanningValidator.validate_travel_plan(
            itinerary=[day], weather_forecast=None, route=None,
            current_plan_type="sunny",
            constraint_set={"hard": {"daily_budget_limit": 500}},
            daily_estimated_costs=[300],
        )
        checks = {c["key"]: c for c in result["validation_checks"]}
        assert checks["budget_limit"]["status"] == "passed"

    def test_budget_check_failed(self):
        day = self._day([("09:00", "景点"), ("12:30", "午餐"), ("15:30", "休息/自由活动")])
        result = PlanningValidator.validate_travel_plan(
            itinerary=[day], weather_forecast=None, route=None,
            current_plan_type="sunny",
            constraint_set={"hard": {"daily_budget_limit": 200}},
            daily_estimated_costs=[500],
        )
        assert "budget_limit" in result["failed_checks"]


# ═══════════════════════════════════════════════════════════════════════
# MealLoggingService
# ═══════════════════════════════════════════════════════════════════════

class TestMealLoggingService:
    def test_build_preview(self):
        dishes = [_dish("A", calories=300), _dish("B", calories=200)]
        preview = MealLoggingService.build_preview(recommendations=dishes)
        assert preview["meal_type"] == "lunch"
        assert preview["total_calories"] == 500
        assert len(preview["dishes"]) == 2

    def test_build_preview_limits_to_three(self):
        dishes = [_dish(f"D{i}", calories=100) for i in range(10)]
        preview = MealLoggingService.build_preview(recommendations=dishes)
        assert len(preview["dishes"]) == 3

    def test_build_preview_with_nutrition(self):
        nutrition = NutritionEstimate(
            calories_per_100g=200,
            macros_g={"protein": 20, "carbs": 30, "fat": 10},
        )
        dishes = [_dish("A", calories=400, nutrition=nutrition)]
        preview = MealLoggingService.build_preview(recommendations=dishes)
        assert preview["dishes"][0]["protein_g"] == 20.0

    def test_risk_tips_high_sodium(self):
        tips = MealLoggingService._build_risk_tips(
            dishes=[{"sodium_mg": 2000}], notes=None,
        )
        assert any("钠" in t for t in tips)

    def test_risk_tips_high_sugar(self):
        tips = MealLoggingService._build_risk_tips(
            dishes=[{"sugar_g": 40}], notes=None,
        )
        assert any("糖" in t for t in tips)

    def test_risk_tips_high_calories(self):
        tips = MealLoggingService._build_risk_tips(
            dishes=[{"calories_kcal": 1000}], notes=None,
        )
        assert any("热量" in t for t in tips)

    def test_risk_tips_with_notes(self):
        tips = MealLoggingService._build_risk_tips(
            dishes=[{"sodium_mg": 2000}], notes="额外提示",
        )
        assert "额外提示" in tips

    def test_risk_tips_no_risk(self):
        tips = MealLoggingService._build_risk_tips(dishes=[{}], notes=None)
        assert any("已同步" in t for t in tips)

    def test_bind_analysis_id(self):
        preview = {"dishes": [], "source_analysis_id": None}
        result = MealLoggingService.bind_analysis_id(preview, 42)
        assert result["source_analysis_id"] == 42

    def test_bind_analysis_id_none(self):
        result = MealLoggingService.bind_analysis_id(None, 42)
        assert result is None

    def test_macro_value_alternatives(self):
        assert MealLoggingService._macro_value({"protein": 20}, "protein") == 20.0
        assert MealLoggingService._macro_value({"protein_g": 15}, "protein") == 15.0
        assert MealLoggingService._macro_value({}, "protein") == 0.0
