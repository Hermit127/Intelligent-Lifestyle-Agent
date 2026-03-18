import json
from types import SimpleNamespace

import pytest

from app.schemas.dining import DishInfo
from app.services.dining.dining_service import DiningService
from app.services.dining.health_profile_parser import HealthProfileParser
from app.services.dining.multi_objective_ranker import MultiObjectiveRanker
from app.services.dining.safety_filter import SafetyFilter


class _FakeToolExecutor:
    async def execute(self, tool_name, payload):
        if tool_name == "dining.dish_analysis":
            return SimpleNamespace(
                data={
                    "宫保鸡丁": {
                        "ingredients": ["鸡肉", "花生"],
                        "allergens": ["花生"],
                        "calories": 420,
                        "calories_per_100g": 210,
                        "macros_g": {"protein": 22, "carbs": 15, "fat": 28},
                        "tags": ["高蛋白", "高脂"],
                        "recommendation_score": 0.72,
                    },
                    "蒜蓉西兰花": {
                        "ingredients": ["西兰花", "大蒜"],
                        "allergens": [],
                        "calories": 80,
                        "calories_per_100g": 40,
                        "macros_g": {"protein": 4, "carbs": 8, "fat": 3},
                        "sodium_mg_range": [120, 180],
                        "sugar_g_range": [2, 4],
                        "fiber_g": 5,
                        "tags": ["低脂", "蔬菜", "清淡"],
                        "recommendation_score": 0.9,
                        "recommendation_reason": "清爽低脂",
                    },
                    "可乐": {
                        "ingredients": ["糖", "碳酸水"],
                        "allergens": [],
                        "calories": 160,
                        "calories_per_100g": 45,
                        "macros_g": {"protein": 0, "carbs": 40, "fat": 0},
                        "sugar_g_range": [35, 40],
                        "tags": ["高糖", "含糖饮料"],
                        "recommendation_score": 0.2,
                    },
                }
            )
        raise AssertionError(f"Unexpected tool: {tool_name}")


@pytest.mark.asyncio
async def test_dining_service_filters_unsafe_dishes_before_ranking():
    service = DiningService()
    service.tool_executor = _FakeToolExecutor()

    result = await service.recognize_and_analyze(
        image_base64="fake",
        user_allergies=json.dumps(["花生"], ensure_ascii=False),
        user_tags=["控糖"],
        dietary_preferences=json.dumps(["减脂"], ensure_ascii=False),
        forbidden_items=["可乐"],
        recognized_menu_text="宫保鸡丁 | 38元\n蒜蓉西兰花 | 18元\n可乐 | 8元",
        user_context={
            "profile": {
                "allergies": ["花生"],
                "dietary_preferences": ["减脂"],
                "health_goals": ["控糖"],
                "medical_restrictions": [],
                "forbidden_foods": ["可乐"],
            },
            "health": {"target_calories": 1600},
            "dining_history": [],
            "resolved_constraints": [],
        },
    )

    recommendation_names = [dish.name for dish in result["recommendations"]]
    blocked_names = [dish.name for dish in result["blocked_dishes"]]

    assert "宫保鸡丁" not in recommendation_names
    assert "可乐" not in recommendation_names
    assert "蒜蓉西兰花" in recommendation_names
    assert "宫保鸡丁" in blocked_names
    assert "可乐" in blocked_names
    assert result["recommendations"][0].score_breakdown is not None
    assert result["recommendations"][0].why_recommended
    assert result["nutrition_constraints"]["health_goals"]
    assert result["generation_pipeline"]["enabled"] is True


def test_health_profile_parser_builds_structured_constraints():
    constraints = HealthProfileParser.parse(
        profile={
            "allergies": ["花生"],
            "health_goals": ["控糖", "高蛋白"],
            "medical_restrictions": ["高血压"],
            "forbidden_foods": ["可乐"],
        },
        health={"target_calories": 1800, "calorie_today": {"total_calories": 900}},
        daily_status={"status_list": ["训练日"]},
        user_tags=["减脂"],
        preferences=["低盐"],
        meal_budget=80,
        target_calories=500,
        resolved_constraints=[{"namespace": "medical_constraint", "value": "痛风"}],
    )

    assert "blood_sugar_control" in constraints.health_goals
    assert "high_protein" in constraints.health_goals
    assert "hypertension" in constraints.medical_restrictions
    assert "gout" in constraints.medical_restrictions
    assert constraints.min_protein_g >= 30
    assert constraints.max_sodium_mg is not None
    assert "可乐" in constraints.forbidden_items


def test_safety_filter_blocks_allergy_medical_and_forbidden_items():
    constraints = HealthProfileParser.parse(
        profile={
            "allergies": ["花生"],
            "health_goals": ["控糖"],
            "medical_restrictions": ["糖尿病"],
            "forbidden_foods": ["酒"],
        },
        health={},
        daily_status={},
        user_tags=None,
        preferences=None,
        meal_budget=None,
        target_calories=None,
    )
    filter_service = SafetyFilter()
    dishes = [
        DishInfo(name="宫保鸡丁", allergens=["花生"], ingredients=["鸡肉", "花生"], tags=["高蛋白"]),
        DishInfo(name="可乐", ingredients=["糖"], tags=["高糖"]),
        DishInfo(name="啤酒", ingredients=["麦芽"], tags=["酒精"]),
        DishInfo(name="清炒时蔬", ingredients=["青菜"], tags=["清淡"]),
    ]

    safe_dishes, blocked_dishes, warnings = filter_service.filter_candidates(
        dishes=dishes,
        constraints=constraints,
    )

    assert [dish.name for dish in safe_dishes] == ["清炒时蔬"]
    assert {dish.name for dish in blocked_dishes} == {"宫保鸡丁", "可乐", "啤酒"}
    assert all(warning.blocked for warning in warnings)


def test_multi_objective_ranker_populates_structured_scores():
    constraints = HealthProfileParser.parse(
        profile={"allergies": [], "health_goals": ["增肌"], "medical_restrictions": [], "forbidden_foods": []},
        health={"target_calories": 2200},
        daily_status={"status_list": ["训练日"]},
        user_tags=["高蛋白"],
        preferences=["高蛋白"],
        meal_budget=100,
        target_calories=700,
    )
    dishes = [
        DishInfo(
            name="鸡胸肉沙拉",
            price="38元",
            tags=["高蛋白", "低脂"],
            estimated_calories=260,
            nutrition={"calories_per_100g": 130, "macros_g": {"protein": 30, "carbs": 12, "fat": 8}},
        ),
        DishInfo(
            name="炸鸡拼盘",
            price="58元",
            tags=["高脂", "油炸"],
            estimated_calories=620,
            nutrition={"calories_per_100g": 280, "macros_g": {"protein": 18, "carbs": 20, "fat": 40}},
        ),
    ]

    ranked = MultiObjectiveRanker().rank(
        dishes=dishes,
        constraints=constraints,
        mode="standard",
        user_tags=["高蛋白"],
        preferences=["高蛋白"],
        daily_status={"status_list": ["训练日"]},
        history=[],
    )

    assert ranked[0].name == "鸡胸肉沙拉"
    assert ranked[0].score_breakdown is not None
    assert ranked[0].score_breakdown.health_score > ranked[1].score_breakdown.health_score
