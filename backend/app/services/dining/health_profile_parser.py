"""
Normalize user profile and daily state into structured nutrition constraints.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class NutritionConstraints(BaseModel):
    health_goals: List[str] = Field(default_factory=list)
    medical_restrictions: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    forbidden_items: List[str] = Field(default_factory=list)
    hard_avoid_tags: List[str] = Field(default_factory=list)
    soft_prefer_tags: List[str] = Field(default_factory=list)
    target_calories: Optional[int] = None
    remaining_daily_calories: Optional[int] = None
    meal_budget: Optional[int] = None
    min_protein_g: Optional[float] = None
    max_sodium_mg: Optional[float] = None
    max_sugar_g: Optional[float] = None
    max_fat_g: Optional[float] = None
    notes: List[str] = Field(default_factory=list)


class HealthProfileParser:
    """Translate mixed user profile signals into concrete nutrition constraints."""

    GOAL_ALIASES = {
        "控糖": "blood_sugar_control",
        "糖控": "blood_sugar_control",
        "减脂": "fat_loss",
        "减肥": "fat_loss",
        "增肌": "muscle_gain",
        "低盐": "low_sodium",
        "低嘌呤": "low_purine",
        "高蛋白": "high_protein",
        "控卡": "calorie_control",
    }

    MEDICAL_ALIASES = {
        "糖尿病": "diabetes",
        "高血压": "hypertension",
        "痛风": "gout",
        "高尿酸": "gout",
        "肾病": "kidney_disease",
        "高血脂": "hyperlipidemia",
    }

    @classmethod
    def parse(
        cls,
        *,
        profile: Optional[Dict[str, Any]],
        health: Optional[Dict[str, Any]],
        daily_status: Optional[Dict[str, Any]],
        user_tags: Optional[List[str]],
        preferences: Optional[List[str]],
        meal_budget: Optional[int],
        target_calories: Optional[int],
        resolved_constraints: Optional[List[Dict[str, Any]]] = None,
    ) -> NutritionConstraints:
        profile = profile or {}
        health = health or {}
        daily_status = daily_status or {}
        goals = [
            cls._match_alias(item, cls.GOAL_ALIASES) or str(item)
            for item in (profile.get("health_goals") or [])
        ]
        medical = [
            cls._match_alias(item, cls.MEDICAL_ALIASES) or str(item)
            for item in (profile.get("medical_restrictions") or [])
        ]
        forbidden_items = list(profile.get("forbidden_foods") or [])
        allergies = list(profile.get("allergies") or [])

        for tag in (user_tags or []) + (preferences or []) + (daily_status.get("status_list") or []):
            normalized_goal = cls._match_alias(tag, cls.GOAL_ALIASES)
            if normalized_goal and normalized_goal not in goals:
                goals.append(normalized_goal)
            normalized_medical = cls._match_alias(tag, cls.MEDICAL_ALIASES)
            if normalized_medical and normalized_medical not in medical:
                medical.append(normalized_medical)
            if any(token in tag for token in ["不吃", "禁", "忌口"]):
                forbidden_items.append(tag)

        for item in resolved_constraints or []:
            namespace = str(item.get("namespace") or "")
            value = str(item.get("value") or item.get("key") or "")
            if namespace in {"allergy", "allergen"} and value not in allergies:
                allergies.append(value)
            elif namespace in {"health_goal", "daily_preference", "dietary_goal"}:
                normalized_goal = cls._match_alias(value, cls.GOAL_ALIASES) or value
                if normalized_goal not in goals:
                    goals.append(normalized_goal)
            elif namespace in {"medical_constraint", "medical_restriction"}:
                normalized_medical = cls._match_alias(value, cls.MEDICAL_ALIASES) or value
                if normalized_medical not in medical:
                    medical.append(normalized_medical)
            elif namespace in {"forbidden_food", "food_avoidance", "dietary_forbidden"} and value not in forbidden_items:
                forbidden_items.append(value)

        constraints = NutritionConstraints(
            health_goals=goals,
            medical_restrictions=medical,
            allergies=allergies,
            forbidden_items=forbidden_items,
            target_calories=target_calories or health.get("target_calories"),
            remaining_daily_calories=cls._derive_remaining_calories(health, target_calories),
            meal_budget=meal_budget,
        )
        cls._apply_goal_rules(constraints, daily_status)
        cls._apply_medical_rules(constraints)
        cls._apply_status_rules(constraints, daily_status)
        cls._dedupe(constraints)
        return constraints

    @classmethod
    def _apply_goal_rules(cls, constraints: NutritionConstraints, daily_status: Dict[str, Any]) -> None:
        goals = set(constraints.health_goals)
        if "blood_sugar_control" in goals:
            constraints.hard_avoid_tags.extend(["高糖", "含糖饮料", "甜品"])
            constraints.max_sugar_g = 18
            constraints.notes.append("控糖目标：降低高糖与精制碳水优先级")
        if "fat_loss" in goals:
            constraints.hard_avoid_tags.extend(["高脂", "油炸", "高热量"])
            constraints.max_fat_g = 25
            constraints.soft_prefer_tags.extend(["低脂", "蔬菜"])
        if "muscle_gain" in goals:
            constraints.min_protein_g = max(constraints.min_protein_g or 0, 25)
            constraints.soft_prefer_tags.extend(["高蛋白", "优质蛋白"])
        if "low_sodium" in goals:
            constraints.hard_avoid_tags.extend(["高盐", "重口", "腌制"])
            constraints.max_sodium_mg = 800
        if "low_purine" in goals:
            constraints.hard_avoid_tags.extend(["高嘌呤", "内脏"])
            constraints.notes.append("低嘌呤目标：避免内脏和高嘌呤菜品")
        if "high_protein" in goals:
            constraints.min_protein_g = max(constraints.min_protein_g or 0, 20)
            constraints.soft_prefer_tags.append("高蛋白")
        if "calorie_control" in goals:
            constraints.hard_avoid_tags.append("高热量")
            if constraints.target_calories and not daily_status.get("status_list"):
                constraints.notes.append("控卡目标：优先单菜热量更低的候选")

    @classmethod
    def _apply_medical_rules(cls, constraints: NutritionConstraints) -> None:
        medical = set(constraints.medical_restrictions)
        if "diabetes" in medical:
            constraints.hard_avoid_tags.extend(["高糖", "甜品", "含糖饮料"])
            constraints.max_sugar_g = min(constraints.max_sugar_g or 18, 18)
        if "hypertension" in medical:
            constraints.hard_avoid_tags.extend(["高盐", "腌制"])
            constraints.max_sodium_mg = min(constraints.max_sodium_mg or 700, 700)
        if "gout" in medical:
            constraints.hard_avoid_tags.extend(["高嘌呤", "内脏", "海鲜"])
        if "kidney_disease" in medical:
            constraints.hard_avoid_tags.extend(["高盐", "重口"])
        if "hyperlipidemia" in medical:
            constraints.hard_avoid_tags.extend(["高脂", "油炸"])

    @classmethod
    def _apply_status_rules(cls, constraints: NutritionConstraints, daily_status: Dict[str, Any]) -> None:
        statuses = set(daily_status.get("status_list") or [])
        if "生病" in statuses:
            constraints.soft_prefer_tags.extend(["清淡", "易消化"])
            constraints.hard_avoid_tags.append("辛辣刺激")
        if "训练日" in statuses:
            constraints.min_protein_g = max(constraints.min_protein_g or 0, 30)
            constraints.soft_prefer_tags.extend(["高蛋白", "优质蛋白"])
        if "熬夜" in statuses:
            constraints.hard_avoid_tags.extend(["高糖", "油炸"])
            constraints.soft_prefer_tags.append("清淡")

    @staticmethod
    def _derive_remaining_calories(health: Dict[str, Any], request_target: Optional[int]) -> Optional[int]:
        target = request_target or health.get("target_calories")
        calorie_today = (health or {}).get("calorie_today") or {}
        total = calorie_today.get("total_calories")
        if target is None:
            return None
        if total is None:
            return target
        try:
            return int(target) - int(total)
        except (TypeError, ValueError):
            return target

    @staticmethod
    def _match_alias(raw_value: str, mapping: Dict[str, str]) -> Optional[str]:
        for key, value in mapping.items():
            if key in str(raw_value):
                return value
        return None

    @staticmethod
    def _dedupe(constraints: NutritionConstraints) -> None:
        constraints.health_goals = list(dict.fromkeys(constraints.health_goals))
        constraints.medical_restrictions = list(dict.fromkeys(constraints.medical_restrictions))
        constraints.allergies = list(dict.fromkeys(constraints.allergies))
        constraints.forbidden_items = list(dict.fromkeys(constraints.forbidden_items))
        constraints.hard_avoid_tags = list(dict.fromkeys(constraints.hard_avoid_tags))
        constraints.soft_prefer_tags = list(dict.fromkeys(constraints.soft_prefer_tags))
