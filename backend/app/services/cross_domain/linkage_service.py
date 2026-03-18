"""
Cross-domain travel and dining linkage planner.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from app.schemas.map_services import HotelRecommendationRequest
from app.schemas.travel import DayItinerary
from app.services.context.weather_context_service import WeatherContext
from app.services.map_services.hotel_service import HotelRecommendationService
from app.services.travel.amap_service import AMapService
from app.services.travel.constraints import ConstraintSet


class CrossDomainLinkageService:
    """Inject dining and health preferences into travel structure."""

    def __init__(
        self,
        *,
        amap_service: Optional[AMapService] = None,
        hotel_service: Optional[HotelRecommendationService] = None,
    ) -> None:
        self.amap_service = amap_service or AMapService()
        self.hotel_service = hotel_service or HotelRecommendationService()

    async def build(
        self,
        *,
        destination: str,
        itinerary: List[DayItinerary],
        constraint_set: ConstraintSet,
        user_context: Optional[Dict[str, Any]],
        weather_context: Optional[WeatherContext],
    ) -> Dict[str, Any]:
        recommended_area = await self._recommend_area_to_stay(
            destination=destination,
            itinerary=itinerary,
            constraint_set=constraint_set,
            user_context=user_context,
        )
        meal_insertions = await self._build_meal_spot_insertions(
            itinerary=itinerary,
            constraint_set=constraint_set,
            user_context=user_context,
            weather_context=weather_context,
        )
        self._apply_insertions_to_itinerary(itinerary, meal_insertions)
        balance_notes = self._build_balance_notes(
            constraint_set=constraint_set,
            user_context=user_context,
            weather_context=weather_context,
            recommended_area=recommended_area,
            meal_insertions=meal_insertions,
        )
        return {
            "recommended_area_to_stay": recommended_area,
            "meal_spot_insertions": meal_insertions,
            "travel_dining_balance_notes": balance_notes,
        }

    async def _recommend_area_to_stay(
        self,
        *,
        destination: str,
        itinerary: List[DayItinerary],
        constraint_set: ConstraintSet,
        user_context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        budget = constraint_set.hard.daily_budget_limit
        hotel_preferences = self._build_hotel_preferences(user_context, constraint_set)
        response = await self.hotel_service.recommend_hotels(
            HotelRecommendationRequest(
                destination=destination,
                itinerary=[day.model_dump(mode="json") for day in itinerary],
                user_preferences=hotel_preferences,
                max_price=int(budget * 0.45) if budget else None,
                limit=3,
            )
        )
        if not response.success or not response.hotels:
            return {
                "area": response.center_name,
                "reason": "根据行程中心和饮食偏好，建议优先住在核心活动区，便于就近用餐和减少折返。",
                "hotel_options": [],
            }

        top = response.hotels[0]
        area = top.business_area or response.center_name
        return {
            "area": area,
            "anchor_hotel": top.name,
            "reason": (
                f"优先选择 {area}，兼顾行程中心、预算和饮食偏好；"
                f"首选酒店 {top.name}。"
            ),
            "hotel_options": [
                {
                    "name": hotel.name,
                    "business_area": hotel.business_area,
                    "cost": hotel.cost,
                    "rating": hotel.rating,
                    "recommendation_reason": hotel.recommendation_reason,
                }
                for hotel in response.hotels[:3]
            ],
        }

    async def _build_meal_spot_insertions(
        self,
        *,
        itinerary: List[DayItinerary],
        constraint_set: ConstraintSet,
        user_context: Optional[Dict[str, Any]],
        weather_context: Optional[WeatherContext],
    ) -> List[Dict[str, Any]]:
        insertions: List[Dict[str, Any]] = []
        keywords = self._build_restaurant_keywords(user_context, constraint_set, weather_context)
        max_price = self._derive_meal_budget(constraint_set)
        radius = 1500 if weather_context and weather_context.is_rainy else 2800

        meal_slots = [
            ("breakfast", "08:00", "早餐", ["早餐", "早点", "粥", "豆浆"]),
            ("lunch", "12:30", "午餐", keywords[:4]),
            ("dinner", "18:30", "晚餐", keywords[:4]),
        ]

        for day in itinerary:
            anchor = self._find_day_anchor(day)
            if not anchor:
                continue

            for meal_type, meal_time, meal_label, meal_keywords in meal_slots:
                search_kw = " ".join(meal_keywords) if meal_keywords else None
                meal_radius = radius
                if meal_type == "breakfast":
                    meal_radius = min(radius, 1500)
                    meal_max_price = int(max_price * 0.5) if max_price else None
                elif meal_type == "dinner":
                    meal_max_price = int(max_price * 1.2) if max_price else None
                else:
                    meal_max_price = max_price

                restaurants = await self.amap_service.search_restaurants(
                    location=anchor,
                    radius=meal_radius,
                    keywords=search_kw,
                    max_price=meal_max_price,
                    sort_by="comprehensive",
                    limit=6,
                )
                if not restaurants:
                    continue
                selected = max(
                    restaurants,
                    key=lambda item: self._score_restaurant(
                        restaurant=item,
                        max_price=meal_max_price,
                        weather_context=weather_context,
                    ),
                )
                insertion = {
                    "date": day.date,
                    "meal_type": meal_type,
                    "meal_time": meal_time,
                    "restaurant_name": selected.get("name"),
                    "address": selected.get("address"),
                    "business_area": selected.get("business_area"),
                    "distance_m": selected.get("distance"),
                    "estimated_cost": selected.get("cost"),
                    "reason": self._build_insertion_reason(
                        restaurant=selected,
                        weather_context=weather_context,
                        keywords=meal_keywords,
                    ),
                }
                insertions.append(insertion)
        return insertions

    @staticmethod
    def _build_hotel_preferences(
        user_context: Optional[Dict[str, Any]],
        constraint_set: ConstraintSet,
    ) -> List[str]:
        profile = (user_context or {}).get("profile") or {}
        health = (user_context or {}).get("health") or {}
        prefs = list(profile.get("dietary_preferences") or [])
        if constraint_set.hard.daily_budget_limit:
            prefs.append("性价比")
        if "low" == constraint_set.soft.pace_preference:
            prefs.append("交通便利")
        if health.get("medical_restrictions") or profile.get("health_goals"):
            prefs.append("安静")
        return list(dict.fromkeys(prefs))

    @staticmethod
    def _build_restaurant_keywords(
        user_context: Optional[Dict[str, Any]],
        constraint_set: ConstraintSet,
        weather_context: Optional[WeatherContext],
    ) -> List[str]:
        profile = (user_context or {}).get("profile") or {}
        health = (user_context or {}).get("health") or {}
        keywords: List[str] = []
        keywords.extend(profile.get("dietary_preferences") or [])
        keywords.extend(constraint_set.soft.food_preferences or [])
        if "控糖" in (health.get("health_goals") or []):
            keywords.append("轻食")
        if "高蛋白" in (health.get("health_goals") or []) or "增肌" in (health.get("health_goals") or []):
            keywords.append("高蛋白")
        if "低盐" in (health.get("health_goals") or []):
            keywords.append("清淡")
        if weather_context and weather_context.is_hot:
            keywords.extend(["清淡", "补水"])
        if weather_context and weather_context.is_cold:
            keywords.extend(["汤", "热食"])
        return list(dict.fromkeys(keyword for keyword in keywords if keyword))

    @staticmethod
    def _derive_meal_budget(constraint_set: ConstraintSet) -> Optional[int]:
        if not constraint_set.hard.daily_budget_limit:
            return None
        return int(max(40, constraint_set.hard.daily_budget_limit * 0.3))

    @staticmethod
    def _find_day_anchor(day: DayItinerary) -> Optional[Tuple[float, float]]:
        for activity in day.activities:
            coords = activity.location_coords
            if coords and coords.longitude and coords.latitude:
                return (coords.longitude, coords.latitude)
        return None

    @staticmethod
    def _score_restaurant(
        *,
        restaurant: Dict[str, Any],
        max_price: Optional[int],
        weather_context: Optional[WeatherContext],
    ) -> float:
        score = float(restaurant.get("rating_float") or 0) * 12
        distance_m = int(restaurant.get("distance") or 9999)
        score += max(0.0, 35 - distance_m / 120)
        if restaurant.get("open_status", {}).get("is_open"):
            score += 12
        cost_int = int(restaurant.get("cost_int") or 0)
        if max_price and cost_int:
            score += 18 if cost_int <= max_price else max(-15.0, 10 - (cost_int - max_price) / 10)
        if weather_context and weather_context.is_rainy:
            score += 10 * weather_context.dining_weights.get("nearby_restaurant_boost", 1.0)
        return score

    @staticmethod
    def _build_insertion_reason(
        *,
        restaurant: Dict[str, Any],
        weather_context: Optional[WeatherContext],
        keywords: List[str],
    ) -> str:
        reasons = []
        if restaurant.get("distance"):
            reasons.append(f"距当日活动点约 {int(restaurant['distance'])} 米")
        if restaurant.get("business_area"):
            reasons.append(f"位于 {restaurant['business_area']}")
        if keywords:
            reasons.append(f"优先匹配 {'/'.join(keywords[:3])}")
        if weather_context and weather_context.is_rainy:
            reasons.append("雨天优先就近室内用餐")
        return "，".join(reasons) if reasons else "结合健康和行程约束自动插入"

    @staticmethod
    def _apply_insertions_to_itinerary(
        itinerary: List[DayItinerary],
        insertions: List[Dict[str, Any]],
    ) -> None:
        from collections import defaultdict
        by_date: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for item in insertions:
            by_date[item["date"]].append(item)

        meal_match = {
            "breakfast": ("08:00", "早餐"),
            "lunch": ("12:30", "午餐"),
            "dinner": ("18:30", "晚餐"),
        }

        for day in itinerary:
            day_insertions = by_date.get(day.date, [])
            for insertion in day_insertions:
                mt = insertion.get("meal_type", "lunch")
                slot_time, label = meal_match.get(mt, ("12:30", "午餐"))

                matched = False
                for activity in day.activities:
                    if activity.time == slot_time or label in activity.title:
                        activity.title = f"{label}：{insertion['restaurant_name']}"
                        activity.location = insertion.get("address")
                        activity.description = insertion.get("reason")
                        if insertion.get("estimated_cost"):
                            activity.reference_price = f"人均约 {insertion['estimated_cost']} 元"
                        matched = True
                        break

                if not matched and hasattr(day, "activities"):
                    from app.schemas.travel import ActivityItem
                    day.activities.append(ActivityItem(
                        time=slot_time,
                        title=f"{label}：{insertion['restaurant_name']}",
                        location=insertion.get("address", ""),
                        description=insertion.get("reason", ""),
                        duration="45-60分钟",
                        activity_type="meal",
                        reference_price=f"人均约 {insertion.get('estimated_cost', '?')} 元" if insertion.get("estimated_cost") else None,
                    ))
                    day.activities.sort(key=lambda a: a.time or "")

    @staticmethod
    def _build_balance_notes(
        *,
        constraint_set: ConstraintSet,
        user_context: Optional[Dict[str, Any]],
        weather_context: Optional[WeatherContext],
        recommended_area: Dict[str, Any],
        meal_insertions: List[Dict[str, Any]],
    ) -> List[str]:
        health = (user_context or {}).get("health") or {}
        notes = [
            f"住宿区优先落在 {recommended_area.get('area') or '核心活动区'}，减少景点与餐厅之间的折返。"
        ]
        if meal_insertions:
            meal_counts = {}
            for ins in meal_insertions:
                mt = ins.get("meal_type", "lunch")
                meal_counts[mt] = meal_counts.get(mt, 0) + 1
            parts = [f"{v}顿{k}" for k, v in meal_counts.items()]
            notes.append(f"已为行程插入{'、'.join(parts)}，避免到点后再临时搜索。")
        if "控糖" in (health.get("health_goals") or []):
            notes.append("用餐插点优先轻食/清淡选项，减少高糖高油密集安排。")
        if "高蛋白" in (health.get("health_goals") or []):
            notes.append("已优先纳入更容易补充蛋白质的餐饮关键词。")
        if weather_context and weather_context.is_rainy:
            notes.append("雨天压缩跨区移动，午餐优先安排在景点附近室内商圈。")
        if constraint_set.hard.daily_budget_limit:
            notes.append("住宿和餐饮预算按同一日预算上限联动，避免单点超支。")
        return notes
