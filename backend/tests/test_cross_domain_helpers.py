"""Tests for CrossDomainLinkageService helper methods and ConstraintSet derivations."""

import pytest
from app.services.context.weather_context_service import WeatherContext
from app.services.cross_domain.linkage_service import CrossDomainLinkageService
from app.services.travel.constraints import ConstraintSet, HardConstraints, SoftConstraints
from app.schemas.travel import ActivityItem, DayItinerary


class TestBuildHotelPreferences:
    def test_basic(self):
        cs = ConstraintSet()
        prefs = CrossDomainLinkageService._build_hotel_preferences(None, cs)
        assert isinstance(prefs, list)

    def test_with_user_dietary(self):
        ctx = {"profile": {"dietary_preferences": ["素食", "清淡"]}}
        cs = ConstraintSet()
        prefs = CrossDomainLinkageService._build_hotel_preferences(ctx, cs)
        assert "素食" in prefs

    def test_with_budget(self):
        cs = ConstraintSet()
        cs.hard.daily_budget_limit = 500
        prefs = CrossDomainLinkageService._build_hotel_preferences(None, cs)
        assert "性价比" in prefs

    def test_low_pace(self):
        cs = ConstraintSet()
        cs.soft.pace_preference = "low"
        prefs = CrossDomainLinkageService._build_hotel_preferences(None, cs)
        assert "交通便利" in prefs

    def test_medical_needs(self):
        ctx = {"health": {"medical_restrictions": ["高血压"]}}
        cs = ConstraintSet()
        prefs = CrossDomainLinkageService._build_hotel_preferences(ctx, cs)
        assert "安静" in prefs

    def test_dedupe(self):
        ctx = {"profile": {"dietary_preferences": ["素食", "素食"]}}
        cs = ConstraintSet()
        prefs = CrossDomainLinkageService._build_hotel_preferences(ctx, cs)
        assert prefs.count("素食") == 1


class TestBuildRestaurantKeywords:
    def test_empty(self):
        cs = ConstraintSet()
        kw = CrossDomainLinkageService._build_restaurant_keywords(None, cs, None)
        assert isinstance(kw, list)

    def test_from_profile(self):
        ctx = {"profile": {"dietary_preferences": ["川菜"]}}
        cs = ConstraintSet()
        kw = CrossDomainLinkageService._build_restaurant_keywords(ctx, cs, None)
        assert "川菜" in kw

    def test_from_food_preferences(self):
        cs = ConstraintSet()
        cs.soft.food_preferences = ["火锅"]
        kw = CrossDomainLinkageService._build_restaurant_keywords(None, cs, None)
        assert "火锅" in kw

    def test_health_goals_sugar(self):
        ctx = {"health": {"health_goals": ["控糖"]}}
        cs = ConstraintSet()
        kw = CrossDomainLinkageService._build_restaurant_keywords(ctx, cs, None)
        assert "轻食" in kw

    def test_health_goals_protein(self):
        ctx = {"health": {"health_goals": ["高蛋白"]}}
        cs = ConstraintSet()
        kw = CrossDomainLinkageService._build_restaurant_keywords(ctx, cs, None)
        assert "高蛋白" in kw

    def test_health_goals_low_salt(self):
        ctx = {"health": {"health_goals": ["低盐"]}}
        cs = ConstraintSet()
        kw = CrossDomainLinkageService._build_restaurant_keywords(ctx, cs, None)
        assert "清淡" in kw

    def test_hot_weather(self):
        wc = WeatherContext(is_hot=True)
        cs = ConstraintSet()
        kw = CrossDomainLinkageService._build_restaurant_keywords(None, cs, wc)
        assert "清淡" in kw
        assert "补水" in kw

    def test_cold_weather(self):
        wc = WeatherContext(is_cold=True)
        cs = ConstraintSet()
        kw = CrossDomainLinkageService._build_restaurant_keywords(None, cs, wc)
        assert "汤" in kw
        assert "热食" in kw


class TestDeriveMealBudget:
    def test_no_budget(self):
        cs = ConstraintSet()
        assert CrossDomainLinkageService._derive_meal_budget(cs) is None

    def test_with_budget(self):
        cs = ConstraintSet()
        cs.hard.daily_budget_limit = 500
        result = CrossDomainLinkageService._derive_meal_budget(cs)
        assert result == 150

    def test_minimum_budget(self):
        cs = ConstraintSet()
        cs.hard.daily_budget_limit = 50
        result = CrossDomainLinkageService._derive_meal_budget(cs)
        assert result >= 40


