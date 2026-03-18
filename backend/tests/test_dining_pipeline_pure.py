"""Comprehensive tests for dining pipeline pure-logic components.

Covers SafetyFilter, MultiObjectiveRanker, ExplanationService,
HealthProfileParser, and DiningService helper methods.
"""

import json
import pytest

from app.schemas.dining import (
    AllergyWarning,
    DishExplanation,
    DishInfo,
    NutritionEstimate,
    RecommendationScoreBreakdown,
)
from app.services.context.weather_context_service import WeatherContext
from app.services.dining.explanation_service import ExplanationService
from app.services.dining.health_profile_parser import HealthProfileParser, NutritionConstraints
from app.services.dining.multi_objective_ranker import MultiObjectiveRanker
from app.services.dining.safety_filter import SafetyFilter


def _dish(
    name="测试菜",
    ingredients=None,
    allergens=None,
    calories=300,
    tags=None,
    price=None,
    category=None,
    nutrition=None,
):
    return DishInfo(
        name=name,
        ingredients=ingredients or [],
        allergens=allergens or [],
        estimated_calories=calories,
        tags=tags or [],
        price=price,
        category=category,
        nutrition=nutrition,
    )


def _constraints(**kwargs):
    return NutritionConstraints(**kwargs)


# ═══════════════════════════════════════════════════════════════════════
# SafetyFilter
# ═══════════════════════════════════════════════════════════════════════

class TestSafetyFilter:
    def setup_method(self):
        self.f = SafetyFilter()

    def test_all_safe_dishes_pass(self):
        dishes = [_dish(name="白饭"), _dish(name="蔬菜")]
        safe, blocked, warnings = self.f.filter_candidates(
            dishes=dishes, constraints=_constraints()
        )
        assert len(safe) == 2
        assert len(blocked) == 0
        assert len(warnings) == 0

    def test_allergy_blocks_by_allergens_field(self):
        dishes = [_dish(name="花生鸡丁", allergens=["花生"])]
        safe, blocked, warnings = self.f.filter_candidates(
            dishes=dishes, constraints=_constraints(allergies=["花生"])
        )
        assert len(safe) == 0
        assert len(blocked) == 1
        assert warnings[0].severity == "high"
        assert warnings[0].rule_type == "allergy"
        assert blocked[0].filtered_out is True

    def test_allergy_blocks_by_ingredients_match(self):
        dishes = [_dish(name="海鲜粥", ingredients=["虾仁", "蟹肉"])]
        safe, blocked, warnings = self.f.filter_candidates(
            dishes=dishes, constraints=_constraints(allergies=["虾"])
        )
        assert len(blocked) == 1
        assert "过敏原" in warnings[0].message

    def test_medical_restriction_blocks(self):
        dishes = [_dish(name="油炸鸡排", tags=["油炸"])]
        safe, blocked, warnings = self.f.filter_candidates(
            dishes=dishes, constraints=_constraints(hard_avoid_tags=["油炸"])
        )
        assert len(blocked) == 1
        assert warnings[0].rule_type == "medical_restriction"

    def test_medical_restriction_in_ingredients(self):
        dishes = [_dish(name="糖醋鱼", ingredients=["白砂糖大量"])]
        safe, blocked, warnings = self.f.filter_candidates(
            dishes=dishes, constraints=_constraints(hard_avoid_tags=["白砂糖"])
        )
        assert len(blocked) == 1

    def test_forbidden_item_blocks(self):
        dishes = [_dish(name="牛肉面", ingredients=["牛肉"])]
        safe, blocked, warnings = self.f.filter_candidates(
            dishes=dishes, constraints=_constraints(forbidden_items=["不吃牛肉"])
        )
        assert len(blocked) == 1
        assert "禁食项" in warnings[0].message

    def test_forbidden_item_normalized(self):
        dishes = [_dish(name="牛排")]
        safe, blocked, warnings = self.f.filter_candidates(
            dishes=dishes, constraints=_constraints(forbidden_items=["禁牛"])
        )
        assert len(blocked) == 1

    def test_mixed_safe_and_blocked(self):
        dishes = [
            _dish(name="白米饭"),
            _dish(name="花生酱拌面", allergens=["花生"]),
            _dish(name="蒜蓉西兰花"),
        ]
        safe, blocked, warnings = self.f.filter_candidates(
            dishes=dishes, constraints=_constraints(allergies=["花生"])
        )
        assert len(safe) == 2
        assert len(blocked) == 1

    def test_priority_allergy_over_medical(self):
        dishes = [_dish(name="花生酱", allergens=["花生"], tags=["高糖"])]
        safe, blocked, warnings = self.f.filter_candidates(
            dishes=dishes,
            constraints=_constraints(allergies=["花生"], hard_avoid_tags=["高糖"]),
        )
        assert warnings[0].rule_type == "allergy"


