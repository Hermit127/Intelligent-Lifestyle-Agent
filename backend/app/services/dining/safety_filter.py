"""
Hard safety filtering before dining ranking.
"""
from __future__ import annotations

from typing import List, Tuple

from app.schemas.dining import AllergyWarning, DishInfo
from app.services.dining.health_profile_parser import NutritionConstraints


class SafetyFilter:
    """Apply strict pre-ranking safety filters."""

    def filter_candidates(
        self,
        *,
        dishes: List[DishInfo],
        constraints: NutritionConstraints,
    ) -> Tuple[List[DishInfo], List[DishInfo], List[AllergyWarning]]:
        safe_dishes: List[DishInfo] = []
        blocked_dishes: List[DishInfo] = []
        warnings: List[AllergyWarning] = []

        for dish in dishes:
            reason = self._match_allergy(dish, constraints)
            rule_type = "allergy"
            if not reason:
                reason = self._match_medical_restriction(dish, constraints)
                rule_type = "medical_restriction"
            if not reason:
                reason = self._match_forbidden_item(dish, constraints)
                rule_type = "forbidden_item"

            if reason:
                dish.filtered_out = True
                dish.filter_reasons.append(reason)
                blocked_dishes.append(dish)
                warnings.append(
                    AllergyWarning(
                        dish_name=dish.name,
                        allergens=dish.allergens or [],
                        severity="high",
                        highlight="red",
                        message=reason,
                        blocked=True,
                        rule_type=rule_type,
                    )
                )
                continue

            safe_dishes.append(dish)
        return safe_dishes, blocked_dishes, warnings

    @staticmethod
    def _match_allergy(dish: DishInfo, constraints: NutritionConstraints) -> str | None:
        dish_allergens = dish.allergens or []
        for allergy in constraints.allergies:
            if allergy in dish_allergens or any(allergy in ingredient for ingredient in (dish.ingredients or [])):
                return f"命中过敏原硬过滤：{allergy}"
        return None

    @staticmethod
    def _match_medical_restriction(dish: DishInfo, constraints: NutritionConstraints) -> str | None:
        tags = dish.tags or []
        ingredients = dish.ingredients or []
        for blocked_tag in constraints.hard_avoid_tags:
            if blocked_tag in tags or any(blocked_tag in ingredient for ingredient in ingredients):
                return f"命中医疗/健康禁忌硬过滤：{blocked_tag}"
        return None

    @staticmethod
    def _match_forbidden_item(dish: DishInfo, constraints: NutritionConstraints) -> str | None:
        searchable = [dish.name, *(dish.ingredients or []), *(dish.tags or [])]
        for forbidden in constraints.forbidden_items:
            normalized = forbidden.replace("不吃", "").replace("禁", "").replace("忌口", "").strip()
            if normalized and any(normalized in item for item in searchable if item):
                return f"命中明确禁食项过滤：{normalized}"
        return None