class TestScoreRestaurant:
    def test_basic_score(self):
        restaurant = {"rating_float": 4.5, "distance": 500}
        score = CrossDomainLinkageService._score_restaurant(
            restaurant=restaurant, max_price=None, weather_context=None,
        )
        assert score > 0

    def test_open_bonus(self):
        r1 = {"rating_float": 4.0, "distance": 500, "open_status": {"is_open": True}}
        r2 = {"rating_float": 4.0, "distance": 500}
        s1 = CrossDomainLinkageService._score_restaurant(restaurant=r1, max_price=None, weather_context=None)
        s2 = CrossDomainLinkageService._score_restaurant(restaurant=r2, max_price=None, weather_context=None)
        assert s1 > s2

    def test_within_budget(self):
        r = {"rating_float": 4.0, "distance": 500, "cost_int": 40}
        score = CrossDomainLinkageService._score_restaurant(
            restaurant=r, max_price=80, weather_context=None,
        )
        assert score > 50

    def test_rainy_weather_boost(self):
        wc = WeatherContext(
            is_rainy=True,
            dining_weights={"nearby_restaurant_boost": 1.18},
        )
        r = {"rating_float": 4.0, "distance": 300}
        score = CrossDomainLinkageService._score_restaurant(
            restaurant=r, max_price=None, weather_context=wc,
        )
        assert score > 0


class TestBuildInsertionReason:
    def test_with_distance(self):
        r = {"distance": 500, "business_area": "国贸"}
        reason = CrossDomainLinkageService._build_insertion_reason(
            restaurant=r, weather_context=None, keywords=["川菜"],
        )
        assert "500 米" in reason
        assert "国贸" in reason
        assert "川菜" in reason

    def test_rainy(self):
        wc = WeatherContext(is_rainy=True)
        reason = CrossDomainLinkageService._build_insertion_reason(
            restaurant={}, weather_context=wc, keywords=[],
        )
        assert "雨天" in reason

    def test_no_info(self):
        reason = CrossDomainLinkageService._build_insertion_reason(
            restaurant={}, weather_context=None, keywords=[],
        )
        assert "自动插入" in reason


class TestApplyInsertions:
    def test_apply_to_existing_slot(self):
        day = DayItinerary(
            date="2025-05-01",
            day_title="Day 1",
            activities=[
                ActivityItem(time="12:30", title="午餐：就近用餐", location="市区", duration="1h"),
            ],
        )
        insertions = [
            {
                "date": "2025-05-01",
                "meal_type": "lunch",
                "restaurant_name": "川菜馆",
                "address": "xx路",
                "reason": "好吃",
                "estimated_cost": 50,
            }
        ]
        CrossDomainLinkageService._apply_insertions_to_itinerary([day], insertions)
        assert "川菜馆" in day.activities[0].title

    def test_apply_new_slot(self):
        day = DayItinerary(
            date="2025-05-01",
            day_title="Day 1",
            activities=[
                ActivityItem(time="09:00", title="景点", location="地址", duration="2h"),
            ],
        )
        insertions = [
            {
                "date": "2025-05-01",
                "meal_type": "dinner",
                "restaurant_name": "火锅店",
                "address": "yy路",
                "reason": "推荐",
            }
        ]
        CrossDomainLinkageService._apply_insertions_to_itinerary([day], insertions)
        titles = [a.title for a in day.activities]
        assert any("火锅店" in t for t in titles)


