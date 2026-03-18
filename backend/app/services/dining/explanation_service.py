"""
Generate explicit dish-level recommendation explanations.
"""
from __future__ import annotations

from typing import List

from app.schemas.dining import DishExplanation, DishInfo
from app.services.dining.health_profile_parser import NutritionConstraints


class ExplanationService:
    """Attach actionable why / risk / alternative explanations to ranked dishes."""

    def explain(
        self,
        *,
        ranked_dishes: List[DishInfo],
        constraints: NutritionConstraints,
    ) -> List[DishInfo]:
        for index, dish in enumerate(ranked_dishes):
            better_alternative = ranked_dishes[index - 1].name if index > 0 else None
            considerations = self._build_health_considerations(dish, constraints)
            why_recommended = self._build_why_recommended(dish, constraints)
            why_not_higher = None if index == 0 else "更高排名菜品在健康匹配或成本控制上更优"
            alternative_text = None
            if better_alternative:
                alternative_text = f"如果更看重整体健康匹配，可优先选择 {better_alternative}"

            dish.explanation = DishExplanation(
                why_recommended=why_recommended,
                health_considerations=considerations,
                why_not_higher_ranked=why_not_higher,
                better_alternative_if_any=alternative_text,
            )
            dish.why_recommended = why_recommended
            dish.health_considerations = considerations
            dish.why_not_higher_ranked = why_not_higher
            dish.better_alternative_if_any = alternative_text
            dish.recommendation_reason = why_recommended
        return ranked_dishes

    @staticmethod
    def _build_why_recommended(dish: DishInfo, constraints: NutritionConstraints) -> str:
        tags = dish.tags or []
        pieces = []
        if any(tag in tags for tag in constraints.soft_prefer_tags):
            pieces.append("命中当前健康目标")
        if dish.score_breakdown and dish.score_breakdown.budget_fit_score >= 80:
            pieces.append("预算适配较好")
        if dish.score_breakdown and dish.score_breakdown.calorie_fit_score >= 80:
            pieces.append("热量更接近本餐目标")
        if not pieces:
            pieces.append("综合口味、营养和安全性后得分较高")
        return "；".join(pieces)

    @staticmethod
    def _build_health_considerations(dish: DishInfo, constraints: NutritionConstraints) -> List[str]:
        considerations: List[str] = []
        tags = dish.tags or []
        nutrition = dish.nutrition
        if "高糖" in tags or "甜品" in tags:
            considerations.append("若正在控糖，请控制分量")
        if "高盐" in tags or "腌制" in tags:
            considerations.append("若需低盐饮食，建议减少频次")
        if "高脂" in tags or "油炸" in tags:
            considerations.append("脂肪含量可能偏高，建议搭配清淡菜品")
        if nutrition and nutrition.sodium_mg_range and constraints.max_sodium_mg:
            if max(nutrition.sodium_mg_range) > constraints.max_sodium_mg:
                considerations.append("钠含量可能高于当前目标")
        if nutrition and nutrition.sugar_g_range and constraints.max_sugar_g:
            if max(nutrition.sugar_g_range) > constraints.max_sugar_g:
                considerations.append("糖含量可能高于当前目标")
        if not considerations:
            considerations.append("未发现明显与当前档案冲突的风险点")
        return considerations
