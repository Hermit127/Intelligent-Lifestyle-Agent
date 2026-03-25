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
            destination=destination,
            itinerary=itinerary,
            constraint_set=constraint_set,
            user_context=user_context,
            weather_context=weather_context,
        )
        self._apply_insertions_to_itinerary(itinerary, meal_insertions)
        hotel_insertions = self._build_hotel_day_insertions(
            itinerary=itinerary,
            recommended_area=recommended_area,
        )
        self._apply_hotel_insertions_to_itinerary(itinerary, hotel_insertions)
        balance_notes = self._build_balance_notes(
            constraint_set=constraint_set,
            user_context=user_context,
            weather_context=weather_context,
            recommended_area=recommended_area,
            meal_insertions=meal_insertions,
            hotel_insertions=hotel_insertions,
        )
        return {
            "recommended_area_to_stay": recommended_area,
            "meal_spot_insertions": meal_insertions,
            "hotel_day_insertions": hotel_insertions,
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
                    "hotel_type": hotel.hotel_type,
                    "star_level": hotel.star_level,
                    "star_label": hotel.star_label,
                    "recommendation_reason": hotel.recommendation_reason,
                }
                for hotel in response.hotels[:3]
            ],
        }

    @staticmethod
    def _build_hotel_day_insertions(
        *,
        itinerary: List[DayItinerary],
        recommended_area: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        if not itinerary:
            return []

        anchor_hotel = str(recommended_area.get("anchor_hotel") or "优选酒店").strip()
        area = str(recommended_area.get("area") or "核心活动区").strip()

        result: List[Dict[str, Any]] = []
        for idx, day in enumerate(itinerary):
            day_start, day_end = CrossDomainLinkageService._extract_day_time_bounds(day)
            start_minutes = max(7 * 60 + 30, day_start - 30)
            end_minutes = min(22 * 60 + 30, max(day_end + 20, 19 * 60))
            result.append(
                {
                    "date": day.date,
                    "time": CrossDomainLinkageService._format_minutes_to_clock(start_minutes),
                    "title": f"入住：{anchor_hotel}" if idx == 0 else f"从{anchor_hotel}出发",
                    "location": f"{anchor_hotel}（{area}）",
                    "description": "根据当天行程自动衔接酒店-景点-餐饮动线，减少折返。",
                }
            )
            result.append(
                {
                    "date": day.date,
                    "time": CrossDomainLinkageService._format_minutes_to_clock(end_minutes),
                    "title": f"返回：{anchor_hotel}",
                    "location": f"{anchor_hotel}（{area}）",
                    "description": "晚间回到住宿点休整，为次日行程留出恢复时间。",
                }
            )
        return result

    @staticmethod
    def _extract_day_time_bounds(day: DayItinerary) -> Tuple[int, int]:
        parsed: List[int] = []
        for activity in day.activities:
            t = CrossDomainLinkageService._parse_clock(activity.time)
            if t is not None:
                parsed.append(t)
        if not parsed:
            return 9 * 60 + 30, 20 * 60
        return min(parsed), max(parsed)

    @staticmethod
    def _parse_clock(value: Any) -> Optional[int]:
        text = str(value or "").strip()
        if not text or ":" not in text:
            return None
        try:
            h, m = text.split(":", 1)
            hh = int(h)
            mm = int(m)
            if 0 <= hh <= 23 and 0 <= mm <= 59:
                return hh * 60 + mm
        except Exception:
            return None
        return None

    @staticmethod
    def _format_minutes_to_clock(total_minutes: int) -> str:
        safe = max(0, min(total_minutes, 23 * 60 + 59))
        hour = safe // 60
        minute = safe % 60
        return f"{hour:02d}:{minute:02d}"

    @staticmethod
    def _apply_hotel_insertions_to_itinerary(
        itinerary: List[DayItinerary],
        hotel_insertions: List[Dict[str, Any]],
    ) -> None:
        if not itinerary or not hotel_insertions:
            return

        from collections import defaultdict
        from app.schemas.travel import ActivityItem

        by_date: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for item in hotel_insertions:
            by_date[str(item.get("date") or "")].append(item)

        for day in itinerary:
            day_items = by_date.get(day.date, [])
            if not day_items:
                continue

            existing_titles = {str(a.title or "") for a in day.activities}
            for item in day_items:
                title = str(item.get("title") or "酒店节点")
                if title in existing_titles:
                    continue
                day.activities.append(
                    ActivityItem(
                        time=str(item.get("time") or "21:00"),
                        title=title,
                        location=str(item.get("location") or "住宿区"),
                        description=str(item.get("description") or ""),
                        duration="20-30分钟" if "入住" in title else "8小时",
                    )
                )
            day.activities.sort(key=lambda a: a.time or "")

    async def _build_meal_spot_insertions(
        self,
        *,
        destination: str,
        itinerary: List[DayItinerary],
        constraint_set: ConstraintSet,
        user_context: Optional[Dict[str, Any]],
        weather_context: Optional[WeatherContext],
    ) -> List[Dict[str, Any]]:
        insertions: List[Dict[str, Any]] = []
        used_restaurant_names: set[str] = set()
        keywords = self._build_restaurant_keywords(user_context, constraint_set, weather_context)
        if not keywords:
            keywords = ["本地特色", "餐厅"]
        max_price = self._derive_meal_budget(constraint_set)
        radius = 1500 if weather_context and weather_context.is_rainy else 2800
        fallback_anchor = await self._resolve_destination_anchor(destination)

        meal_slots = [
            ("breakfast", "早餐", ["早餐", "早点", "粥", "豆浆"]),
            ("lunch", "午餐", keywords[:4]),
            ("dinner", "晚餐", keywords[:4]),
        ]

        for day in itinerary:
            anchor = self._find_day_anchor(day) or fallback_anchor
            if not anchor:
                continue
            day_used_names: set[str] = set()
            day_meal_times = self._infer_day_meal_times(day)

            for meal_type, meal_label, meal_keywords in meal_slots:
                meal_time = day_meal_times.get(meal_type, "12:30")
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
                if not restaurants and search_kw:
                    restaurants = await self.amap_service.search_restaurants(
                        location=anchor,
                        radius=meal_radius,
                        keywords=None,
                        max_price=meal_max_price,
                        sort_by="comprehensive",
                        limit=6,
                    )
                if not restaurants:
                    continue
                ranked = sorted(
                    restaurants,
                    key=lambda item: self._score_restaurant(
                        restaurant=item,
                        max_price=meal_max_price,
                        weather_context=weather_context,
                    ),
                    reverse=True,
                )
                filtered_ranked = [
                    item for item in ranked
                    if not self._is_beverage_only_restaurant(item)
                ]
                if not filtered_ranked:
                    filtered_ranked = ranked

                not_used_ranked = [
                    item for item in filtered_ranked
                    if self._normalize_restaurant_name(item.get("name"))
                    not in used_restaurant_names
                    and self._normalize_restaurant_name(item.get("name"))
                    not in day_used_names
                ]
                selected_pool = not_used_ranked or filtered_ranked
                selected = selected_pool[0]
                selected_name_norm = self._normalize_restaurant_name(selected.get("name"))

                alternatives = [
                    {
                        "name": item.get("name"),
                        "address": item.get("address"),
                        "rating": item.get("rating"),
                        "distance_m": item.get("distance"),
                        "amap_link": item.get("amap_link"),
                    }
                    for item in selected_pool[1:]
                    if self._normalize_restaurant_name(item.get("name")) != selected_name_norm
                ]
                alternatives = alternatives[:2]
                insertion = {
                    "date": day.date,
                    "meal_type": meal_type,
                    "meal_time": meal_time,
                    "restaurant_name": selected.get("name"),
                    "address": selected.get("address"),
                    "location": selected.get("location"),
                    "business_area": selected.get("business_area"),
                    "distance_m": selected.get("distance"),
                    "estimated_cost": selected.get("cost"),
                    "rating": selected.get("rating"),
                    "amap_link": selected.get("amap_link"),
                    "alternatives": alternatives,
                    "reason": self._build_insertion_reason(
                        restaurant=selected,
                        weather_context=weather_context,
                        keywords=meal_keywords,
                        alternatives=alternatives,
                    ),
                }
                insertions.append(insertion)
                if selected_name_norm:
                    day_used_names.add(selected_name_norm)
                    used_restaurant_names.add(selected_name_norm)
        return insertions

    @staticmethod
    def _infer_day_meal_times(day: DayItinerary) -> Dict[str, str]:
        start, end = CrossDomainLinkageService._extract_day_time_bounds(day)

        breakfast = max(7 * 60 + 30, start - 60)
        breakfast = min(breakfast, 10 * 60)

        lunch = max(11 * 60 + 30, start + 180)
        lunch = min(lunch, 14 * 60)

        dinner = max(17 * 60 + 30, end + 40)
        dinner = min(dinner, 20 * 60 + 30)

        return {
            "breakfast": CrossDomainLinkageService._format_minutes_to_clock(breakfast),
            "lunch": CrossDomainLinkageService._format_minutes_to_clock(lunch),
            "dinner": CrossDomainLinkageService._format_minutes_to_clock(dinner),
        }

    @staticmethod
    def _normalize_restaurant_name(name: Any) -> str:
        return str(name or "").strip().lower()

    @staticmethod
    def _is_beverage_only_restaurant(restaurant: Dict[str, Any]) -> bool:
        name = str(restaurant.get("name") or "")
        poi_type = str(restaurant.get("type") or "")
        text = f"{name} {poi_type}".lower()

        beverage_tokens = [
            "奶茶", "茶饮", "饮品", "果茶", "果汁", "咖啡", "coffee", "cafe", "冷饮", "甜品",
            "星巴克", "喜茶", "奈雪", "茶百道", "沪上阿姨", "书亦", "甜啦啦", "蜜雪", "益禾堂", "霸王茶姬", "瑞幸", "manner", "幸运咖",
        ]
        meal_tokens = [
            "餐厅", "饭店", "小吃", "火锅", "面", "粉", "粥", "包子", "饺", "烤", "炒", "菜", "米线", "麻辣烫", "烧烤",
            "早餐", "早茶", "茶餐厅", "酒楼", "食府", "便当", "快餐", "汉堡", "披萨",
        ]

        has_beverage_hint = any(token in text for token in beverage_tokens)
        has_meal_hint = any(token in text for token in meal_tokens)
        if not has_beverage_hint:
            return False
        return not has_meal_hint

    async def _resolve_destination_anchor(self, destination: str) -> Optional[Tuple[float, float]]:
        if not hasattr(self.amap_service, "get_city_info"):
            return None
        city_info = await self.amap_service.get_city_info(destination)
        if not city_info:
            return None
        center = city_info.get("center") or {}
        lng = center.get("longitude")
        lat = center.get("latitude")
        if lng is None or lat is None:
            return None
        return (float(lng), float(lat))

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
        alternatives: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        reasons = []
        if restaurant.get("distance"):
            reasons.append(f"距当日活动点约 {int(restaurant['distance'])} 米")
        if restaurant.get("business_area"):
            reasons.append(f"位于 {restaurant['business_area']}")
        if restaurant.get("rating"):
            reasons.append(f"评分 {restaurant.get('rating')}")
        if keywords:
            reasons.append(f"优先匹配 {'/'.join(keywords[:3])}")
        if weather_context and weather_context.is_rainy:
            reasons.append("雨天优先就近室内用餐")
        alternatives = alternatives or []
        if alternatives:
            names = [str(item.get("name") or "").strip() for item in alternatives if item.get("name")]
            if names:
                reasons.append(f"备选：{' / '.join(names[:2])}")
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
            "breakfast": "早餐",
            "lunch": "午餐",
            "dinner": "晚餐",
        }

        for day in itinerary:
            day_insertions = by_date.get(day.date, [])
            for insertion in day_insertions:
                mt = insertion.get("meal_type", "lunch")
                slot_time = str(insertion.get("meal_time") or "12:30")
                label = meal_match.get(mt, "午餐")

                matched = False
                for activity in day.activities:
                    if label in activity.title:
                        activity.title = f"{label}：{insertion['restaurant_name']}"
                        activity.time = slot_time
                        activity.location = insertion.get("address")
                        activity.description = insertion.get("reason")
                        activity.map_link = insertion.get("amap_link")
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
                        map_link=insertion.get("amap_link"),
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
        hotel_insertions: List[Dict[str, Any]],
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
        if hotel_insertions:
            notes.append("每一天都补齐了酒店节点，形成酒店-景点-餐饮的完整日程闭环。")
        if "控糖" in (health.get("health_goals") or []):
            notes.append("用餐插点优先轻食/清淡选项，减少高糖高油密集安排。")
        if "高蛋白" in (health.get("health_goals") or []):
            notes.append("已优先纳入更容易补充蛋白质的餐饮关键词。")
        if weather_context and weather_context.is_rainy:
            notes.append("雨天压缩跨区移动，午餐优先安排在景点附近室内商圈。")
        if constraint_set.hard.daily_budget_limit:
            notes.append("住宿和餐饮预算按同一日预算上限联动，避免单点超支。")
        return notes
