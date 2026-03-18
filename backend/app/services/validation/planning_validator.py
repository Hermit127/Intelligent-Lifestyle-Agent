"""Validation helpers for planning and recommendation outputs."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.schemas.common.planning import ValidationCheck
from app.schemas.dining import AllergyWarning, DishInfo
from app.schemas.travel import DayItinerary, RouteInfo


class PlanningValidator:
    """Build explicit validation results for learning-mode outputs."""

    @staticmethod
    def validate_dining_plan(
        *,
        recommendations: List[DishInfo],
        warnings: List[AllergyWarning],
        budget_summary: Optional[Dict[str, Any]],
        calorie_summary: Optional[Dict[str, Any]],
        blocked_dishes: Optional[List[DishInfo]] = None,
    ) -> Dict[str, Any]:
        checks: List[ValidationCheck] = []

        checks.append(
            ValidationCheck(
                key="weather_conflict",
                label="天气校验",
                status="skipped",
                source="weather_forecast",
                detail="餐饮推荐场景不涉及天气冲突",
            )
        )
        checks.append(
            ValidationCheck(
                key="route_timeout",
                label="路线时长校验",
                status="skipped",
                source="route_planning",
                detail="餐饮推荐场景不涉及路线时长",
            )
        )

        allergy_failed = any(not warning.blocked for warning in warnings)
        checks.append(
            ValidationCheck(
                key="allergy_safety",
                label="过敏原校验",
                status="failed" if allergy_failed else ("passed" if warnings or blocked_dishes else "passed"),
                source="dish_analysis",
                detail=(
                    "推荐集中仍有潜在过敏/禁忌风险"
                    if allergy_failed
                    else (
                        f"已前置剔除 {len(blocked_dishes or [])} 道命中过敏/禁忌的菜品"
                        if warnings or blocked_dishes
                        else "未发现命中过敏原"
                    )
                ),
                related_items=[warning.dish_name for warning in warnings] or [dish.name for dish in (blocked_dishes or [])],
            )
        )

        calorie_status = "skipped"
        calorie_detail = "未提供热量目标"
        if calorie_summary:
            calorie_status = "passed" if calorie_summary.get("within_target") else "failed"
            calorie_detail = calorie_summary.get("message") or "已检查热量目标"
        checks.append(
            ValidationCheck(
                key="nutrition_limit",
                label="营养约束校验",
                status=calorie_status,
                source="calorie_summary",
                detail=calorie_detail,
                related_items=[dish.name for dish in recommendations[:5]],
            )
        )

        budget_status = "skipped"
        budget_detail = "未提供预算"
        if budget_summary:
            budget_status = "passed" if budget_summary.get("within_budget") else "failed"
            budget_detail = budget_summary.get("message") or "已检查预算"
        checks.append(
            ValidationCheck(
                key="budget_limit",
                label="预算校验",
                status=budget_status,
                source="budget_summary",
                detail=budget_detail,
                related_items=[dish.name for dish in recommendations[:5]],
            )
        )

        failed_checks = [check.key for check in checks if check.status == "failed"]
        adjustment_actions: List[str] = []
        if "allergy_safety" in failed_checks:
            adjustment_actions.append("移除命中过敏原的菜品并补充安全替代项")
        if "nutrition_limit" in failed_checks:
            adjustment_actions.append("降低高热量菜品占比，优先保留低脂高蛋白选项")
        if "budget_limit" in failed_checks:
            adjustment_actions.append("替换高价菜品，压缩推荐组合总价")

        return {
            "validation_checks": [check.model_dump() for check in checks],
            "failed_checks": failed_checks,
            "adjustment_actions": adjustment_actions,
            "needs_replan": any(key in {"allergy_safety", "nutrition_limit", "budget_limit"} for key in failed_checks),
        }

    @staticmethod
    def validate_travel_plan(
        *,
        itinerary: List[DayItinerary],
        weather_forecast: Optional[Dict[str, Any]],
        route: Optional[RouteInfo],
        current_plan_type: str,
        constraint_set: Optional[Dict[str, Any]] = None,
        daily_estimated_costs: Optional[List[float]] = None,
        route_distance_hint_km: float = 0.0,
    ) -> Dict[str, Any]:
        checks: List[ValidationCheck] = []
        hard_constraints = (constraint_set or {}).get("hard") or {}

        avg_rain = (weather_forecast or {}).get("overall_rain_probability")
        weather_failed = bool(avg_rain and avg_rain > 60 and current_plan_type != "rainy")
        checks.append(
            ValidationCheck(
                key="weather_conflict",
                label="天气校验",
                status="failed" if weather_failed else ("passed" if avg_rain is not None else "skipped"),
                source="weather_forecast",
                detail=(
                    f"当前降雨概率约 {avg_rain}%，建议切换到雨天方案"
                    if weather_failed
                    else ("天气与当前方案基本兼容" if avg_rain is not None else "缺少天气数据")
                ),
            )
        )

        route_failed = False
        route_detail = "缺少路线数据"
        if route and itinerary:
            max_duration = len(itinerary) * 4 * 3600
            route_failed = route.total_duration > max_duration
            route_detail = (
                f"总路线时长约 {route.total_duration / 3600:.1f} 小时"
                + ("，可能导致行程过紧" if route_failed else "，在可接受范围内")
            )
        elif route_distance_hint_km:
            route_failed = route_distance_hint_km > len(itinerary) * 10
            route_detail = (
                f"候选路线估算约 {route_distance_hint_km:.1f} 公里"
                + ("，可能存在绕路" if route_failed else "，顺路性可接受")
            )
        checks.append(
            ValidationCheck(
                key="route_timeout",
                label="路线时长校验",
                status="failed" if route_failed else ("passed" if route or route_distance_hint_km else "skipped"),
                source="route_planning",
                detail=route_detail,
            )
        )

        checks.append(
            ValidationCheck(
                key="nutrition_limit",
                label="营养约束校验",
                status="skipped",
                source="nutrition_policy",
                detail="旅行规划场景未提供营养约束",
            )
        )

        checks.append(
            ValidationCheck(
                key="budget_limit",
                label="预算校验",
                status="skipped",
                source="travel_estimate",
                detail="当前任务未提供明确预算约束",
            )
        )

        must_visit = list(hard_constraints.get("must_visit_pois") or [])
        missing_must_visit = []
        if must_visit:
            titles = [activity.title for day in itinerary for activity in day.activities]
            for required in must_visit:
                if not any(required in title or title in required for title in titles):
                    missing_must_visit.append(required)
        checks.append(
            ValidationCheck(
                key="must_visit_coverage",
                label="必去点覆盖",
                status="failed" if missing_must_visit else ("passed" if must_visit else "skipped"),
                source="constraint_set",
                detail=(
                    f"未覆盖必去点：{'、'.join(missing_must_visit)}"
                    if missing_must_visit
                    else ("必去点均已覆盖" if must_visit else "未配置必去点")
                ),
                related_items=missing_must_visit,
            )
        )

        budget_limit = hard_constraints.get("daily_budget_limit")
        budget_failed = False
        budget_detail = "当前任务未提供明确预算约束"
        if budget_limit is not None:
            daily_costs = daily_estimated_costs or []
            highest_cost = max(daily_costs) if daily_costs else 0
            budget_failed = highest_cost > float(budget_limit)
            budget_detail = (
                f"最高单日预估 {highest_cost:.0f} 元，超出预算上限 {float(budget_limit):.0f} 元"
                if budget_failed
                else f"单日预估 {highest_cost:.0f} 元，满足预算上限 {float(budget_limit):.0f} 元"
            )
            checks[-2] = ValidationCheck(
                key="budget_limit",
                label="预算校验",
                status="failed" if budget_failed else "passed",
                source="candidate_costing",
                detail=budget_detail,
            )

        meal_ok = all(any("餐" in activity.title or "用餐" in activity.title for activity in day.activities) for day in itinerary) if itinerary else False
        rest_ok = all(any("休息" in activity.title or "自由活动" in activity.title for activity in day.activities) for day in itinerary) if itinerary else False
        checks.append(
            ValidationCheck(
                key="rest_balance",
                label="休息平衡校验",
                status="passed" if meal_ok and rest_ok else "failed",
                source="common_sense_constraints",
                detail="每日均包含合理用餐与休息缓冲" if meal_ok and rest_ok else "存在用餐或休息安排不足",
            )
        )

        failed_checks = [check.key for check in checks if check.status == "failed"]
        adjustment_actions: List[str] = []
        if "weather_conflict" in failed_checks:
            adjustment_actions.append("切换到雨天方案或增加室内景点占比")
        if "route_timeout" in failed_checks:
            adjustment_actions.append("压缩跨城/跨区移动，减少单日景点数量")
        if "budget_limit" in failed_checks:
            adjustment_actions.append("替换高价景点或降低单日景点密度")
        if "must_visit_coverage" in failed_checks:
            adjustment_actions.append("优先锁定必去点后再补充次级景点")
        if "rest_balance" in failed_checks:
            adjustment_actions.append("补充午餐与休息时间，避免连续高强度移动")

        return {
            "validation_checks": [check.model_dump() for check in checks],
            "failed_checks": failed_checks,
            "adjustment_actions": adjustment_actions,
            "needs_replan": any(key in {"weather_conflict", "route_timeout"} for key in failed_checks),
        }
