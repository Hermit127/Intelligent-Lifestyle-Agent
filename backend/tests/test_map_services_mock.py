"""Mocked tests for map service initialization and helpers."""

import pytest
from app.services.map_services.hotel_service import HotelRecommendationService
from app.services.map_services.route_service import RoutePlanService
from app.services.map_services.emergency_service import EmergencyServiceRecommendationService
from app.services.map_services.restaurant_service import RestaurantRecommendationService


class TestMapServicesInit:
    def test_hotel_service_init(self):
        svc = HotelRecommendationService()
        assert svc is not None

    def test_route_service_init(self):
        svc = RoutePlanService()
        assert svc is not None

    def test_emergency_service_init(self):
        svc = EmergencyServiceRecommendationService()
        assert svc is not None

    def test_restaurant_service_init(self):
        svc = RestaurantRecommendationService()
        assert svc is not None
