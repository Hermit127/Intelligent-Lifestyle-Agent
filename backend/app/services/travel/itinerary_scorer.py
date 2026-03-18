"""
Score itinerary candidates against explicit constraints and planning quality.
"""
from __future__ import annotations

from typing import Any, Dict, List

from app.services.context.weather_context_service import WeatherContext
from app.services.policy.mode_policy_service import ModePolicyService
from app.services.travel.constraints import ConstraintSet
from app.services.travel.itinerary_generator import TravelPlanCandidate


class ItineraryScorer:
    """Score candidates and explain ranking / rejection reasons."""

    def score_candidates(
        self,
        *,
        candidates: List[TravelPlanCandidate],
        constraint_set: ConstraintSet,
        weather_forecast: Dict[str, Any] | None,
        weather_context: WeatherContext | None = None,
        mode: str = "standard",
    ) -> Dict[str, Any]:
        policy = ModePolicyService.get_policy(mode=mode, domain="travel")
        score_weights = policy["travel_score_weights"]
        scored_candidates: List[Dict[str, Any]] = []
        for candidate in candidates:
            dimension_scores = self._score_dimensions(
                candidate=candidate,
                constraint_set=constraint_set,
                weather_forecast=weather_forecast,
                weather_context=weather_context,
                policy=policy,
            )
            rejection_reasons = list(candidate.hard_conflicts)
            status = "accepted"
            if candidate.hard_conflicts:
                status = "rejected"
            elif dimension_scores["constraint_satisfaction"] < 60:
                status = "rejected"
                rejection_reasons.append("约束满足度过低")

            total_score = round(
                dimension_scores["constraint_satisfaction"] * score_weights["constraint_satisfaction"]
                + dimension_scores["route_efficiency"] * score_weights["route_efficiency"]
                + dimension_scores["weather_adaptability"] * score_weights["weather_adaptability"]
                + dimension_scores["budget_fit"] * score_weights["budget_fit"]
                + dimension_scores["preference_match"] * score_weights["preference_match"]
                + dimension_scores["rest_balance"] * score_weights["rest_balance"],
                2,
            )

            scored_candidates.append(
                {
                    "candidate": candidate,
                    "status": status,
                    "total_score": total_score,
                    "dimension_scores": dimension_scores,
                    "reasons": rejection_reasons or candidate.notes[:2],
                }
            )

        accepted = sorted(
            [item for item in scored_candidates if item["status"] == "accepted"],
            key=lambda item: item["total_score"],
            reverse=True,
        )
        rejected = sorted(
            [item for item in scored_candidates if item["status"] == "rejected"],
            key=lambda item: item["total_score"],
            reverse=True,
        )

        best = accepted[0] if accepted else (rejected[0] if rejected else None)
        secondary = accepted[1] if len(accepted) > 1 else None
        return {
            "best": best,
            "secondary": secondary,
            "accepted": accepted,
            "rejected": rejected,
            "all": sorted(scored_candidates, key=lambda item: item["total_score"], reverse=True),
        }

    def _score_dimensions(
        self,
        *,
        candidate: TravelPlanCandidate,
        constraint_set: ConstraintSet,
        weather_forecast: Dict[str, Any] | None,
        weather_context: WeatherContext | None,
        policy: Dict[str, Any],
    ) -> Dict[str, float]:
        constraint_satisfaction = self._score_constraint_satisfaction(candidate, constraint_set)
        route_penalty = 4 / max(float(policy.get("route_complexity_tolerance") or 1.0), 0.5)
        if weather_context:
            route_penalty *= weather_context.travel_weights.get("distance_penalty", 1.0)
        route_efficiency = max(20.0, 100 - candidate.route_distance_hint_km * route_penalty)
        weather_adaptability = self._score_weather(candidate, weather_forecast, weather_context)
        budget_fit = self._score_budget(candidate, constraint_set)
        preference_match = self._score_preference_match(candidate, constraint_set)
        rest_balance = self._score_rest_balance(candidate, constraint_set)
        return {
            "constraint_satisfaction": round(constraint_satisfaction, 2),
            "route_efficiency": round(route_efficiency, 2),
            "weather_adaptability": round(weather_adaptability, 2),
            "budget_fit": round(budget_fit, 2),
            "preference_match": round(preference_match, 2),
            "rest_balance": round(rest_balance, 2),
        }

    @staticmethod
    def _score_constraint_satisfaction(
        candidate: TravelPlanCandidate,
        constraint_set: ConstraintSet,
    ) -> float:
        score = 100.0
        must_visit = constraint_set.hard.must_visit_pois
        for required in must_visit:
            if not any(required in poi.name or poi.name in required for poi in candidate.selected_pois):
                score -= 25
        if "family" in constraint_set.hard.traveler_groups and not any(
            poi.family_friendly for poi in candidate.selected_pois
        ):
            score -= 20
        if "elderly" in constraint_set.hard.traveler_groups and not any(
            poi.elderly_friendly for poi in candidate.selected_pois
        ):
            score -= 20
        if "limited_walking" in constraint_set.hard.accessibility_needs and candidate.route_distance_hint_km > 8:
            score -= 20
        if candidate.hard_conflicts:
            score -= len(candidate.hard_conflicts) * 20
        return max(score, 0.0)

    @staticmethod
    def _score_weather(
        candidate: TravelPlanCandidate,
        weather_forecast: Dict[str, Any] | None,
        weather_context: WeatherContext | None,
    ) -> float:
        if not weather_forecast:
            return 70.0
        avg_rain = float(weather_forecast.get("overall_rain_probability") or 0)
        indoor_boost = (weather_context.travel_weights.get("indoor_boost", 1.0) if weather_context else 1.0)
        outdoor_boost = (weather_context.travel_weights.get("outdoor_boost", 1.0) if weather_context else 1.0)
        safety_boost = (weather_context.travel_weights.get("weather_safety_boost", 1.0) if weather_context else 1.0)
        if candidate.weather_mode == "rainy":
            score = 100 - candidate.outdoor_activity_ratio * 70 + avg_rain * 0.15
            return max(55.0, min(100.0, score * indoor_boost * safety_boost))
        score = 100 - avg_rain * 0.8 - candidate.outdoor_activity_ratio * 20
        return max(35.0, min(100.0, score * outdoor_boost))

    @staticmethod
    def _score_budget(candidate: TravelPlanCandidate, constraint_set: ConstraintSet) -> float:
        daily_limit = constraint_set.hard.daily_budget_limit
        if daily_limit is None:
            return 75.0 if candidate.total_estimated_cost <= 400 else 60.0
        if not candidate.daily_estimated_costs:
            return 50.0
        worst_day = max(candidate.daily_estimated_costs)
        if worst_day <= daily_limit:
            return 100.0
        overspend_ratio = worst_day / max(daily_limit, 1)
        return max(0.0, 100 - (overspend_ratio - 1) * 100)

    @staticmethod
    def _score_preference_match(candidate: TravelPlanCandidate, constraint_set: ConstraintSet) -> float:
        score = 60.0
        if constraint_set.soft.food_preferences and any(poi.food_friendly for poi in candidate.selected_pois):
            score += 10
        if constraint_set.soft.shopping_preference == "high" and any(
            poi.shopping_friendly for poi in candidate.selected_pois
        ):
            score += 10
        if constraint_set.soft.photography_preference == "high" and any(
            poi.photo_friendly for poi in candidate.selected_pois
        ):
            score += 10
        if constraint_set.soft.nightlife_preference == "high" and any(
            poi.nightlife_friendly for poi in candidate.selected_pois
        ):
            score += 10
        if constraint_set.soft.pace_preference == "low" and candidate.strategy == "relaxed":
            score += 10
        if constraint_set.soft.pace_preference == "high" and candidate.strategy == "balanced":
            score += 10
        return min(score, 100.0)

    @staticmethod
    def _score_rest_balance(candidate: TravelPlanCandidate, constraint_set: ConstraintSet) -> float:
        day_count = max(len(candidate.itinerary), 1)
        score = 60.0
        if candidate.meal_slots >= day_count:
            score += 20
        if constraint_set.common_sense.preserve_rest_time and candidate.rest_slots >= day_count:
            score += 20
        elif candidate.rest_slots:
            score += 10
        return min(score, 100.0)
