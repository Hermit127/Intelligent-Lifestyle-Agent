"""
Unified mode policy service shared across travel and dining.
"""
from __future__ import annotations

from typing import Any, Dict

from app.constants.modes import UnifiedMode, normalize_mode


class ModePolicyService:
    """Provide centralized mode weight policies for all domains."""

    _BASE_POLICY: Dict[str, Dict[str, Any]] = {
        UnifiedMode.CONSERVATIVE.value: {
            "safety_multiplier": 1.25,
            "history_multiplier": 1.2,
            "novelty_multiplier": 0.7,
            "diversity_multiplier": 0.9,
            "route_complexity_tolerance": 0.75,
            "uncertainty_tolerance": 0.7,
            "alternative_count": 1,
            "dining_score_weights": {
                "taste_score": 0.16,
                "health_score": 0.3,
                "calorie_fit_score": 0.16,
                "budget_fit_score": 0.1,
                "diversity_score": 0.08,
                "novelty_score": 0.06,
                "safety_score": 0.14,
            },
            "travel_score_weights": {
                "constraint_satisfaction": 0.34,
                "route_efficiency": 0.22,
                "weather_adaptability": 0.16,
                "budget_fit": 0.12,
                "preference_match": 0.1,
                "rest_balance": 0.06,
            },
        },
        UnifiedMode.STANDARD.value: {
            "safety_multiplier": 1.0,
            "history_multiplier": 1.0,
            "novelty_multiplier": 1.0,
            "diversity_multiplier": 1.0,
            "route_complexity_tolerance": 1.0,
            "uncertainty_tolerance": 1.0,
            "alternative_count": 2,
            "dining_score_weights": {
                "taste_score": 0.18,
                "health_score": 0.28,
                "calorie_fit_score": 0.15,
                "budget_fit_score": 0.1,
                "diversity_score": 0.1,
                "novelty_score": 0.09,
                "safety_score": 0.1,
            },
            "travel_score_weights": {
                "constraint_satisfaction": 0.3,
                "route_efficiency": 0.2,
                "weather_adaptability": 0.15,
                "budget_fit": 0.1,
                "preference_match": 0.15,
                "rest_balance": 0.1,
            },
        },
        UnifiedMode.EXPLORATORY.value: {
            "safety_multiplier": 0.9,
            "history_multiplier": 0.8,
            "novelty_multiplier": 1.3,
            "diversity_multiplier": 1.15,
            "route_complexity_tolerance": 1.2,
            "uncertainty_tolerance": 1.2,
            "alternative_count": 3,
            "dining_score_weights": {
                "taste_score": 0.2,
                "health_score": 0.22,
                "calorie_fit_score": 0.12,
                "budget_fit_score": 0.08,
                "diversity_score": 0.14,
                "novelty_score": 0.14,
                "safety_score": 0.1,
            },
            "travel_score_weights": {
                "constraint_satisfaction": 0.26,
                "route_efficiency": 0.16,
                "weather_adaptability": 0.14,
                "budget_fit": 0.08,
                "preference_match": 0.16,
                "rest_balance": 0.08,
            },
        },
    }

    @classmethod
    def get_policy(cls, *, mode: str | UnifiedMode | None, domain: str) -> Dict[str, Any]:
        normalized = normalize_mode(mode)
        policy = dict(cls._BASE_POLICY[normalized.value])
        policy["mode"] = normalized.value
        policy["domain"] = domain
        return policy
