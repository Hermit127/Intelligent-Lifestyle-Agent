"""
Structured travel constraints extracted from free-form requests.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class HardConstraints(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    origin: Optional[str] = None
    destination: Optional[str] = None
    total_days: Optional[int] = None
    traveler_groups: List[str] = Field(default_factory=list)
    accessibility_needs: List[str] = Field(default_factory=list)
    daily_budget_limit: Optional[float] = None
    must_visit_pois: List[str] = Field(default_factory=list)


class SoftConstraints(BaseModel):
    food_preferences: List[str] = Field(default_factory=list)
    pace_preference: Optional[str] = None
    shopping_preference: Optional[str] = None
    photography_preference: Optional[str] = None
    nightlife_preference: Optional[str] = None


class CommonSenseConstraints(BaseModel):
    avoid_backtracking: bool = True
    minimize_intercity_hops: bool = True
    preserve_rest_time: bool = True
    reasonable_meal_times: bool = True
    minimize_long_outdoor_on_bad_weather: bool = True


class ConstraintSet(BaseModel):
    hard: HardConstraints = Field(default_factory=HardConstraints)
    soft: SoftConstraints = Field(default_factory=SoftConstraints)
    common_sense: CommonSenseConstraints = Field(default_factory=CommonSenseConstraints)
    raw_text: Optional[str] = None
    source_preferences: List[str] = Field(default_factory=list)
    extracted_from_text: List[str] = Field(default_factory=list)
    assumption_notes: List[str] = Field(default_factory=list)


class TravelConstraintBuilder:
    """Build a typed constraint set from text, request fields, and user context."""

    _PACE_KEYWORDS = {
        "high": ["高强度", "特种兵", "暴走", "赶景点", "尽量多玩"],
        "low": ["低强度", "慢节奏", "轻松", "休闲", "不累", "少走路", "不想太累"],
    }
    _TRAVELER_KEYWORDS = {
        "family": ["亲子", "孩子", "儿童", "宝宝", "小朋友"],
        "elderly": ["老人", "长辈", "父母", "爷爷", "奶奶"],
        "couple": ["情侣", "约会", "二人世界"],
        "solo": ["一个人", "独自", "单人"],
        "friends": ["朋友", "同学", "闺蜜", "兄弟"],
    }
    _ACCESSIBILITY_KEYWORDS = {
        "wheelchair_access": ["无障碍", "轮椅"],
        "stroller_access": ["婴儿车"],
        "limited_walking": ["少走路", "不要太累", "不想太累", "膝盖", "行动不便"],
    }
    _SOFT_CATEGORY_KEYWORDS = {
        "food_preferences": ["美食", "小吃", "咖啡", "火锅", "餐厅", "甜品", "夜宵"],
        "shopping_preference": ["购物", "买东西", "逛街", "商场", "奥莱", "市集"],
        "photography_preference": ["拍照", "打卡", "摄影", "出片", "网红"],
        "nightlife_preference": ["夜生活", "酒吧", "livehouse", "夜景", "夜游"],
    }

    @classmethod
    def build(
        cls,
        *,
        voice_input: Optional[str] = None,
        text_input: Optional[str] = None,
        destination: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        days: Optional[int] = None,
        preferences: Optional[List[str]] = None,
        structured_constraints: Optional[Dict[str, Any]] = None,
        user_context: Optional[Dict[str, Any]] = None,
    ) -> ConstraintSet:
        raw_text = " ".join(part for part in [voice_input, text_input] if part).strip() or None
        constraint_set = ConstraintSet.model_validate(structured_constraints or {})
        constraint_set.raw_text = raw_text
        constraint_set.source_preferences = list(preferences or [])

        hard = constraint_set.hard
        hard.destination = destination or hard.destination
        hard.start_date = start_date or hard.start_date
        hard.end_date = end_date or hard.end_date
        hard.total_days = days or hard.total_days or cls._derive_days(start_date, end_date)

        if raw_text:
            cls._extract_hard_constraints(raw_text, constraint_set)
            cls._extract_soft_constraints(raw_text, constraint_set)

        cls._merge_preferences(preferences or [], constraint_set)
        cls._merge_user_context(user_context or {}, constraint_set)
        cls._normalize(constraint_set)
        return constraint_set

    @staticmethod
    def _derive_days(start_date: Optional[date], end_date: Optional[date]) -> Optional[int]:
        if start_date and end_date:
            return (end_date - start_date).days + 1
        return None

    @classmethod
    def _extract_hard_constraints(cls, text: str, constraint_set: ConstraintSet) -> None:
        hard = constraint_set.hard
        if not hard.origin:
            origin_match = re.search(r"从([\u4e00-\u9fa5A-Za-z]{2,12})(?:出发|过去|前往)", text)
            if origin_match:
                hard.origin = origin_match.group(1)
                constraint_set.extracted_from_text.append("origin")

        for traveler_group, keywords in cls._TRAVELER_KEYWORDS.items():
            if any(keyword in text for keyword in keywords):
                cls._append_unique(hard.traveler_groups, traveler_group)
                constraint_set.extracted_from_text.append(f"traveler:{traveler_group}")

        for need, keywords in cls._ACCESSIBILITY_KEYWORDS.items():
            if any(keyword in text for keyword in keywords):
                cls._append_unique(hard.accessibility_needs, need)
                constraint_set.extracted_from_text.append(f"accessibility:{need}")

        if hard.daily_budget_limit is None:
            budget_value = cls._extract_daily_budget(text, hard.total_days)
            if budget_value is not None:
                hard.daily_budget_limit = budget_value
                constraint_set.extracted_from_text.append("daily_budget_limit")

        for poi in cls._extract_must_visit_pois(text):
            cls._append_unique(hard.must_visit_pois, poi)
        if hard.must_visit_pois:
            constraint_set.extracted_from_text.append("must_visit_pois")

    @classmethod
    def _extract_soft_constraints(cls, text: str, constraint_set: ConstraintSet) -> None:
        soft = constraint_set.soft
        extracted_foods = cls._extract_food_items(text)
        if extracted_foods:
            for item in extracted_foods:
                cls._append_unique(soft.food_preferences, item)
            constraint_set.extracted_from_text.append("food_preferences")

        for pace, keywords in cls._PACE_KEYWORDS.items():
            if any(keyword in text for keyword in keywords):
                soft.pace_preference = pace
                constraint_set.extracted_from_text.append("pace_preference")
                break

        for field_name, keywords in cls._SOFT_CATEGORY_KEYWORDS.items():
            matched = [keyword for keyword in keywords if keyword in text]
            if not matched:
                continue
            if field_name == "food_preferences":
                for item in matched:
                    cls._append_unique(soft.food_preferences, item)
            else:
                setattr(soft, field_name, "high")
            constraint_set.extracted_from_text.append(field_name)

    @classmethod
    def _merge_preferences(cls, preferences: List[str], constraint_set: ConstraintSet) -> None:
        soft = constraint_set.soft
        hard = constraint_set.hard
        for preference in preferences:
            if any(token in preference for token in ["亲子", "孩子", "儿童"]):
                cls._append_unique(hard.traveler_groups, "family")
            if any(token in preference for token in ["老人", "长辈", "父母"]):
                cls._append_unique(hard.traveler_groups, "elderly")
            if any(token in preference for token in ["无障碍", "轮椅"]):
                cls._append_unique(hard.accessibility_needs, "wheelchair_access")
            if any(token in preference for token in ["少走路", "轻松", "慢节奏"]):
                soft.pace_preference = soft.pace_preference or "low"
            if any(token in preference for token in ["特种兵", "高强度"]):
                soft.pace_preference = "high"
            if any(token in preference for token in ["美食", "小吃", "咖啡"]):
                cls._append_unique(soft.food_preferences, preference)
            if "购物" in preference:
                soft.shopping_preference = "high"
            if any(token in preference for token in ["拍照", "摄影", "打卡"]):
                soft.photography_preference = "high"
            if any(token in preference for token in ["夜生活", "夜景", "酒吧"]):
                soft.nightlife_preference = "high"
            if "必去" in preference:
                for poi in cls._extract_must_visit_pois(preference):
                    cls._append_unique(hard.must_visit_pois, poi)

    @classmethod
    def _merge_user_context(cls, user_context: Dict[str, Any], constraint_set: ConstraintSet) -> None:
        hard = constraint_set.hard
        soft = constraint_set.soft

        for item in user_context.get("resolved_constraints") or []:
            namespace = item.get("namespace")
            key = str(item.get("key") or "")
            value = str(item.get("value") or "")
            if namespace == "travel_preference":
                cls._merge_preferences([value], constraint_set)
            elif namespace == "budget_preference" and "low" in value.lower():
                hard.daily_budget_limit = hard.daily_budget_limit or 300
            elif namespace == "trip_constraint" and ("walk" in key.lower() or "路" in key):
                cls._append_unique(hard.accessibility_needs, "limited_walking")
                soft.pace_preference = soft.pace_preference or "low"
            elif namespace == "daily_preference" and ("rain" in value.lower() or "下雨" in value):
                constraint_set.common_sense.minimize_long_outdoor_on_bad_weather = True

        daily_status = user_context.get("daily_status") or {}
        special_needs = daily_status.get("special_needs") or ""
        if isinstance(special_needs, str) and special_needs:
            if "轮椅" in special_needs:
                cls._append_unique(hard.accessibility_needs, "wheelchair_access")
            if "婴儿车" in special_needs:
                cls._append_unique(hard.accessibility_needs, "stroller_access")

    @classmethod
    def _normalize(cls, constraint_set: ConstraintSet) -> None:
        hard = constraint_set.hard
        if not hard.total_days:
            hard.total_days = cls._derive_days(hard.start_date, hard.end_date)
        if not hard.total_days:
            constraint_set.assumption_notes.append("未明确总天数，默认按 2 天规划")
            hard.total_days = 2
        if not hard.destination:
            constraint_set.assumption_notes.append("未明确目的地，需由上游流程补充")

    @staticmethod
    def _extract_daily_budget(text: str, days: Optional[int]) -> Optional[float]:
        daily_patterns = [
            r"(?:每天|日均|每日|人均每天|一天)(?:预算)?(?:不超过|控制在|约|在)?\s*(\d{2,5})\s*元",
            r"(?:预算)(?:不超过|控制在|约|在)?\s*(\d{2,5})\s*元(?:/天|每天)",
        ]
        for pattern in daily_patterns:
            match = re.search(pattern, text)
            if match:
                return float(match.group(1))

        total_match = re.search(r"(?:总预算|预算总共|人均预算)(?:不超过|控制在|约|在)?\s*(\d{2,6})\s*元", text)
        if total_match and days:
            return round(float(total_match.group(1)) / max(days, 1), 2)
        return None

    @staticmethod
    def _extract_must_visit_pois(text: str) -> List[str]:
        poi_names: List[str] = []
        patterns = [
            r"(?:必去|必须去|一定要去|想去|一定打卡)([^。；;\n]+)",
            r"(?:包含|安排上)([^。；;\n]+)",
            r"(?:要|想|打算)?(?:去|爬|逛|看|游览|参观|打卡)([^。；;\n，,]+)",
        ]
        stop_words = {"一下", "一下子", "一下吧", "那里", "那边", "景点", "地方"}
        food_tokens = ["烤鸭", "火锅", "涮羊肉", "小吃", "餐厅", "美食", "咖啡", "甜品", "奶茶"]
        for pattern in patterns:
            for raw_segment in re.findall(pattern, text):
                segment = raw_segment
                for token in ["，", ",", "和", "及", "还有", "再去", "顺便"]:
                    segment = segment.replace(token, "、")
                for candidate in segment.split("、"):
                    cleaned = candidate.strip(" ：:。；;，,")
                    if len(cleaned) < 2 or cleaned in stop_words:
                        continue
                    if any(prefix in cleaned for prefix in ["预算", "行程", "酒店", "住宿"]):
                        continue
                    if any(token in cleaned for token in food_tokens):
                        continue
                    poi_names.append(cleaned)
        deduped: List[str] = []
        for poi in poi_names:
            if poi not in deduped:
                deduped.append(poi)
        return deduped[:6]

    @staticmethod
    def _extract_food_items(text: str) -> List[str]:
        food_items: List[str] = []
        patterns = [
            r"(?:想吃|要吃|还要吃|吃|安排吃|品尝|尝尝)([^。；;\n]+)",
            r"(?:美食包括|想吃的有)([^。；;\n]+)",
        ]
        stop_words = {"饭", "美食", "东西", "当地特色", "特色", "餐", "午餐", "晚餐"}
        for pattern in patterns:
            for raw_segment in re.findall(pattern, text):
                segment = raw_segment
                for token in ["，", ",", "和", "及", "还有", "再来", "再吃", "以及"]:
                    segment = segment.replace(token, "、")
                for candidate in segment.split("、"):
                    cleaned = candidate.strip(" ：:。；;，,")
                    cleaned = re.sub(r"^(一份|一顿|点|来份|来点)", "", cleaned)
                    if len(cleaned) < 2 or cleaned in stop_words:
                        continue
                    if any(prefix in cleaned for prefix in ["预算", "行程", "酒店", "住宿", "门票"]):
                        continue
                    food_items.append(cleaned)
        deduped: List[str] = []
        for item in food_items:
            if item not in deduped:
                deduped.append(item)
        return deduped[:6]

    @staticmethod
    def _append_unique(target: List[str], value: str) -> None:
        if value and value not in target:
            target.append(value)