class TestBuildBalanceNotes:
    def test_basic_notes(self):
        cs = ConstraintSet()
        notes = CrossDomainLinkageService._build_balance_notes(
            constraint_set=cs,
            user_context=None,
            weather_context=None,
            recommended_area={"area": "国贸"},
            meal_insertions=[],
            hotel_insertions=[],
        )
        assert any("国贸" in n for n in notes)

    def test_with_insertions(self):
        cs = ConstraintSet()
        notes = CrossDomainLinkageService._build_balance_notes(
            constraint_set=cs,
            user_context=None,
            weather_context=None,
            recommended_area={"area": "核心区"},
            meal_insertions=[{"meal_type": "lunch"}, {"meal_type": "dinner"}],
            hotel_insertions=[],
        )
        assert any("插入" in n for n in notes)

    def test_sugar_control(self):
        cs = ConstraintSet()
        notes = CrossDomainLinkageService._build_balance_notes(
            constraint_set=cs,
            user_context={"health": {"health_goals": ["控糖"]}},
            weather_context=None,
            recommended_area={"area": "x"},
            meal_insertions=[],
            hotel_insertions=[],
        )
        assert any("轻食" in n for n in notes)

    def test_protein_goal(self):
        cs = ConstraintSet()
        notes = CrossDomainLinkageService._build_balance_notes(
            constraint_set=cs,
            user_context={"health": {"health_goals": ["高蛋白"]}},
            weather_context=None,
            recommended_area={"area": "x"},
            meal_insertions=[],
            hotel_insertions=[],
        )
        assert any("蛋白" in n for n in notes)

    def test_rainy_notes(self):
        cs = ConstraintSet()
        wc = WeatherContext(is_rainy=True)
        notes = CrossDomainLinkageService._build_balance_notes(
            constraint_set=cs,
            user_context=None,
            weather_context=wc,
            recommended_area={"area": "x"},
            meal_insertions=[],
            hotel_insertions=[],
        )
        assert any("雨天" in n for n in notes)

    def test_budget_notes(self):
        cs = ConstraintSet()
        cs.hard.daily_budget_limit = 500
        notes = CrossDomainLinkageService._build_balance_notes(
            constraint_set=cs,
            user_context=None,
            weather_context=None,
            recommended_area={"area": "x"},
            meal_insertions=[],
            hotel_insertions=[],
        )
        assert any("预算" in n for n in notes)

    def test_hotel_cycle_notes(self):
        cs = ConstraintSet()
        notes = CrossDomainLinkageService._build_balance_notes(
            constraint_set=cs,
            user_context=None,
            weather_context=None,
            recommended_area={"area": "x"},
            meal_insertions=[],
            hotel_insertions=[{"date": "2025-05-01", "title": "酒店办理入住"}],
        )
        assert any("酒店节点" in n for n in notes)


class TestFindDayAnchor:
    def test_no_coords(self):
        from app.schemas.travel import ActivityItem, DayItinerary
        day = DayItinerary(
            date="2025-05-01",
            day_title="x",
            activities=[ActivityItem(time="09:00", title="A", location="B", duration="1h")],
        )
        assert CrossDomainLinkageService._find_day_anchor(day) is None


class TestRestaurantGuards:
    def test_beverage_only_restaurant_filtered(self):
        assert CrossDomainLinkageService._is_beverage_only_restaurant(
            {"name": "喜茶(国贸店)", "type": "餐饮服务;饮品店"}
        ) is True

    def test_meal_restaurant_not_filtered(self):
        assert CrossDomainLinkageService._is_beverage_only_restaurant(
            {"name": "港式茶餐厅", "type": "餐饮服务;中餐厅"}
        ) is False

    def test_normalize_restaurant_name(self):
        assert CrossDomainLinkageService._normalize_restaurant_name("  东来顺饭庄 ") == "东来顺饭庄"


class TestHotelDayInsertions:
    def test_build_hotel_day_insertions(self):
        itinerary = [
            DayItinerary(
                date="2025-05-01",
                day_title="d1",
                activities=[ActivityItem(time="10:00", title="景点A", location="A", duration="1h")],
            ),
            DayItinerary(
                date="2025-05-02",
                day_title="d2",
                activities=[ActivityItem(time="10:00", title="景点B", location="B", duration="1h")],
            ),
        ]
        insertions = CrossDomainLinkageService._build_hotel_day_insertions(
            itinerary=itinerary,
            recommended_area={"anchor_hotel": "测试酒店", "area": "核心区"},
        )
        assert len(insertions) == 4
        assert any("测试酒店" in item["title"] for item in insertions)

    def test_apply_hotel_insertions(self):
        day = DayItinerary(
            date="2025-05-01",
            day_title="d1",
            activities=[ActivityItem(time="10:00", title="景点A", location="A", duration="1h")],
        )
        CrossDomainLinkageService._apply_hotel_insertions_to_itinerary(
            [day],
            [
                {
                    "date": "2025-05-01",
                    "time": "09:00",
                    "title": "酒店办理入住",
                    "location": "测试酒店",
                }
            ],
        )
        assert any("酒店" in a.title for a in day.activities)


class TestDynamicTimeHelpers:
    def test_infer_day_meal_times(self):
        day = DayItinerary(
            date="2025-05-01",
            day_title="d1",
            activities=[
                ActivityItem(time="10:30", title="景点A", location="A", duration="1h"),
                ActivityItem(time="17:20", title="景点B", location="B", duration="1h"),
            ],
        )
        slots = CrossDomainLinkageService._infer_day_meal_times(day)
        assert slots["breakfast"] >= "07:30"
        assert slots["dinner"] <= "20:30"
