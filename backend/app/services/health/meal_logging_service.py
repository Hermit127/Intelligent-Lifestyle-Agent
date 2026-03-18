"""
Meal logging orchestration service.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.dining import DishInfo
from app.services.health.calories import record_meal_for_user


class MealLoggingService:
    """Connect menu recognition previews with confirmed meal logging."""

    async def confirm_meal(
        self,
        *,
        user_id: int,
        db: AsyncSession,
        meal_payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        result = await record_meal_for_user(
            user_id=user_id,
            db=db,
            meal_payload=meal_payload,
        )
        result["risk_tips"] = self._build_risk_tips(
            dishes=meal_payload.get("dishes") or [],
            notes=meal_payload.get("notes"),
        )
        return result

    @staticmethod
    def build_preview(
        *,
        recommendations: List[DishInfo],
        meal_type: str = "lunch",
        nutrition_precision: str = "estimated",
        source_analysis_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        selected = recommendations[:3]
        dishes: List[Dict[str, Any]] = []
        for dish in selected:
            macros = (dish.nutrition.macros_g or {}) if dish.nutrition else {}
            dishes.append(
                {
                    "name": dish.name,
                    "quantity": 1,
                    "calories_kcal": dish.estimated_calories or 0,
                    "protein_g": MealLoggingService._macro_value(macros, "protein"),
                    "carbs_g": MealLoggingService._macro_value(macros, "carbs"),
                    "fat_g": MealLoggingService._macro_value(macros, "fat"),
                    "fiber_g": MealLoggingService._macro_value(macros, "fiber"),
                    "sodium_mg": MealLoggingService._macro_value(macros, "sodium"),
                    "sugar_g": MealLoggingService._macro_value(macros, "sugar"),
                }
            )

        total_calories = int(round(sum(item["calories_kcal"] for item in dishes)))
        return {
            "meal_type": meal_type,
            "nutrition_precision": nutrition_precision,
            "nutrition_source": "menu_recommendation",
            "source_analysis_id": source_analysis_id,
            "dishes": dishes,
            "total_calories": total_calories,
            "risk_tips": MealLoggingService._build_risk_tips(dishes=dishes, notes=None),
        }

    @staticmethod
    def bind_analysis_id(preview: Optional[Dict[str, Any]], analysis_id: Optional[int]) -> Optional[Dict[str, Any]]:
        if not preview:
            return preview
        payload = dict(preview)
        payload["source_analysis_id"] = analysis_id
        return payload

    @staticmethod
    def _macro_value(macros: Dict[str, Any], name: str) -> float:
        return float(macros.get(name) or macros.get(f"{name}_g") or macros.get(f"{name}_mg") or 0)

    @staticmethod
    def _build_risk_tips(*, dishes: List[Dict[str, Any]], notes: Optional[str]) -> List[str]:
        tips: List[str] = []
        sodium_total = sum(float(dish.get("sodium_mg") or 0) for dish in dishes)
        sugar_total = sum(float(dish.get("sugar_g") or 0) for dish in dishes)
        calories_total = sum(float(dish.get("calories_kcal") or 0) for dish in dishes)
        if sodium_total >= 1800:
            tips.append("本餐钠含量偏高，后续建议减少重口味或加工食品。")
        if sugar_total >= 35:
            tips.append("本餐糖摄入偏高，后续加餐建议控制含糖饮品。")
        if calories_total >= 900:
            tips.append("本餐热量较高，建议晚些时候控制加餐或增加轻度活动。")
        if notes:
            tips.append(notes)
        if not tips:
            tips.append("已同步更新餐食记录和当日营养汇总。")
        return tips
