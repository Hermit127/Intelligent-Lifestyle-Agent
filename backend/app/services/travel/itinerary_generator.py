"""
Candidate POI pooling and deterministic itinerary draft generation.
"""
from __future__ import annotations

import math
import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.schemas.travel import ActivityItem, DayItinerary
from app.services.context.weather_context_service import WeatherContext
from app.services.policy.mode_policy_service import ModePolicyService
from app.services.travel.constraints import ConstraintSet


class POICandidate(BaseModel):
    id: Optional[str] = None
    name: str
    location: Dict[str, float] = Field(default_factory=dict)
    address: Optional[str] = None
    poi_type: Optional[str] = None
    rating: Optional[str] = None
    cost: Optional[str] = None
    cost_value: float = 0.0
    tags: List[str] = Field(default_factory=list)
    indoor_score: float = 0.0
    family_friendly: bool = False
    elderly_friendly: bool = False
    budget_friendly: bool = False
    photo_friendly: bool = False
    shopping_friendly: bool = False
    nightlife_friendly: bool = False
    food_friendly: bool = False
    estimated_visit_minutes: int = 120
    visit_duration_reason: Optional[str] = None
    visit_duration_source: Optional[str] = None
    visit_duration_confidence: Optional[float] = None
    weather_risk: float = 0.0
    ticketing: Dict[str, Any] = Field(default_factory=dict)
    source: Dict[str, Any] = Field(default_factory=dict)


class TravelPlanCandidate(BaseModel):
    candidate_id: str
    label: str
    strategy: str
    weather_mode: str
    itinerary: List[DayItinerary] = Field(default_factory=list)
    selected_pois: List[POICandidate] = Field(default_factory=list)
    total_estimated_cost: float = 0.0
    daily_estimated_costs: List[float] = Field(default_factory=list)
    route_distance_hint_km: float = 0.0
    outdoor_activity_ratio: float = 0.0
    rest_slots: int = 0
    meal_slots: int = 0
    hard_conflicts: List[str] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)