# ═══════════════════════════════════════════════════════════════════════
# HealthProfileParser
# ═══════════════════════════════════════════════════════════════════════

class TestHealthProfileParser:
    def test_empty_profile(self):
        c = HealthProfileParser.parse(
            profile=None, health=None, daily_status=None,
            user_tags=None, preferences=None, meal_budget=None, target_calories=None,
        )
        assert isinstance(c, NutritionConstraints)

    def test_allergies_from_profile(self):
        c = HealthProfileParser.parse(
            profile={"allergies": ["花生", "海鲜"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "花生" in c.allergies
        assert "海鲜" in c.allergies

    def test_goal_aliases(self):
        c = HealthProfileParser.parse(
            profile={"health_goals": ["控糖", "减脂"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "blood_sugar_control" in c.health_goals
        assert "fat_loss" in c.health_goals

    def test_medical_aliases(self):
        c = HealthProfileParser.parse(
            profile={"medical_restrictions": ["糖尿病", "痛风"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "diabetes" in c.medical_restrictions
        assert "gout" in c.medical_restrictions

    def test_forbidden_foods(self):
        c = HealthProfileParser.parse(
            profile={"forbidden_foods": ["猪肉"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "猪肉" in c.forbidden_items

    def test_user_tags_merge_goals(self):
        c = HealthProfileParser.parse(
            profile=None, health=None, daily_status=None,
            user_tags=["增肌", "高蛋白"],
            preferences=None, meal_budget=None, target_calories=None,
        )
        assert "muscle_gain" in c.health_goals
        assert "high_protein" in c.health_goals

    def test_daily_status_sick(self):
        c = HealthProfileParser.parse(
            profile=None, health=None,
            daily_status={"status_list": ["生病"]},
            user_tags=None, preferences=None, meal_budget=None, target_calories=None,
        )
        assert "清淡" in c.soft_prefer_tags

    def test_daily_status_training(self):
        c = HealthProfileParser.parse(
            profile=None, health=None,
            daily_status={"status_list": ["训练日"]},
            user_tags=None, preferences=None, meal_budget=None, target_calories=None,
        )
        assert c.min_protein_g >= 30

    def test_daily_status_overnight(self):
        c = HealthProfileParser.parse(
            profile=None, health=None,
            daily_status={"status_list": ["熬夜"]},
            user_tags=None, preferences=None, meal_budget=None, target_calories=None,
        )
        assert "高糖" in c.hard_avoid_tags

    def test_forbidden_from_status_text(self):
        c = HealthProfileParser.parse(
            profile=None, health=None,
            daily_status={"status_list": ["不吃辣"]},
            user_tags=None, preferences=None, meal_budget=None, target_calories=None,
        )
        assert "不吃辣" in c.forbidden_items

    def test_blood_sugar_control_rules(self):
        c = HealthProfileParser.parse(
            profile={"health_goals": ["控糖"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "高糖" in c.hard_avoid_tags
        assert c.max_sugar_g == 18

    def test_fat_loss_rules(self):
        c = HealthProfileParser.parse(
            profile={"health_goals": ["减脂"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "高脂" in c.hard_avoid_tags
        assert c.max_fat_g == 25
        assert "低脂" in c.soft_prefer_tags

    def test_muscle_gain_rules(self):
        c = HealthProfileParser.parse(
            profile={"health_goals": ["增肌"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert c.min_protein_g >= 25
        assert "高蛋白" in c.soft_prefer_tags

    def test_low_sodium_rules(self):
        c = HealthProfileParser.parse(
            profile={"health_goals": ["低盐"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "高盐" in c.hard_avoid_tags
        assert c.max_sodium_mg == 800

    def test_low_purine_rules(self):
        c = HealthProfileParser.parse(
            profile={"health_goals": ["低嘌呤"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "高嘌呤" in c.hard_avoid_tags
        assert "内脏" in c.hard_avoid_tags

    def test_calorie_control_rules(self):
        c = HealthProfileParser.parse(
            profile={"health_goals": ["控卡"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=2000,
        )
        assert "高热量" in c.hard_avoid_tags

    def test_diabetes_medical_rules(self):
        c = HealthProfileParser.parse(
            profile={"medical_restrictions": ["糖尿病"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "高糖" in c.hard_avoid_tags
        assert c.max_sugar_g <= 18

    def test_hypertension_medical_rules(self):
        c = HealthProfileParser.parse(
            profile={"medical_restrictions": ["高血压"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "高盐" in c.hard_avoid_tags
        assert c.max_sodium_mg <= 700

    def test_gout_medical_rules(self):
        c = HealthProfileParser.parse(
            profile={"medical_restrictions": ["痛风"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "海鲜" in c.hard_avoid_tags

    def test_kidney_disease_medical_rules(self):
        c = HealthProfileParser.parse(
            profile={"medical_restrictions": ["肾病"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "高盐" in c.hard_avoid_tags

    def test_hyperlipidemia_medical_rules(self):
        c = HealthProfileParser.parse(
            profile={"medical_restrictions": ["高血脂"]},
            health=None, daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert "高脂" in c.hard_avoid_tags

    def test_remaining_calories_calculation(self):
        c = HealthProfileParser.parse(
            profile=None,
            health={"target_calories": 2000, "calorie_today": {"total_calories": 800}},
            daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert c.remaining_daily_calories == 1200

    def test_remaining_calories_no_intake(self):
        c = HealthProfileParser.parse(
            profile=None,
            health={"target_calories": 2000},
            daily_status=None, user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert c.remaining_daily_calories == 2000

    def test_budget_and_target_calories_forwarded(self):
        c = HealthProfileParser.parse(
            profile=None, health=None, daily_status=None,
            user_tags=None, preferences=None,
            meal_budget=80, target_calories=600,
        )
        assert c.meal_budget == 80
        assert c.target_calories == 600

    def test_resolved_constraints_allergy(self):
        c = HealthProfileParser.parse(
            profile=None, health=None, daily_status=None,
            user_tags=None, preferences=None,
            meal_budget=None, target_calories=None,
            resolved_constraints=[
                {"namespace": "allergy", "value": "牛奶"},
                {"namespace": "health_goal", "value": "控糖"},
                {"namespace": "medical_constraint", "value": "高血压"},
                {"namespace": "forbidden_food", "value": "猪肝"},
            ],
        )
        assert "牛奶" in c.allergies
        assert "blood_sugar_control" in c.health_goals
        assert "hypertension" in c.medical_restrictions
        assert "猪肝" in c.forbidden_items

    def test_dedupe(self):
        c = HealthProfileParser.parse(
            profile={"allergies": ["花生", "花生"], "health_goals": ["控糖", "控糖"]},
            health=None, daily_status=None,
            user_tags=["控糖"], preferences=None,
            meal_budget=None, target_calories=None,
        )
        assert c.allergies.count("花生") == 1
        assert c.health_goals.count("blood_sugar_control") == 1


# ═══════════════════════════════════════════════════════════════════════
# MultiObjectiveRanker
# ═══════════════════════════════════════════════════════════════════════

class TestMultiObjectiveRanker:
    def setup_method(self):
        self.r = MultiObjectiveRanker()

    def test_empty_dishes(self):
        result = self.r.rank(
            dishes=[], constraints=_constraints(), mode="standard",
            user_tags=None, preferences=None, daily_status=None,
        )
        assert result == []

    def test_rank_preserves_all_dishes(self):
        dishes = [_dish(name="A"), _dish(name="B"), _dish(name="C")]
        result = self.r.rank(
            dishes=dishes, constraints=_constraints(), mode="standard",
            user_tags=None, preferences=None, daily_status=None,
        )
        assert len(result) == 3
        for dish in result:
            assert dish.score_breakdown is not None

    def test_rank_sorted_descending(self):
        dishes = [_dish(name="A", calories=100), _dish(name="B", calories=500)]
        result = self.r.rank(
            dishes=dishes, constraints=_constraints(), mode="standard",
            user_tags=None, preferences=None, daily_status=None,
        )
        scores = [d.score_breakdown.total_score for d in result]
        assert scores == sorted(scores, reverse=True)

    def test_exploratory_mode_boosts_novelty(self):
        dishes = [
            _dish(name="家常菜", tags=["家常"]),
            _dish(name="创新菜", tags=["特色", "创新"]),
        ]
        result = self.r.rank(
            dishes=dishes, constraints=_constraints(), mode="exploratory",
            user_tags=None, preferences=None, daily_status=None,
        )
        innovation = next(d for d in result if d.name == "创新菜")
        home = next(d for d in result if d.name == "家常菜")
        assert innovation.score_breakdown.taste_score >= home.score_breakdown.taste_score

    def test_conservative_mode_boosts_homestyle(self):
        dishes = [
            _dish(name="家常豆腐", tags=["家常"]),
            _dish(name="创新分子料理", tags=["创新"]),
        ]
        result = self.r.rank(
            dishes=dishes, constraints=_constraints(), mode="conservative",
            user_tags=None, preferences=None, daily_status=None,
        )
        home = next(d for d in result if d.name == "家常豆腐")
        assert home.score_breakdown.taste_score > 60

    def test_preferences_boost_taste(self):
        dishes = [
            _dish(name="A", tags=["辣"]),
            _dish(name="B", tags=[]),
        ]
        result = self.r.rank(
            dishes=dishes, constraints=_constraints(), mode="standard",
            user_tags=None, preferences=["辣"], daily_status=None,
        )
        a = next(d for d in result if d.name == "A")
        b = next(d for d in result if d.name == "B")
        assert a.score_breakdown.taste_score > b.score_breakdown.taste_score

    def test_calorie_fit_with_target(self):
        dishes = [
            _dish(name="低卡", calories=200),
            _dish(name="高卡", calories=1500),
        ]
        result = self.r.rank(
            dishes=dishes,
            constraints=_constraints(target_calories=600),
            mode="standard",
            user_tags=None, preferences=None, daily_status=None,
        )
        low = next(d for d in result if d.name == "低卡")
        high = next(d for d in result if d.name == "高卡")
        assert low.score_breakdown.calorie_fit_score >= high.score_breakdown.calorie_fit_score

    def test_budget_fit_scoring(self):
        dishes = [
            _dish(name="便宜", price="20元"),
            _dish(name="昂贵", price="500元"),
        ]
        result = self.r.rank(
            dishes=dishes,
            constraints=_constraints(meal_budget=100),
            mode="standard",
            user_tags=None, preferences=None, daily_status=None,
        )
        cheap = next(d for d in result if d.name == "便宜")
        expensive = next(d for d in result if d.name == "昂贵")
        assert cheap.score_breakdown.budget_fit_score > expensive.score_breakdown.budget_fit_score

    def test_diversity_scoring_same_category(self):
        dishes = [
            _dish(name="A", category="川菜"),
            _dish(name="B", category="川菜"),
            _dish(name="C", category="粤菜"),
        ]
        result = self.r.rank(
            dishes=dishes, constraints=_constraints(), mode="standard",
            user_tags=None, preferences=None, daily_status=None,
        )
        c = next(d for d in result if d.name == "C")
        assert c.score_breakdown.diversity_score > 60

    def test_novelty_scoring_history(self):
        dishes = [_dish(name="旧菜"), _dish(name="新菜")]
        result = self.r.rank(
            dishes=dishes, constraints=_constraints(), mode="standard",
            user_tags=None, preferences=None, daily_status=None,
            history=[{"dishes": ["旧菜"]}],
        )
        new = next(d for d in result if d.name == "新菜")
        old = next(d for d in result if d.name == "旧菜")
        assert new.score_breakdown.novelty_score > old.score_breakdown.novelty_score

    def test_health_score_prefer_tags(self):
        dishes = [
            _dish(name="A", tags=["低脂"]),
            _dish(name="B", tags=["高脂"]),
        ]
        result = self.r.rank(
            dishes=dishes,
            constraints=_constraints(soft_prefer_tags=["低脂"]),
            mode="standard",
            user_tags=None, preferences=None, daily_status=None,
        )
        a = next(d for d in result if d.name == "A")
        b = next(d for d in result if d.name == "B")
        assert a.score_breakdown.health_score > b.score_breakdown.health_score

    def test_health_score_sick_status(self):
        dishes = [
            _dish(name="A", tags=["清淡"]),
            _dish(name="B", tags=["重口"]),
        ]
        result = self.r.rank(
            dishes=dishes, constraints=_constraints(), mode="standard",
            user_tags=None, preferences=None,
            daily_status={"status_list": ["生病"]},
        )
        a = next(d for d in result if d.name == "A")
        assert a.score_breakdown.health_score > 60

    def test_weather_hot_boosts_light(self):
        wc = WeatherContext(
            condition="晴",
            temperature_c=35,
            is_hot=True,
            dining_weights={"light_food_boost": 1.2, "hydration_boost": 1.2},
        )
        dishes = [
            _dish(name="沙拉", tags=["清淡", "沙拉"]),
            _dish(name="火锅", tags=["热", "辣"]),
        ]
        result = self.r.rank(
            dishes=dishes, constraints=_constraints(), mode="standard",
            user_tags=None, preferences=None, daily_status=None,
            weather_context=wc,
        )
        salad = next(d for d in result if d.name == "沙拉")
        hotpot = next(d for d in result if d.name == "火锅")
        assert salad.score_breakdown.taste_score > hotpot.score_breakdown.taste_score

    def test_weather_cold_boosts_soup(self):
        wc = WeatherContext(
            condition="寒冷",
            temperature_c=3,
            is_cold=True,
            dining_weights={"hot_food_boost": 1.18, "soup_boost": 1.2},
        )
        dishes = [
            _dish(name="热汤面", tags=["汤", "热"]),
            _dish(name="冰淇淋", tags=["冷"]),
        ]
        result = self.r.rank(
            dishes=dishes, constraints=_constraints(), mode="standard",
            user_tags=None, preferences=None, daily_status=None,
            weather_context=wc,
        )
        soup = next(d for d in result if d.name == "热汤面")
        assert soup.score_breakdown.taste_score > 60

    def test_why_not_higher_ranked(self):
        dishes = [_dish(name="A"), _dish(name="B"), _dish(name="C")]
        result = self.r.rank(
            dishes=dishes, constraints=_constraints(), mode="standard",
            user_tags=None, preferences=None, daily_status=None,
        )
        assert result[0].why_not_higher_ranked is None
        for dish in result[1:]:
            assert dish.why_not_higher_ranked is not None

    def test_protein_goal_health_boost(self):
        nutrition = NutritionEstimate(
            calories_per_100g=150,
            macros_g={"protein": 30, "carbs": 10, "fat": 5},
        )
        dishes = [
            _dish(name="高蛋白", nutrition=nutrition),
            _dish(name="普通", calories=300),
        ]
        result = self.r.rank(
            dishes=dishes,
            constraints=_constraints(min_protein_g=20),
            mode="standard",
            user_tags=None, preferences=None, daily_status=None,
        )
        hp = next(d for d in result if d.name == "高蛋白")
        assert hp.score_breakdown.health_score > 60

    def test_fat_penalty(self):
        nutrition = NutritionEstimate(
            calories_per_100g=300,
            macros_g={"protein": 10, "carbs": 10, "fat": 50},
        )
        dishes = [_dish(name="高脂", nutrition=nutrition)]
        result = self.r.rank(
            dishes=dishes,
            constraints=_constraints(max_fat_g=20),
            mode="standard",
            user_tags=None, preferences=None, daily_status=None,
        )
        assert result[0].score_breakdown.health_score < 60


# ═══════════════════════════════════════════════════════════════════════
# ExplanationService
# ═══════════════════════════════════════════════════════════════════════

class TestExplanationService:
    def setup_method(self):
        self.e = ExplanationService()

    def test_single_dish_explanation(self):
        dishes = [_dish(name="A")]
        result = self.e.explain(
            ranked_dishes=dishes, constraints=_constraints()
        )
        assert len(result) == 1
        assert result[0].explanation is not None
        assert result[0].why_not_higher_ranked is None

    def test_multiple_dishes_have_alternatives(self):
        dishes = [_dish(name="A"), _dish(name="B"), _dish(name="C")]
        result = self.e.explain(
            ranked_dishes=dishes, constraints=_constraints()
        )
        assert result[0].better_alternative_if_any is None
        assert result[1].better_alternative_if_any is not None
        assert "A" in result[1].better_alternative_if_any

    def test_health_goal_match(self):
        breakdown = RecommendationScoreBreakdown(
            taste_score=70, health_score=70, calorie_fit_score=90,
            budget_fit_score=90, diversity_score=70, novelty_score=70,
            safety_score=100,
        )
        dishes = [_dish(name="减脂菜", tags=["低脂"])]
        dishes[0].score_breakdown = breakdown
        result = self.e.explain(
            ranked_dishes=dishes,
            constraints=_constraints(soft_prefer_tags=["低脂"]),
        )
        assert "健康目标" in result[0].why_recommended

    def test_budget_fit_explanation(self):
        breakdown = RecommendationScoreBreakdown(
            taste_score=70, health_score=70, calorie_fit_score=70,
            budget_fit_score=90, diversity_score=70, novelty_score=70,
            safety_score=100,
        )
        dishes = [_dish(name="A")]
        dishes[0].score_breakdown = breakdown
        result = self.e.explain(
            ranked_dishes=dishes, constraints=_constraints()
        )
        assert "预算" in result[0].why_recommended

    def test_calorie_fit_explanation(self):
        breakdown = RecommendationScoreBreakdown(
            taste_score=70, health_score=70, calorie_fit_score=90,
            budget_fit_score=70, diversity_score=70, novelty_score=70,
            safety_score=100,
        )
        dishes = [_dish(name="A")]
        dishes[0].score_breakdown = breakdown
        result = self.e.explain(
            ranked_dishes=dishes, constraints=_constraints()
        )
        assert "热量" in result[0].why_recommended

    def test_health_considerations_sugar(self):
        dishes = [_dish(name="甜品", tags=["甜品", "高糖"])]
        result = self.e.explain(
            ranked_dishes=dishes, constraints=_constraints()
        )
        assert any("控糖" in c for c in result[0].health_considerations)

    def test_health_considerations_salt(self):
        dishes = [_dish(name="腌菜", tags=["腌制", "高盐"])]
        result = self.e.explain(
            ranked_dishes=dishes, constraints=_constraints()
        )
        assert any("低盐" in c for c in result[0].health_considerations)

    def test_health_considerations_fat(self):
        dishes = [_dish(name="炸鸡", tags=["油炸"])]
        result = self.e.explain(
            ranked_dishes=dishes, constraints=_constraints()
        )
        assert any("脂肪" in c for c in result[0].health_considerations)

    def test_no_risk_default_consideration(self):
        dishes = [_dish(name="白饭")]
        result = self.e.explain(
            ranked_dishes=dishes, constraints=_constraints()
        )
        assert any("未发现" in c for c in result[0].health_considerations)

    def test_sodium_threshold_warning(self):
        nutrition = NutritionEstimate(
            calories_per_100g=100,
            sodium_mg_range=[500, 1200],
        )
        dishes = [_dish(name="高钠", nutrition=nutrition)]
        result = self.e.explain(
            ranked_dishes=dishes,
            constraints=_constraints(max_sodium_mg=800),
        )
        assert any("钠" in c for c in result[0].health_considerations)

    def test_sugar_threshold_warning(self):
        nutrition = NutritionEstimate(
            calories_per_100g=200,
            sugar_g_range=[10, 30],
        )
        dishes = [_dish(name="高糖菜", nutrition=nutrition)]
        result = self.e.explain(
            ranked_dishes=dishes,
            constraints=_constraints(max_sugar_g=15),
        )
        assert any("糖" in c for c in result[0].health_considerations)


# ═══════════════════════════════════════════════════════════════════════
# DiningService helper methods
# ═══════════════════════════════════════════════════════════════════════

class TestDiningServiceHelpers:
    """Test pure static/instance methods of DiningService without LLM calls."""

    def _make_service(self):
        from unittest.mock import MagicMock
        from app.services.dining.dining_service import DiningService

        svc = DiningService.__new__(DiningService)
        svc.qwen_client = MagicMock()
        svc.deepseek_client = MagicMock()
        svc.safety_filter = SafetyFilter()
        svc.health_profile_parser = HealthProfileParser()
        svc.ranker = MultiObjectiveRanker()
        svc.explanation_service = ExplanationService()
        return svc

    def test_estimate_calories_fried(self):
        svc = self._make_service()
        assert svc._estimate_calories_by_name("炸鸡排") == 550

    def test_estimate_calories_meat(self):
        svc = self._make_service()
        assert svc._estimate_calories_by_name("红烧排骨") == 420

    def test_estimate_calories_seafood(self):
        svc = self._make_service()
        assert svc._estimate_calories_by_name("清蒸鱼") == 250

    def test_estimate_calories_poultry(self):
        svc = self._make_service()
        assert svc._estimate_calories_by_name("白切鸡") == 350

    def test_estimate_calories_tofu(self):
        svc = self._make_service()
        assert svc._estimate_calories_by_name("豆腐煲") == 180

    def test_estimate_calories_vegetable(self):
        svc = self._make_service()
        assert svc._estimate_calories_by_name("炒菜") == 80

    def test_estimate_calories_staple(self):
        svc = self._make_service()
        assert svc._estimate_calories_by_name("蛋炒饭") == 200

    def test_estimate_calories_soup(self):
        svc = self._make_service()
        assert svc._estimate_calories_by_name("银耳莲子羹") == 120

    def test_estimate_calories_default(self):
        svc = self._make_service()
        assert svc._estimate_calories_by_name("未知食品") == 250

    def test_normalize_macros_valid(self):
        from app.services.dining.dining_service import DiningService
        result = DiningService._normalize_macros({"protein": 20, "carbs": 30, "fat": 10})
        assert result["protein"] == 20.0
        assert result["carbs"] == 30.0

    def test_normalize_macros_none(self):
        from app.services.dining.dining_service import DiningService
        assert DiningService._normalize_macros(None) == {}

    def test_normalize_macros_alternative_keys(self):
        from app.services.dining.dining_service import DiningService
        result = DiningService._normalize_macros({"protein_g": 15, "carbs_g": 20, "fat_g": 8})
        assert result["protein"] == 15.0

    def test_resolve_weather_context_dict(self):
        from app.services.dining.dining_service import DiningService
        ctx = DiningService._resolve_weather_context(
            weather_context={"condition": "雨", "temperature_c": 20, "is_rainy": True},
            user_context=None,
        )
        assert ctx is not None
        assert ctx.is_rainy is True

    def test_resolve_weather_context_obj(self):
        from app.services.dining.dining_service import DiningService
        wc = WeatherContext(condition="晴", temperature_c=25)
        ctx = DiningService._resolve_weather_context(weather_context=wc, user_context=None)
        assert ctx.condition == "晴"

    def test_resolve_weather_context_string(self):
        from app.services.dining.dining_service import DiningService
        ctx = DiningService._resolve_weather_context(
            weather_context="暴雨", user_context=None,
        )
        assert ctx is not None

    def test_resolve_weather_context_none(self):
        from app.services.dining.dining_service import DiningService
        ctx = DiningService._resolve_weather_context(weather_context=None, user_context=None)
        assert ctx is None

    def test_calculate_budget_summary(self):
        svc = self._make_service()
        dishes = [_dish(name="A", price="30元"), _dish(name="B", price="50元")]
        summary = svc._calculate_budget_summary(recommendations=dishes, budget=100)
        assert summary["budget"] == 100
        assert summary["estimated_cost"] == 80
        assert summary["within_budget"] is True
        assert summary["remaining"] == 20

    def test_calculate_budget_summary_over(self):
        svc = self._make_service()
        dishes = [_dish(name="A", price="80元"), _dish(name="B", price="90元")]
        summary = svc._calculate_budget_summary(recommendations=dishes, budget=100)
        assert summary["within_budget"] is False

    def test_calculate_calorie_summary(self):
        svc = self._make_service()
        dishes = [_dish(name="A", calories=200), _dish(name="B", calories=300)]
        summary = svc._calculate_calorie_summary(recommendations=dishes, target=600)
        assert summary["estimated_total"] == 500
        assert summary["within_target"] is True
        assert summary["percentage"] == 83

    def test_calculate_calorie_summary_over(self):
        svc = self._make_service()
        dishes = [_dish(name="A", calories=500), _dish(name="B", calories=300)]
        summary = svc._calculate_calorie_summary(recommendations=dishes, target=600)
        assert summary["within_target"] is False

    def test_generate_recommendation_reason_standard(self):
        svc = self._make_service()
        reason = svc._generate_recommendation_reason(
            mode="standard", daily_status=None, preferences=None,
            nutrition_constraints=_constraints(),
        )
        assert "标准模式" in reason

    def test_generate_recommendation_reason_exploratory(self):
        svc = self._make_service()
        reason = svc._generate_recommendation_reason(
            mode="exploratory", daily_status=None, preferences=None,
            nutrition_constraints=_constraints(),
        )
        assert "探索模式" in reason

    def test_generate_recommendation_reason_conservative(self):
        svc = self._make_service()
        reason = svc._generate_recommendation_reason(
            mode="conservative", daily_status=None, preferences=None,
            nutrition_constraints=_constraints(),
        )
        assert "保守模式" in reason

    def test_generate_recommendation_reason_sick(self):
        svc = self._make_service()
        reason = svc._generate_recommendation_reason(
            mode="standard",
            daily_status={"status_list": ["生病"]},
            preferences=None,
            nutrition_constraints=_constraints(),
        )
        assert "身体不适" in reason

    def test_generate_recommendation_reason_training(self):
        svc = self._make_service()
        reason = svc._generate_recommendation_reason(
            mode="standard",
            daily_status={"status_list": ["训练日"]},
            preferences=None,
            nutrition_constraints=_constraints(),
        )
        assert "训练" in reason

    def test_generate_recommendation_reason_with_preferences(self):
        svc = self._make_service()
        reason = svc._generate_recommendation_reason(
            mode="standard", daily_status=None, preferences=["辣", "川菜"],
            nutrition_constraints=_constraints(),
        )
        assert "辣" in reason

    def test_generate_recommendation_reason_with_health_goals(self):
        svc = self._make_service()
        reason = svc._generate_recommendation_reason(
            mode="standard", daily_status=None, preferences=None,
            nutrition_constraints=_constraints(health_goals=["blood_sugar_control"]),
        )
        assert "健康目标" in reason

    def test_generate_recommendation_reason_with_medical(self):
        svc = self._make_service()
        reason = svc._generate_recommendation_reason(
            mode="standard", daily_status=None, preferences=None,
            nutrition_constraints=_constraints(medical_restrictions=["diabetes"]),
        )
        assert "医学禁忌" in reason

    def test_mock_analysis(self):
        svc = self._make_service()
        result = svc._mock_analysis(["宫保鸡丁", "白米饭", "不存在的菜"], ["花生"])
        assert "宫保鸡丁" in result
        assert result["宫保鸡丁"]["calories"] == 380
        assert "不存在的菜" in result
        assert result["不存在的菜"]["calories"] > 0

    def test_generate_recommendations_standard(self):
        svc = self._make_service()
        dishes = [
            _dish(name="A", tags=["低脂", "高蛋白"]),
            _dish(name="B", tags=["特色"]),
        ]
        result = svc._generate_recommendations(
            dishes=dishes, mode="standard",
            user_tags=["低脂"], preferences=["高蛋白"],
            daily_status=None, target_calories=None, meal_budget=None,
        )
        assert len(result) == 2

    def test_generate_recommendations_exploratory(self):
        svc = self._make_service()
        dishes = [
            _dish(name="家常菜", tags=["家常"]),
            _dish(name="特色菜", tags=["特色", "创新"]),
        ]
        result = svc._generate_recommendations(
            dishes=dishes, mode="exploratory",
            user_tags=None, preferences=None,
            daily_status=None, target_calories=None, meal_budget=None,
        )
        assert result[0].name == "特色菜"

    def test_generate_recommendations_conservative(self):
        svc = self._make_service()
        dishes = [
            _dish(name="匹配菜", tags=["素食"]),
            _dish(name="创新菜", tags=["创新"]),
        ]
        result = svc._generate_recommendations(
            dishes=dishes, mode="conservative",
            user_tags=["素食"], preferences=None,
            daily_status=None, target_calories=None, meal_budget=None,
        )
        assert result[0].name == "匹配菜"
