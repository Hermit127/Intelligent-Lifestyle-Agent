"""
Explicit multi-objective scorer for dining recommendations.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from app.constants.modes import UnifiedMode
from app.schemas.dining import DishInfo, RecommendationScoreBreakdown
from app.services.context.weather_context_service import WeatherContext
from app.services.dining.health_profile_parser import NutritionConstraints
from app.services.policy.mode_policy_service import ModePolicyService


class MultiObjectiveRanker:
    """Rank safe dishes with structured score breakdowns."""

    def rank(
        self,
        *,
        dishes: List[DishInfo],
        constraints: NutritionConstraints,
        mode: str,
        user_tags: Optional[List[str]],
        preferences: Optional[List[str]],
        daily_status: Optional[Dict],
        history: Optional[List[Dict]] = None,
        weather_context: Optional[WeatherContext] = None,
    ) -> List[DishInfo]:
        history_names = {dish for record in (history or []) for dish in (record.get("dishes") or [])}
        ranked: List[DishInfo] = []
        novelty_seen = set()
        policy = ModePolicyService.get_policy(mode=mode, domain="dining")
        score_weights = policy["dining_score_weights"]

        for dish in dishes:
            breakdown = RecommendationScoreBreakdown(
                taste_score=self._score_taste(dish, preferences, mode, weather_context),
                health_score=self._score_health(dish, constraints, user_tags, daily_status, weather_context),
                calorie_fit_score=self._score_calorie_fit(dish, constraints),
                budget_fit_score=self._score_budget_fit(dish, constraints),
                diversity_score=self._score_diversity(dish, novelty_seen, policy),
                novelty_score=self._score_novelty(dish, history_names, mode, policy),
                safety_score=min(100.0, 100.0 * policy["safety_multiplier"]),
            )
            breakdown.total_score = round(
                breakdown.taste_score * score_weights["taste_score"]
                + breakdown.health_score * score_weights["health_score"]
                + breakdown.calorie_fit_score * score_weights["calorie_fit_score"]
                + breakdown.budget_fit_score * score_weights["budget_fit_score"]
                + breakdown.diversity_score * score_weights["diversity_score"]
                + breakdown.novelty_score * score_weights["novelty_score"]
                + breakdown.safety_score * score_weights["safety_score"],
                2,
            )
            dish.score_breakdown = breakdown
            dish.recommendation_score = round(breakdown.total_score / 100, 4)
            ranked.append(dish)
            if dish.category:
                novelty_seen.add(dish.category)
            elif dish.tags:
                novelty_seen.add(dish.tags[0])

        ranked.sort(key=lambda item: item.score_breakdown.total_score if item.score_breakdown else 0, reverse=True)
        for index, dish in enumerate(ranked):
            if dish.score_breakdown:
                dish.why_not_higher_ranked = None if index == 0 else "在部分目标上落后于更高分候选"
        return ranked

    @staticmethod
    def _score_taste(
        dish: DishInfo,
        preferences: Optional[List[str]],
        mode: str,
        weather_context: Optional[WeatherContext],
    ) -> float:
        score = 60.0
        tags = dish.tags or []
        text = f"{dish.name} {' '.join(tags)}"
        if preferences:
            for pref in preferences:
                if pref in tags:
                    score += 10
        if mode == UnifiedMode.EXPLORATORY.value and any(tag in tags for tag in ["特色", "创新", "招牌"]):
            score += 15
        if mode == UnifiedMode.CONSERVATIVE.value and "家常" in tags:
            score += 10
        if weather_context:
            weights = weather_context.dining_weights
            if weather_context.is_hot and any(token in text for token in ["清淡", "沙拉", "凉", "冷", "水果", "补水"]):
                score += 8 * weights.get("light_food_boost", 1.0)
            if weather_context.is_cold and any(token in text for token in ["热", "汤", "锅", "炖"]):
                score += 8 * max(
                    weights.get("hot_food_boost", 1.0),
                    weights.get("soup_boost", 1.0),
                )
        return min(score, 100.0)

    @staticmethod
    def _score_health(
        dish: DishInfo,
        constraints: NutritionConstraints,
        user_tags: Optional[List[str]],
        daily_status: Optional[Dict],
        weather_context: Optional[WeatherContext],
    ) -> float:
        score = 60.0
        tags = dish.tags or []
        text = f"{dish.name} {' '.join(tags)}"
        macros = (dish.nutrition.macros_g or {}) if dish.nutrition else {}
        protein = float(macros.get("protein", 0) or macros.get("protein_g", 0) or 0)
        fat = float(macros.get("fat", 0) or macros.get("fat_g", 0) or 0)

        for prefer_tag in constraints.soft_prefer_tags:
            if prefer_tag in tags:
                score += 8
        if constraints.min_protein_g and protein >= constraints.min_protein_g:
            score += 12
        if constraints.max_fat_g and fat > constraints.max_fat_g:
            score -= 15
        if user_tags:
            for tag in user_tags:
                if tag in tags:
                    score += 6
        if daily_status and "生病" in (daily_status.get("status_list") or []) and "清淡" in tags:
            score += 10
        if weather_context:
            weights = weather_context.dining_weights
            if weather_context.is_hot and any(token in text for token in ["清淡", "凉", "水果", "补水"]):
                score += 6 * weights.get("hydration_boost", 1.0)
            if weather_context.is_cold and any(token in text for token in ["汤", "炖", "粥", "热"]):
                score += 6 * weights.get("soup_boost", 1.0)
        return max(min(score, 100.0), 0.0)

    @staticmethod
    def _score_calorie_fit(dish: DishInfo, constraints: NutritionConstraints) -> float:
        if not constraints.target_calories and not constraints.remaining_daily_calories:
            return 70.0
        calories = dish.estimated_calories or 0
        target = constraints.remaining_daily_calories or constraints.target_calories or 0
        if not target or not calories:
            return 60.0
        ideal = target * 0.35
        deviation = abs(calories - ideal)
        return max(0.0, 100 - deviation / max(ideal, 1) * 100)

    @staticmethod
    def _score_budget_fit(dish: DishInfo, constraints: NutritionConstraints) -> float:
        if not constraints.meal_budget or not dish.price:
            return 70.0
        try:
            price_value = int("".join(filter(str.isdigit, dish.price)))
        except (ValueError, TypeError):
            return 60.0
        if price_value <= constraints.meal_budget * 0.4:
            return 100.0
        if price_value <= constraints.meal_budget * 0.6:
            return 80.0
        if price_value <= constraints.meal_budget:
            return 65.0
        return max(0.0, 50 - (price_value - constraints.meal_budget))

    @staticmethod
    def _score_diversity(dish: DishInfo, novelty_seen: set, policy: Dict[str, float]) -> float:
        marker = dish.category or (dish.tags or ["unknown"])[0]
        base = 85.0 if marker not in novelty_seen else 60.0
        return min(100.0, base * policy["diversity_multiplier"])

    @staticmethod
    def _score_novelty(dish: DishInfo, history_names: set, mode: str, policy: Dict[str, float]) -> float:
        if dish.name not in history_names:
            base = 90.0 if mode == UnifiedMode.EXPLORATORY.value else 70.0
        else:
            base = 45.0 if mode == UnifiedMode.EXPLORATORY.value else 65.0
        return max(0.0, min(100.0, base * policy["novelty_multiplier"]))