class ItineraryGenerator:
    """Build POI pools and candidate itineraries before scoring."""

    _INDOOR_HINTS = ("博物馆", "美术馆", "科技馆", "书店", "商场", "展览", "艺术馆", "影城")
    _OUTDOOR_HINTS = ("公园", "园", "湖", "山", "古镇", "湿地", "乐园", "动物园", "植物园", "街区", "景区")
    _PHOTO_HINTS = ("塔", "桥", "湖", "园", "古镇", "城", "观景", "日落", "夜景")
    _SHOPPING_HINTS = ("商场", "步行街", "奥莱", "市集", "街", "mall", "购物")
    _FOOD_HINTS = ("美食", "小吃", "餐厅", "夜市", "咖啡", "茶馆")
    _NIGHT_HINTS = ("夜景", "夜游", "酒吧", "演出", "livehouse", "江边", "码头")
    _FAMILY_HINTS = ("乐园", "动物园", "海洋", "亲子", "公园")
    _ELDERLY_HINTS = ("博物馆", "园林", "古镇", "寺", "馆")
    _LONG_STAY_HINTS = ("长城", "景区", "国家公园", "度假区", "古镇", "古城", "主题乐园", "欢乐谷", "迪士尼", "海洋馆", "动物园")
    _MEDIUM_STAY_HINTS = ("博物馆", "美术馆", "科技馆", "宫", "故宫", "寺", "园林", "湿地", "植物园", "湖", "山", "步行街")
    _SHORT_STAY_HINTS = ("商场", "市集", "文创", "街区", "塔", "观景", "广场", "公园")

    def build_poi_pool(
        self,
        *,
        attractions_raw: List[Dict[str, Any]],
        constraint_set: ConstraintSet,
    ) -> List[POICandidate]:
        poi_pool: List[POICandidate] = []
        for raw in attractions_raw:
            if not isinstance(raw, dict) or not raw.get("name"):
                continue
            tags = self._infer_tags(raw)
            cost_value = self._parse_cost(raw.get("cost"))
            ticketing = raw.get("ticketing") or {}
            poi_pool.append(
                POICandidate(
                    id=raw.get("id"),
                    name=raw.get("name"),
                    location=raw.get("location") or {},
                    address=raw.get("address"),
                    poi_type=raw.get("type"),
                    rating=str(raw.get("rating") or ""),
                    cost=str(raw.get("cost") or ""),
                    cost_value=cost_value,
                    tags=tags,
                    indoor_score=self._infer_indoor_score(raw, tags),
                    family_friendly="family" in tags,
                    elderly_friendly="elderly" in tags,
                    budget_friendly=cost_value == 0 or cost_value <= 80,
                    photo_friendly="photo" in tags,
                    shopping_friendly="shopping" in tags,
                    nightlife_friendly="nightlife" in tags,
                    food_friendly="food" in tags,
                    estimated_visit_minutes=self._estimate_visit_minutes(raw=raw, tags=tags),
                    visit_duration_reason=str(raw.get("visit_duration_reason") or "") or None,
                    visit_duration_source=str(raw.get("visit_duration_source") or "") or None,
                    visit_duration_confidence=(
                        float(raw.get("visit_duration_confidence"))
                        if raw.get("visit_duration_confidence") not in (None, "", [])
                        else None
                    ),
                    weather_risk=0.9 if "outdoor" in tags else 0.2,
                    ticketing=ticketing,
                    source=raw,
                )
            )

        if not poi_pool:
            poi_pool.extend(self._build_fallback_pois(constraint_set))
        return poi_pool

    def generate_candidates(
        self,
        *,
        destination: str,
        start_date: date,
        end_date: date,
        constraint_set: ConstraintSet,
        poi_pool: List[POICandidate],
        weather_forecast: Optional[Dict[str, Any]],
        include_weather_alternate: bool = True,
        weather_context: Optional[WeatherContext] = None,
        mode: str = "standard",
    ) -> List[TravelPlanCandidate]:
        policy = ModePolicyService.get_policy(mode=mode, domain="travel")
        strategies = [
            ("balanced", "平衡方案", "sunny"),
            ("relaxed", "低强度方案", "sunny"),
            ("budget", "预算优先方案", "sunny"),
        ]
        if include_weather_alternate:
            strategies.append(("weather_safe", "天气保守方案", "rainy"))

        generated: List[TravelPlanCandidate] = []
        for strategy, label, weather_mode in strategies:
            candidate = self._build_candidate(
                destination=destination,
                start_date=start_date,
                end_date=end_date,
                constraint_set=constraint_set,
                poi_pool=poi_pool,
                weather_forecast=weather_forecast,
                weather_context=weather_context,
                strategy=strategy,
                label=label,
                weather_mode=weather_mode,
                mode_policy=policy,
            )
            generated.append(candidate)
        return generated

    def _build_candidate(
        self,
        *,
        destination: str,
        start_date: date,
        end_date: date,
        constraint_set: ConstraintSet,
        poi_pool: List[POICandidate],
        weather_forecast: Optional[Dict[str, Any]],
        weather_context: Optional[WeatherContext],
        strategy: str,
        label: str,
        weather_mode: str,
        mode_policy: Dict[str, Any],
    ) -> TravelPlanCandidate:
        day_count = max((end_date - start_date).days + 1, 1)
        selected_pois = self._pick_pois_for_strategy(
            poi_pool=poi_pool,
            constraint_set=constraint_set,
            day_count=day_count,
            strategy=strategy,
            weather_mode=weather_mode,
            weather_context=weather_context,
            mode_policy=mode_policy,
        )
        itinerary: List[DayItinerary] = []
        daily_costs: List[float] = []
        route_hint = 0.0
        rest_slots = 0
        meal_slots = 0

        for index in range(day_count):
            current_date = start_date + timedelta(days=index)
            pois_for_day = selected_pois[index::day_count]
            if not pois_for_day:
                pois_for_day = [self._build_generic_city_walk(destination, index == day_count - 1)]
            pois_for_day = self._greedy_tsp_order(pois_for_day)
            weather_text = self._lookup_weather_text(weather_forecast, current_date)
            day_result = self._build_day_itinerary(
                destination=destination,
                current_date=current_date,
                day_index=index,
                pois=pois_for_day,
                strategy=strategy,
                weather_mode=weather_mode,
                weather_text=weather_text,
                constraint_set=constraint_set,
            )
            itinerary.append(day_result["day"])
            daily_costs.append(day_result["estimated_cost"])
            route_hint += day_result["route_hint_km"]
            rest_slots += day_result["rest_slots"]
            meal_slots += day_result["meal_slots"]

        candidate = TravelPlanCandidate(
            candidate_id=f"{strategy}-{weather_mode}",
            label=label,
            strategy=strategy,
            weather_mode=weather_mode,
            itinerary=itinerary,
            selected_pois=selected_pois,
            total_estimated_cost=round(sum(daily_costs), 2),
            daily_estimated_costs=daily_costs,
            route_distance_hint_km=round(route_hint, 2),
            outdoor_activity_ratio=self._compute_outdoor_ratio(selected_pois),
            rest_slots=rest_slots,
            meal_slots=meal_slots,
            hard_conflicts=self._collect_hard_conflicts(selected_pois, constraint_set),
            notes=self._build_candidate_notes(strategy, weather_mode, constraint_set),
        )
        return candidate

    def _pick_pois_for_strategy(
        self,
        *,
        poi_pool: List[POICandidate],
        constraint_set: ConstraintSet,
        day_count: int,
        strategy: str,
        weather_mode: str,
        weather_context: Optional[WeatherContext],
        mode_policy: Dict[str, Any],
    ) -> List[POICandidate]:
        ranked = sorted(
            poi_pool,
            key=lambda poi: self._score_poi_for_strategy(
                poi=poi,
                constraint_set=constraint_set,
                strategy=strategy,
                weather_mode=weather_mode,
                weather_context=weather_context,
                mode_policy=mode_policy,
            ),
            reverse=True,
        )

        selected: List[POICandidate] = []
        must_visit_names = set(constraint_set.hard.must_visit_pois or [])
        for required_name in constraint_set.hard.must_visit_pois:
            match = self._find_matching_poi(required_name, ranked)
            if match and match not in selected:
                selected.append(match)

        # Soft constraints are not just scoring hints: ensure at least one POI is selected
        # for each explicit high-priority preference when candidates are available.
        selected = self._ensure_preference_coverage(
            selected=selected,
            ranked=ranked,
            constraint_set=constraint_set,
        )

        target_per_day = 3 if constraint_set.soft.pace_preference == "high" else 2
        if strategy == "relaxed":
            target_per_day = 2
        if strategy == "weather_safe":
            target_per_day = 2
        if strategy == "balanced":
            target_per_day = 4
        if strategy == "budget":
            target_per_day = 3
        if constraint_set.soft.pace_preference == "high":
            target_per_day = max(target_per_day, 5)
        if weather_context and weather_context.is_extreme:
            target_per_day = max(1, target_per_day - 1)
        if float(mode_policy.get("route_complexity_tolerance") or 1.0) > 1.1:
            target_per_day += 1
        needed_total = max(day_count * target_per_day, len(selected))
        budget_limit = constraint_set.hard.daily_budget_limit
        max_total_budget = budget_limit * max(day_count, 1) if budget_limit is not None else None

        running_cost = sum(poi.cost_value for poi in selected)

        for poi in ranked:
            if poi in selected:
                continue
            if len(selected) >= needed_total:
                break
            if max_total_budget is not None and not any(
                required in poi.name or poi.name in required for required in must_visit_names
            ):
                if running_cost + poi.cost_value > max_total_budget:
                    continue
            selected.append(poi)
            running_cost += poi.cost_value
        return selected

    def _ensure_preference_coverage(
        self,
        *,
        selected: List[POICandidate],
        ranked: List[POICandidate],
        constraint_set: ConstraintSet,
    ) -> List[POICandidate]:
        coverage_rules: List[str] = []
        if constraint_set.soft.shopping_preference == "high":
            coverage_rules.append("shopping")
        if constraint_set.soft.photography_preference == "high":
            coverage_rules.append("photo")
        if constraint_set.soft.nightlife_preference == "high":
            coverage_rules.append("nightlife")
        if constraint_set.soft.food_preferences:
            coverage_rules.append("food")

        for rule in coverage_rules:
            if any(self._poi_matches_preference(poi, rule) for poi in selected):
                continue
            match = next((poi for poi in ranked if self._poi_matches_preference(poi, rule)), None)
            if match and match not in selected:
                selected.append(match)

        return selected

    @staticmethod
    def _poi_matches_preference(poi: POICandidate, rule: str) -> bool:
        if rule == "shopping":
            return poi.shopping_friendly or "shopping" in poi.tags
        if rule == "photo":
            return poi.photo_friendly or "photo" in poi.tags
        if rule == "nightlife":
            return poi.nightlife_friendly or "nightlife" in poi.tags
        if rule == "food":
            return poi.food_friendly or "food" in poi.tags
        return False

    def _score_poi_for_strategy(
        self,
        *,
        poi: POICandidate,
        constraint_set: ConstraintSet,
        strategy: str,
        weather_mode: str,
        weather_context: Optional[WeatherContext],
        mode_policy: Dict[str, Any],
    ) -> float:
        score = 10.0
        required_names = constraint_set.hard.must_visit_pois
        if any(required in poi.name or poi.name in required for required in required_names):
            score += 40

        pace = constraint_set.soft.pace_preference
        if strategy == "weather_safe" or weather_mode == "rainy":
            score += poi.indoor_score * 25
            score -= poi.weather_risk * 20
        else:
            score += (1 - poi.weather_risk) * 8
        if weather_context:
            travel_weights = weather_context.travel_weights
            if "outdoor" in poi.tags:
                score += 10 * (travel_weights.get("outdoor_boost", 1.0) - 1.0)
            if "indoor" in poi.tags:
                score += 10 * (travel_weights.get("indoor_boost", 1.0) - 1.0)
            score -= poi.weather_risk * 6 * (travel_weights.get("distance_penalty", 1.0) - 1.0)

        if strategy == "budget":
            score += 20 if poi.budget_friendly else -15
            score -= min(poi.cost_value, 200) / 10
        if strategy == "relaxed" or pace == "low":
            score += 12 if poi.elderly_friendly else 0
            score += 10 if poi.family_friendly else 0
            score += 8 if poi.indoor_score >= 0.5 else 0
        if pace == "high":
            score += 6 if poi.weather_risk < 0.6 else 0

        if constraint_set.soft.food_preferences and poi.food_friendly:
            score += 12
        if constraint_set.soft.shopping_preference == "high" and poi.shopping_friendly:
            score += 12
        if constraint_set.soft.photography_preference == "high" and poi.photo_friendly:
            score += 10
        if constraint_set.soft.nightlife_preference == "high" and poi.nightlife_friendly:
            score += 12

        if "family" in constraint_set.hard.traveler_groups and poi.family_friendly:
            score += 10
        if "elderly" in constraint_set.hard.traveler_groups and poi.elderly_friendly:
            score += 10
        if "limited_walking" in constraint_set.hard.accessibility_needs and poi.weather_risk > 0.5:
            score -= 10
        novelty_multiplier = float(mode_policy.get("novelty_multiplier") or 1.0)
        if novelty_multiplier > 1.0 and any(tag in poi.tags for tag in ["photo", "nightlife", "shopping"]):
            score += 8 * (novelty_multiplier - 1.0)
        return score

    def _build_day_itinerary(
        self,
        *,
        destination: str,
        current_date: date,
        day_index: int,
        pois: List[POICandidate],
        strategy: str,
        weather_mode: str,
        weather_text: str,
        constraint_set: ConstraintSet,
    ) -> Dict[str, Any]:
        activities: List[ActivityItem] = []
        estimated_cost = 0.0
        route_hint_km = 0.0
        rest_slots = 0
        meal_slots = 0
        previous_poi: Optional[POICandidate] = None
        has_planned_poi = False

        day_start = self._choose_day_start_minutes(constraint_set, strategy)
        day_end = self._choose_day_end_minutes(constraint_set, strategy)
        lunch_start = 12 * 60
        lunch_end = 13 * 60 + 30
        dinner_start = 18 * 60
        latest_dinner_start = 20 * 60
        current_minutes = day_start + 30
        lunch_inserted = False

        preferred_foods = self._extract_specific_food_items(constraint_set.soft.food_preferences)
        lunch_title = "午餐：当地特色美食" if constraint_set.soft.food_preferences else "午餐：就近用餐"
        lunch_desc = "预留合理用餐时间，避免长时间空腹移动"
        if preferred_foods:
            lunch_title = f"午餐：{preferred_foods[0]}"
            lunch_desc = f"优先安排你点名的美食（{'、'.join(preferred_foods[:2])}），并控制排队与步行成本。"

        activities.append(
            ActivityItem(
                time=self._format_clock(day_start),
                title="出发与路线确认",
                description="检查交通和预约信息，预留入园与安检缓冲。",
                location=f"{destination}当日出发点",
                duration="30分钟",
            )
        )

        for poi in pois:
            transfer_minutes = 25 if previous_poi is None else self._estimate_transfer_minutes(previous_poi, poi)
            poi_duration = self._adjust_visit_minutes_for_profile(
                poi=poi,
                base_minutes=poi.estimated_visit_minutes,
                constraint_set=constraint_set,
                strategy=strategy,
            )

            if (not lunch_inserted) and (current_minutes >= lunch_start or current_minutes + transfer_minutes >= lunch_start):
                lunch_time = min(max(current_minutes, lunch_start), lunch_end)
                activities.append(
                    ActivityItem(
                        time=self._format_clock(lunch_time),
                        title=lunch_title,
                        description=lunch_desc,
                        location=f"{destination}市区",
                        duration="1.2小时",
                    )
                )
                meal_slots += 1
                lunch_inserted = True
                current_minutes = lunch_time + 72

            poi_start = current_minutes + transfer_minutes
            if poi_start + poi_duration > day_end - 75:
                break

            activities.append(
                ActivityItem(
                    time=self._format_clock(poi_start),
                    title=poi.name,
                    description=self._build_activity_description(poi, weather_mode),
                    location=poi.address or f"{destination}{poi.name}",
                    duration=self._format_minutes(poi_duration),
                    location_coords=poi.location or None,
                    attraction_id=poi.id,
                    ticket_link=poi.ticketing.get("external_link"),
                    map_link=poi.ticketing.get("external_link"),
                    opening_hours=poi.ticketing.get("opening_hours"),
                    reservation_required=poi.ticketing.get("reservation_required"),
                    reference_price=poi.ticketing.get("reference_price"),
                    external_link=poi.ticketing.get("external_link"),
                    visit_duration_reason=poi.visit_duration_reason,
                    visit_duration_source=poi.visit_duration_source,
                    visit_duration_confidence=poi.visit_duration_confidence,
                )
            )
            has_planned_poi = True
            estimated_cost += poi.cost_value
            if previous_poi is not None:
                route_hint_km += self._estimate_distance_km(previous_poi, poi)
            previous_poi = poi
            current_minutes = poi_start + poi_duration

            if self._needs_mid_break(constraint_set=constraint_set, strategy=strategy, poi=poi):
                break_minutes = 20 if "elderly" in constraint_set.hard.traveler_groups else 15
                if current_minutes + break_minutes < day_end - 60:
                    activities.append(
                        ActivityItem(
                            time=self._format_clock(current_minutes),
                            title="补水与短休",
                            description="在景点间补充体力，避免连续高强度步行。",
                            location="景区休息区",
                            duration=self._format_minutes(break_minutes),
                        )
                    )
                    current_minutes += break_minutes
                    rest_slots += 1

        if not has_planned_poi:
            poi = self._build_generic_city_walk(destination, is_last_day=False)
            fallback_minutes = self._adjust_visit_minutes_for_profile(
                poi=poi,
                base_minutes=poi.estimated_visit_minutes,
                constraint_set=constraint_set,
                strategy=strategy,
            )
            activities.append(
                ActivityItem(
                    time=self._format_clock(max(current_minutes, day_start + 90)),
                    title=poi.name,
                    description=self._build_activity_description(poi, weather_mode),
                    location=poi.address or f"{destination}{poi.name}",
                    duration=self._format_minutes(fallback_minutes),
                )
            )
            has_planned_poi = True

        if not lunch_inserted:
            lunch_time = min(max(current_minutes, lunch_start), lunch_end)
            activities.append(
                ActivityItem(
                    time=self._format_clock(lunch_time),
                    title=lunch_title,
                    description=lunch_desc,
                    location=f"{destination}市区",
                    duration="1.2小时",
                )
            )
            meal_slots += 1
            current_minutes = lunch_time + 72

        needs_rest = strategy == "relaxed" or constraint_set.common_sense.preserve_rest_time
        if needs_rest and rest_slots == 0:
            rest_time = min(max(current_minutes, 15 * 60), 17 * 60)
            if rest_time + 45 < day_end:
                activities.append(
                ActivityItem(
                    time=self._format_clock(rest_time),
                    title="休息/自由活动",
                    description="预留缓冲时间，避免连续赶路导致疲劳",
                    location="酒店或附近休息点",
                    duration="45分钟",
                )
                )
                rest_slots += 1
                current_minutes = max(current_minutes, rest_time + 45)

        dinner_time = max(current_minutes + 20, dinner_start)
        dinner_time = min(dinner_time, latest_dinner_start)
        if constraint_set.soft.nightlife_preference == "high":
            activities.append(
                ActivityItem(
                    time=self._format_clock(max(dinner_time, 19 * 60 + 30)),
                    title="夜间漫游",
                    description="结合夜景或轻度夜生活安排，保持弹性",
                    location=f"{destination}核心商圈",
                    duration="1.5小时",
                )
            )
        else:
            dinner_desc = "根据体力和天气，确认次日重点与可替换项。"
            if len(preferred_foods) >= 2:
                dinner_desc = f"晚餐优先考虑 {preferred_foods[1]}，并复盘次日路线。"
            elif preferred_foods:
                dinner_desc = f"晚餐继续围绕 {preferred_foods[0]} 做同类备选，避免踩雷。"
            activities.append(
                ActivityItem(
                    time=self._format_clock(dinner_time),
                    title="晚餐与当日复盘",
                    description=dinner_desc,
                    location=f"{destination}住宿区附近",
                    duration="1小时",
                )
            )
            meal_slots += 1

        activities.sort(key=lambda item: item.time or "")

        day_title = f"第{day_index + 1}天：{destination}{'雨天' if weather_mode == 'rainy' else ''}行程"
        return {
            "day": DayItinerary(
                date=current_date.strftime("%Y-%m-%d"),
                day_title=day_title,
                activities=activities,
                weather=weather_text,
            ),
            "estimated_cost": round(estimated_cost, 2),
            "route_hint_km": route_hint_km,
            "rest_slots": rest_slots,
            "meal_slots": meal_slots,
        }

    def _collect_hard_conflicts(
        self,
        selected_pois: List[POICandidate],
        constraint_set: ConstraintSet,
    ) -> List[str]:
        conflicts: List[str] = []
        for required_name in constraint_set.hard.must_visit_pois:
            if not any(required_name in poi.name or poi.name in required_name for poi in selected_pois):
                conflicts.append(f"未满足必去点：{required_name}")

        daily_budget = constraint_set.hard.daily_budget_limit
        if daily_budget is not None and selected_pois:
            per_day_average = sum(poi.cost_value for poi in selected_pois) / max(constraint_set.hard.total_days or 1, 1)
            if per_day_average > daily_budget:
                conflicts.append(
                    f"日均成本约 {per_day_average:.0f} 元，超出预算上限 {daily_budget:.0f} 元"
                )
        return conflicts

    @staticmethod
    def _extract_specific_food_items(food_preferences: List[str]) -> List[str]:
        generic_tokens = {
            "美食", "小吃", "咖啡", "火锅", "餐厅", "甜品", "夜宵",
            "food", "shopping", "nightlife", "photo",
        }
        result: List[str] = []
        for item in food_preferences or []:
            value = str(item).strip()
            if not value:
                continue
            if value in generic_tokens:
                continue
            if len(value) < 2:
                continue
            if value not in result:
                result.append(value)
        return result[:3]

    @staticmethod
    def _build_candidate_notes(
        strategy: str,
        weather_mode: str,
        constraint_set: ConstraintSet,
    ) -> List[str]:
        notes = [f"采用 {strategy} 候选生成策略"]
        if weather_mode == "rainy":
            notes.append("优先使用室内或低天气风险 POI")
        if constraint_set.hard.must_visit_pois:
            notes.append("优先锁定必去点后再填充顺路候选")
        if constraint_set.common_sense.preserve_rest_time:
            notes.append("默认插入午餐和休息缓冲")
        return notes

    @staticmethod
    def _lookup_weather_text(weather_forecast: Optional[Dict[str, Any]], current_date: date) -> str:
        if not weather_forecast:
            return "天气待确认"
        for item in weather_forecast.get("forecast_days", []):
            if item.get("date") == current_date.strftime("%Y-%m-%d"):
                return f"{item.get('weather_type', '天气待确认')} {item.get('temperature_range', '')}".strip()
        return weather_forecast.get("recommendation", "天气待确认")

    def _build_generic_city_walk(self, destination: str, is_last_day: bool) -> POICandidate:
        name = f"{destination}城市历史文化馆" if is_last_day else f"{destination}城市博物馆"
        return POICandidate(
            id=None,
            name=name,
            address=f"{destination}市中心文化区",
            poi_type="fallback",
            tags=["indoor", "photo", "family", "elderly"],
            indoor_score=0.9,
            elderly_friendly=True,
            family_friendly=True,
            budget_friendly=True,
            estimated_visit_minutes=120,
            ticketing={
                "opening_hours": "09:00-17:00",
                "reservation_required": False,
                "reference_price": "0-60元",
                "external_link": None,
            },
        )

    def _compute_outdoor_ratio(self, selected_pois: List[POICandidate]) -> float:
        if not selected_pois:
            return 0.0
        outdoor_count = sum(1 for poi in selected_pois if "outdoor" in poi.tags)
        return round(outdoor_count / len(selected_pois), 2)

    @staticmethod
    def _format_minutes(minutes: int) -> str:
        hours = minutes / 60
        if hours.is_integer():
            return f"{int(hours)}小时"
        return f"{hours:.1f}小时"

    @staticmethod
    def _format_clock(total_minutes: int) -> str:
        safe = max(0, min(total_minutes, 23 * 60 + 59))
        hour = safe // 60
        minute = safe % 60
        return f"{hour:02d}:{minute:02d}"

    def _choose_day_start_minutes(self, constraint_set: ConstraintSet, strategy: str) -> int:
        raw_text = str(getattr(constraint_set, "raw_text", "") or "")
        lowered = raw_text.lower()

        late_start_hints = ["不想早起", "晚点", "晚一点", "睡到自然醒", "慢慢来", "别太早", "不早起"]
        early_start_hints = ["早起", "赶早", "一早", "越早越好", "早出发"]

        if any(token in raw_text for token in late_start_hints):
            return 10 * 60
        if any(token in raw_text for token in ["中午出发", "下午出发"]):
            return 11 * 60
        if any(token in lowered for token in ["late start", "sleep in"]):
            return 10 * 60
        if any(token in raw_text for token in early_start_hints) or any(token in lowered for token in ["early start"]):
            return 8 * 60

        if strategy == "relaxed" or constraint_set.soft.pace_preference == "low":
            return 9 * 60 + 30
        if "elderly" in constraint_set.hard.traveler_groups or "family" in constraint_set.hard.traveler_groups:
            return 9 * 60 + 30
        if strategy == "weather_safe":
            return 9 * 60
        if constraint_set.soft.pace_preference == "high":
            return 8 * 60 + 30
        return 9 * 60

    def _choose_day_end_minutes(self, constraint_set: ConstraintSet, strategy: str) -> int:
        if strategy == "relaxed" or constraint_set.soft.pace_preference == "low":
            return 20 * 60
        if "elderly" in constraint_set.hard.traveler_groups or "family" in constraint_set.hard.traveler_groups:
            return 20 * 60
        return 21 * 60

    def _adjust_visit_minutes_for_profile(
        self,
        *,
        poi: POICandidate,
        base_minutes: int,
        constraint_set: ConstraintSet,
        strategy: str,
    ) -> int:
        factor = 1.0
        if "elderly" in constraint_set.hard.traveler_groups:
            factor += 0.2
        if "family" in constraint_set.hard.traveler_groups:
            factor += 0.1
        if "limited_walking" in constraint_set.hard.accessibility_needs:
            factor += 0.15 if "outdoor" in poi.tags else 0.08
        if strategy == "relaxed" or constraint_set.soft.pace_preference == "low":
            factor += 0.15
        if constraint_set.soft.pace_preference == "high":
            factor -= 0.15
        adjusted = int(round(base_minutes * factor))
        return max(45, min(adjusted, 360))

    def _estimate_transfer_minutes(self, a: POICandidate, b: POICandidate) -> int:
        distance_km = self._estimate_distance_km(a, b)
        raw_minutes = int(distance_km * 12) + 12
        return max(12, min(raw_minutes, 60))

    @staticmethod
    def _needs_mid_break(
        *,
        constraint_set: ConstraintSet,
        strategy: str,
        poi: POICandidate,
    ) -> bool:
        if strategy == "relaxed":
            return True
        if "elderly" in constraint_set.hard.traveler_groups:
            return True
        if "family" in constraint_set.hard.traveler_groups and "outdoor" in poi.tags:
            return True
        return False

    def _infer_tags(self, raw: Dict[str, Any]) -> List[str]:
        name = str(raw.get("name") or "")
        poi_type = str(raw.get("type") or "")
        text = f"{name} {poi_type}"
        tags: List[str] = []
        if any(token in text for token in self._INDOOR_HINTS):
            tags.append("indoor")
        if any(token in text for token in self._OUTDOOR_HINTS) or "indoor" not in tags:
            tags.append("outdoor")
        if any(token in text for token in self._PHOTO_HINTS):
            tags.append("photo")
        if any(token in text.lower() for token in [item.lower() for item in self._SHOPPING_HINTS]):
            tags.append("shopping")
        if any(token in text for token in self._FOOD_HINTS):
            tags.append("food")
        if any(token in text.lower() for token in [item.lower() for item in self._NIGHT_HINTS]):
            tags.append("nightlife")
        if any(token in text for token in self._FAMILY_HINTS):
            tags.append("family")
        if any(token in text for token in self._ELDERLY_HINTS):
            tags.append("elderly")
        return list(dict.fromkeys(tags))

    def _infer_indoor_score(self, raw: Dict[str, Any], tags: List[str]) -> float:
        if "indoor" in tags and "outdoor" not in tags:
            return 1.0
        if "indoor" in tags:
            return 0.7
        open_hours = str((raw.get("ticketing") or {}).get("opening_hours") or "")
        if open_hours and "全天" not in open_hours:
            return 0.4
        return 0.1

    @staticmethod
    def _parse_cost(value: Any) -> float:
        if value in (None, "", [], {}):
            return 0.0
        if isinstance(value, (int, float)):
            return float(value)
        match = re.search(r"(\d+(?:\.\d+)?)", str(value))
        return float(match.group(1)) if match else 0.0

    @staticmethod
    def _find_matching_poi(required_name: str, poi_pool: List[POICandidate]) -> Optional[POICandidate]:
        for poi in poi_pool:
            if required_name in poi.name or poi.name in required_name:
                return poi
        return None

    @staticmethod
    def _build_activity_description(poi: POICandidate, weather_mode: str) -> str:
        price_hint = poi.ticketing.get("reference_price") or poi.cost or "价格以现场为准"
        open_hint = poi.ticketing.get("opening_hours") or "营业时间以官方公告为准"
        if weather_mode == "rainy" and poi.indoor_score >= 0.5:
            return f"雨天友好候选，减少长时间暴露在户外。建议提前确认开放时段：{open_hint}。"
        if poi.photo_friendly:
            return f"兼顾打卡拍照与游览节奏，建议错峰拍摄；参考消费：{price_hint}。"
        if poi.family_friendly:
            return f"对亲子同行更友好，停留时长控制在可接受范围，开放信息：{open_hint}。"
        return f"结合通行距离与开放时段安排该站点，建议按现场排队情况微调；参考消费：{price_hint}。"

    def _estimate_visit_minutes(self, raw: Dict[str, Any], tags: List[str]) -> int:
        """Estimate realistic dwell time from POI metadata and common attraction patterns."""
        ticketing = raw.get("ticketing") or {}
        candidate_values = [
            raw.get("estimated_visit_minutes"),
            raw.get("visit_minutes"),
            raw.get("visit_duration"),
            ticketing.get("visit_minutes"),
            ticketing.get("estimated_visit_minutes"),
        ]

        for value in candidate_values:
            parsed = self._parse_minutes_value(value)
            if parsed is not None:
                return max(45, min(parsed, 480))

        name = str(raw.get("name") or "")
        poi_type = str(raw.get("type") or "")
        text = f"{name} {poi_type}"

        if "长城" in text:
            # Public travel guides commonly suggest 2-3h hiking sections; with queue and transfer it is often half-day.
            return 240
        if any(token in text for token in self._LONG_STAY_HINTS):
            return 180
        if any(token in text for token in self._MEDIUM_STAY_HINTS):
            return 120
        if any(token in text for token in self._SHORT_STAY_HINTS):
            return 90
        if "shopping" in tags:
            return 90
        if "outdoor" in tags:
            return 150
        return 120

    @staticmethod
    def _parse_minutes_value(value: Any) -> Optional[int]:
        if value in (None, "", [], {}):
            return None
        if isinstance(value, (int, float)):
            minutes = int(value)
            return minutes if 20 <= minutes <= 720 else None

        text = str(value)
        hour_match = re.search(r"(\d+(?:\.\d+)?)\s*(小时|h)", text, flags=re.IGNORECASE)
        minute_match = re.search(r"(\d+)\s*(分钟|min)", text, flags=re.IGNORECASE)
        if hour_match:
            total = int(float(hour_match.group(1)) * 60)
            if minute_match:
                total += int(minute_match.group(1))
            return total

        number_match = re.search(r"(\d+)", text)
        if not number_match:
            return None
        number = int(number_match.group(1))
        lower = text.lower()
        if "天" in text:
            return max(360, number * 360)
        if "小时" in text or "h" in lower:
            return number * 60
        return number

    @staticmethod
    def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Haversine formula for accurate great-circle distance."""
        R = 6371.0
        d_lat = math.radians(lat2 - lat1)
        d_lon = math.radians(lon2 - lon1)
        a = (math.sin(d_lat / 2) ** 2
             + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
             * math.sin(d_lon / 2) ** 2)
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    def _estimate_distance_km(self, a: POICandidate, b: POICandidate) -> float:
        a_lon = float((a.location or {}).get("longitude") or 0)
        a_lat = float((a.location or {}).get("latitude") or 0)
        b_lon = float((b.location or {}).get("longitude") or 0)
        b_lat = float((b.location or {}).get("latitude") or 0)
        if not all([a_lon, a_lat, b_lon, b_lat]):
            return 2.0
        return round(self._haversine_km(a_lat, a_lon, b_lat, b_lon), 2)

    def _greedy_tsp_order(self, pois: List[POICandidate]) -> List[POICandidate]:
        """Greedy nearest-neighbor TSP to minimize total travel distance.

        Optionally applies 2-opt improvement for small lists.
        """
        if len(pois) <= 2:
            return list(pois)

        remaining = list(range(len(pois)))
        order = [remaining.pop(0)]

        while remaining:
            last = order[-1]
            best_idx = min(
                remaining,
                key=lambda i: self._estimate_distance_km(pois[last], pois[i]),
            )
            remaining.remove(best_idx)
            order.append(best_idx)

        ordered = [pois[i] for i in order]

        if len(ordered) <= 8:
            ordered = self._two_opt_improve(ordered)

        return ordered

    def _two_opt_improve(self, route: List[POICandidate]) -> List[POICandidate]:
        """2-opt local search improvement for the TSP route."""
        n = len(route)
        if n < 4:
            return route

        def total_dist(r: List[POICandidate]) -> float:
            return sum(self._estimate_distance_km(r[i], r[i + 1]) for i in range(len(r) - 1))

        improved = True
        best = list(route)
        best_cost = total_dist(best)

        while improved:
            improved = False
            for i in range(1, n - 1):
                for j in range(i + 1, n):
                    candidate = best[:i] + best[i:j + 1][::-1] + best[j + 1:]
                    cost = total_dist(candidate)
                    if cost < best_cost - 0.01:
                        best = candidate
                        best_cost = cost
                        improved = True
        return best

    def _build_fallback_pois(self, constraint_set: ConstraintSet) -> List[POICandidate]:
        destination = constraint_set.hard.destination or "目的地"
        return [
            POICandidate(
                name=f"{destination}博物馆",
                address=f"{destination}市中心",
                poi_type="fallback",
                tags=["indoor", "elderly"],
                indoor_score=1.0,
                elderly_friendly=True,
                budget_friendly=True,
                ticketing={
                    "opening_hours": "09:00-17:00",
                    "reservation_required": True,
                    "reference_price": "以场馆公告为准",
                    "external_link": None,
                },
            ),
            POICandidate(
                name=f"{destination}城市公园",
                address=f"{destination}主城区",
                poi_type="fallback",
                tags=["outdoor", "family", "photo"],
                indoor_score=0.1,
                family_friendly=True,
                photo_friendly=True,
                budget_friendly=True,
                ticketing={
                    "opening_hours": "全天开放",
                    "reservation_required": False,
                    "reference_price": "免费",
                    "external_link": None,
                },
            ),
        ]
