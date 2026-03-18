"""Tests for TicketingService pure-logic methods."""

import pytest
from app.services.travel.ticketing_service import TicketingService
from app.schemas.travel import ActivityItem, DayItinerary, Attraction


class TestNormalizePrice:
    def test_none(self):
        assert TicketingService._normalize_price(None) == "未提供票价"

    def test_empty(self):
        assert TicketingService._normalize_price("") == "未提供票价"

    def test_int(self):
        assert TicketingService._normalize_price(60) == "60元"

    def test_float(self):
        assert TicketingService._normalize_price(45.5) == "45.5元"

    def test_string_with_number(self):
        assert TicketingService._normalize_price("约80元") == "80元"

    def test_string_no_number(self):
        assert TicketingService._normalize_price("免费") == "免费"


class TestInferReservationRequired:
    def test_museum(self):
        assert TicketingService._infer_reservation_required({"name": "故宫博物馆"}) is True

    def test_park(self):
        assert TicketingService._infer_reservation_required({"name": "人民公园"}) is False

    def test_art_gallery(self):
        assert TicketingService._infer_reservation_required({"name": "现代美术馆"}) is True


class TestBuildJumpLink:
    def test_valid(self):
        link = TicketingService._build_jump_link(
            "故宫", {"longitude": 116.397, "latitude": 39.908},
        )
        assert link is not None
        assert "116.397" in link
        assert "39.908" in link

    def test_no_location(self):
        assert TicketingService._build_jump_link("故宫", {}) is None

    def test_no_name(self):
        assert TicketingService._build_jump_link(None, {"longitude": 116, "latitude": 39}) is None


class TestEnrichPois:
    def test_enrich(self):
        svc = TicketingService()
        pois = [
            {"name": "故宫博物馆", "cost": 60, "open_status": {"open_hours": "09:00-17:00"},
             "location": {"longitude": 116.39, "latitude": 39.91}},
        ]
        enriched = svc.enrich_pois(pois)
        assert len(enriched) == 1
        assert "ticketing" in enriched[0]
        assert enriched[0]["ticketing"]["reference_price"] == "60元"
        assert enriched[0]["ticketing"]["reservation_required"] is True


class TestApplyToItinerary:
    def test_apply(self):
        svc = TicketingService()
        day = DayItinerary(
            date="2025-05-01",
            day_title="Day1",
            activities=[
                ActivityItem(time="09:00", title="故宫博物馆", location="北京", duration="3h"),
                ActivityItem(time="14:00", title="午餐", location="北京", duration="1h"),
            ],
        )
        raw = [
            {
                "name": "故宫博物馆",
                "ticketing": {
                    "opening_hours": "09:00-17:00",
                    "reservation_required": True,
                    "reference_price": "60元",
                    "external_link": "https://example.com",
                },
            },
        ]
        svc.apply_to_itinerary([day], raw)
        assert day.activities[0].opening_hours == "09:00-17:00"
        assert day.activities[0].reservation_required is True
        assert day.activities[1].opening_hours is None


class TestMatchTicketing:
    def test_exact_match(self):
        result = TicketingService._match_ticketing(
            "故宫博物馆", {"故宫博物馆": {"price": "60"}},
        )
        assert result["price"] == "60"

    def test_partial_match(self):
        result = TicketingService._match_ticketing(
            "故宫博物馆游览", {"故宫博物馆": {"price": "60"}},
        )
        assert result["price"] == "60"

    def test_no_match(self):
        result = TicketingService._match_ticketing(
            "颐和园", {"故宫博物馆": {"price": "60"}},
        )
        assert result == {}
