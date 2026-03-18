"""Mocked tests for TravelService and ItineraryScorer entry points."""

import pytest
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.travel.constraints import ConstraintSet
from app.services.travel.itinerary_scorer import ItineraryScorer
from app.services.travel.itinerary_generator import ItineraryGenerator, POICandidate


class TestItineraryScorerIntegration:
    """End-to-end test generating candidates then scoring them."""

    def test_generate_and_score(self):
        gen = ItineraryGenerator()
        scorer = ItineraryScorer()
        cs = ConstraintSet()
        cs.hard.destination = "杭州"
        cs.hard.total_days = 2

        pool = gen.build_poi_pool(
            attractions_raw=[
                {"name": "西湖公园", "type": "风景名胜", "rating": "4.8"},
                {"name": "灵隐寺", "type": "寺庙", "rating": "4.6"},
                {"name": "河坊街", "type": "商业步行街", "rating": "4.2"},
                {"name": "浙江博物馆", "type": "博物馆", "rating": "4.5"},
            ],
            constraint_set=cs,
        )
        candidates = gen.generate_candidates(
            destination="杭州",
            start_date=date(2025, 5, 1),
            end_date=date(2025, 5, 2),
            constraint_set=cs,
            poi_pool=pool,
            weather_forecast={"overall_rain_probability": 30},
        )
        result = scorer.score_candidates(
            candidates=candidates,
            constraint_set=cs,
            weather_forecast={"overall_rain_probability": 30},
        )
        assert result["best"] is not None
        assert result["best"]["total_score"] > 0
        assert len(result["all"]) == len(candidates)
