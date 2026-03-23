"""Comprehensive tests for travel pipeline pure-logic components.

Covers TravelConstraintBuilder, ItineraryGenerator, ItineraryScorer, ReplanService.
"""

from datetime import date

from app.services.travel.constraints import (
    ConstraintSet,
    TravelConstraintBuilder,
)
from app.services.travel.itinerary_generator import (
    ItineraryGenerator,
    POICandidate,
    TravelPlanCandidate,
)
from app.services.travel.itinerary_scorer import ItineraryScorer
from app.services.travel.replan_service import ReplanService


def _poi(name="景点", tags=None, indoor=0.1, cost=0.0, **kwargs):
    return POICandidate(
        name=name,
        tags=tags or ["outdoor"],
        indoor_score=indoor,
        cost_value=cost,
        **kwargs,
    )


# ═══════════════════════════════════════════════════════════════════════
# TravelConstraintBuilder
# ═══════════════════════════════════════════════════════════════════════

class TestTravelConstraintBuilder:
    def test_basic_build(self):
        cs = TravelConstraintBuilder.build(
            destination="北京",
            days=3,
            start_date=date(2025, 5, 1),
            end_date=date(2025, 5, 3),
        )
        assert cs.hard.destination == "北京"
        assert cs.hard.total_days == 3
        assert cs.hard.start_date == date(2025, 5, 1)

    def test_derive_days_from_dates(self):
        cs = TravelConstraintBuilder.build(
            destination="上海",
            start_date=date(2025, 5, 1),
            end_date=date(2025, 5, 5),
        )
        assert cs.hard.total_days == 5

    def test_default_days_when_missing(self):
        cs = TravelConstraintBuilder.build(destination="杭州")
        assert cs.hard.total_days == 2
        assert "默认按 2 天" in cs.assumption_notes[0]

    def test_extract_origin(self):
        cs = TravelConstraintBuilder.build(
            destination="北京", text_input="从上海出发去北京玩三天"
        )
        assert cs.hard.origin == "上海"

    def test_extract_traveler_groups(self):
        cs = TravelConstraintBuilder.build(
            destination="北京", text_input="带孩子和老人出游"
        )
        assert "family" in cs.hard.traveler_groups
        assert "elderly" in cs.hard.traveler_groups

    def test_extract_pace_high(self):
        cs = TravelConstraintBuilder.build(
            destination="北京", text_input="特种兵式暴走旅游"
        )
        assert cs.soft.pace_preference == "high"

    def test_extract_pace_low(self):
        cs = TravelConstraintBuilder.build(
            destination="杭州", text_input="想轻松休闲地玩"
        )
        assert cs.soft.pace_preference == "low"

    def test_extract_accessibility(self):
        cs = TravelConstraintBuilder.build(
            destination="北京", text_input="我膝盖不好不想太累"
        )
        assert "limited_walking" in cs.hard.accessibility_needs

    def test_extract_daily_budget(self):
        cs = TravelConstraintBuilder.build(
            destination="北京", days=3, text_input="每天预算不超过500元"
        )
        assert cs.hard.daily_budget_limit == 500

    def test_extract_total_budget(self):
        cs = TravelConstraintBuilder.build(
            destination="北京", days=3, text_input="总预算控制在3000元"
        )
        assert cs.hard.daily_budget_limit == 1000

    def test_extract_must_visit(self):
        cs = TravelConstraintBuilder.build(
            destination="北京", text_input="必去故宫、天坛"
        )
        assert "故宫" in cs.hard.must_visit_pois
        assert "天坛" in cs.hard.must_visit_pois

    def test_extract_natural_language_poi_and_food(self):
        text = "我想去北京玩两天。我要爬长城，还要吃北京烤鸭和老北京涮羊肉。我预算3000块钱，别弄太贵了"
        cs = TravelConstraintBuilder.build(destination="北京", text_input=text, days=2)
        assert any("长城" in poi for poi in cs.hard.must_visit_pois)
        assert any("烤鸭" in item for item in cs.soft.food_preferences)
        assert any("涮羊肉" in item for item in cs.soft.food_preferences)

    def test_extract_soft_food(self):
        cs = TravelConstraintBuilder.build(
            destination="成都", text_input="想去吃火锅和小吃"
        )
        assert "fire锅" in cs.soft.food_preferences or len(cs.soft.food_preferences) > 0

    def test_extract_soft_shopping(self):
        cs = TravelConstraintBuilder.build(
            destination="上海", text_input="想逛街购物"
        )
        assert cs.soft.shopping_preference == "high"

    def test_extract_soft_photography(self):
        cs = TravelConstraintBuilder.build(
            destination="厦门", text_input="去拍照打卡"
        )
        assert cs.soft.photography_preference == "high"

    def test_extract_soft_nightlife(self):
        cs = TravelConstraintBuilder.build(
            destination="长沙", text_input="想体验夜生活"
        )
        assert cs.soft.nightlife_preference == "high"

    def test_merge_preferences(self):
        cs = TravelConstraintBuilder.build(
            destination="北京",
            preferences=["亲子游", "轻松", "购物", "拍照打卡", "夜景"],
        )
        assert "family" in cs.hard.traveler_groups
        assert cs.soft.pace_preference == "low"
        assert cs.soft.shopping_preference == "high"
        assert cs.soft.photography_preference == "high"
        assert cs.soft.nightlife_preference == "high"

    def test_merge_user_context(self):
        cs = TravelConstraintBuilder.build(
            destination="北京",
            user_context={
                "resolved_constraints": [
                    {"namespace": "budget_preference", "key": "budget", "value": "low budget"},
                    {"namespace": "trip_constraint", "key": "少走路", "value": "少走路"},
                ],
            },
        )
        assert cs.hard.daily_budget_limit == 300
        assert "limited_walking" in cs.hard.accessibility_needs

    def test_structured_constraints(self):
        cs = TravelConstraintBuilder.build(
            destination="北京",
            structured_constraints={
                "hard": {"must_visit_pois": ["天安门"]},
                "soft": {"pace_preference": "low"},
            },
        )
        assert "天安门" in cs.hard.must_visit_pois
        assert cs.soft.pace_preference == "low"


# ═══════════════════════════════════════════════════════════════════════
# ItineraryGenerator
# ═══════════════════════════════════════════════════════════════════════

class TestItineraryGenerator:
    def setup_method(self):
        self.gen = ItineraryGenerator()

    def test_build_poi_pool_basic(self):
        raw = [
            {"name": "故宫博物院", "type": "博物馆", "rating": "4.8", "cost": 60},
            {"name": "西湖公园", "type": "风景名胜", "rating": "4.5"},
        ]
        cs = ConstraintSet()
        pool = self.gen.build_poi_pool(attractions_raw=raw, constraint_set=cs)
        assert len(pool) == 2
        palace = next(p for p in pool if "故宫" in p.name)
        assert "indoor" in palace.tags
        assert palace.indoor_score > 0.5

    def test_build_poi_pool_empty_gets_fallback(self):
        cs = ConstraintSet()
        cs.hard.destination = "测试城市"
        pool = self.gen.build_poi_pool(attractions_raw=[], constraint_set=cs)
        assert len(pool) >= 2

    def test_build_poi_pool_skips_invalid(self):
        raw = [None, {}, {"name": ""}, {"name": "valid", "type": "公园"}]
        cs = ConstraintSet()
        pool = self.gen.build_poi_pool(attractions_raw=raw, constraint_set=cs)
        assert len(pool) == 1

    def test_infer_tags(self):
        tags = self.gen._infer_tags({"name": "科技馆", "type": "博物馆"})
        assert "indoor" in tags

        tags2 = self.gen._infer_tags({"name": "西湖公园", "type": "风景"})
        assert "outdoor" in tags2

        tags3 = self.gen._infer_tags({"name": "商场步行街", "type": "商业"})
        assert "shopping" in tags3

        tags4 = self.gen._infer_tags({"name": "夜景观景台", "type": ""})
        assert "nightlife" in tags4

    def test_infer_indoor_score(self):
        assert self.gen._infer_indoor_score({}, ["indoor"]) == 1.0
        assert self.gen._infer_indoor_score({}, ["indoor", "outdoor"]) == 0.7
        assert self.gen._infer_indoor_score({}, ["outdoor"]) == 0.1
        assert self.gen._infer_indoor_score(
            {"ticketing": {"opening_hours": "09:00-17:00"}}, []
        ) == 0.4

    def test_parse_cost(self):
        assert self.gen._parse_cost(None) == 0.0
        assert self.gen._parse_cost(60) == 60.0
        assert self.gen._parse_cost("约80元") == 80.0
        assert self.gen._parse_cost("免费") == 0.0

    def test_format_minutes(self):
        assert self.gen._format_minutes(60) == "1小时"
        assert self.gen._format_minutes(90) == "1.5小时"
        assert self.gen._format_minutes(120) == "2小时"

    def test_generate_candidates_produces_strategies(self):
        pool = [
            _poi("博物馆", ["indoor", "elderly"], indoor=1.0),
            _poi("公园", ["outdoor", "photo"], indoor=0.1),
            _poi("商场", ["indoor", "shopping"], indoor=0.8),
        ]
        cs = ConstraintSet()
        cs.hard.destination = "北京"
        cs.hard.total_days = 2
        candidates = self.gen.generate_candidates(
            destination="北京",
            start_date=date(2025, 5, 1),
            end_date=date(2025, 5, 2),
            constraint_set=cs,
            poi_pool=pool,
            weather_forecast=None,
        )
        strategies = {c.strategy for c in candidates}
        assert "balanced" in strategies
        assert "relaxed" in strategies
        assert "budget" in strategies
        assert "weather_safe" in strategies

    def test_generate_candidates_without_weather_alternate(self):
        pool = [_poi("A"), _poi("B")]
        cs = ConstraintSet()
        cs.hard.destination = "杭州"
        candidates = self.gen.generate_candidates(
            destination="杭州",
            start_date=date(2025, 5, 1),
            end_date=date(2025, 5, 1),
            constraint_set=cs,
            poi_pool=pool,
            weather_forecast=None,
            include_weather_alternate=False,
        )
        assert not any(c.strategy == "weather_safe" for c in candidates)

    def test_must_visit_pois_locked(self):
        pool = [
            _poi("故宫", ["indoor"]),
            _poi("普通公园A", ["outdoor"]),
            _poi("普通公园B", ["outdoor"]),
        ]
        cs = ConstraintSet()
        cs.hard.destination = "北京"
        cs.hard.must_visit_pois = ["故宫"]
        candidates = self.gen.generate_candidates(
            destination="北京",
            start_date=date(2025, 5, 1),
            end_date=date(2025, 5, 1),
            constraint_set=cs,
            poi_pool=pool,
            weather_forecast=None,
        )
        for c in candidates:
            assert any("故宫" in poi.name for poi in c.selected_pois)

    def test_candidate_has_lunch_slot(self):
        pool = [_poi("A"), _poi("B")]
        cs = ConstraintSet()
        cs.hard.destination = "测试"
        candidates = self.gen.generate_candidates(
            destination="测试",
            start_date=date(2025, 5, 1),
            end_date=date(2025, 5, 1),
            constraint_set=cs,
            poi_pool=pool,
            weather_forecast=None,
        )
        for c in candidates:
            assert c.meal_slots >= 1

    def test_relaxed_has_rest_slots(self):
        pool = [_poi("A"), _poi("B")]
        cs = ConstraintSet()
        cs.hard.destination = "测试"
        candidates = self.gen.generate_candidates(
            destination="测试",
            start_date=date(2025, 5, 1),
            end_date=date(2025, 5, 1),
            constraint_set=cs,
            poi_pool=pool,
            weather_forecast=None,
        )
        relaxed = next(c for c in candidates if c.strategy == "relaxed")
        assert relaxed.rest_slots >= 1

    def test_greedy_tsp_small(self):
        pois = [_poi("A"), _poi("B")]
        result = self.gen._greedy_tsp_order(pois)
        assert len(result) == 2

    def test_greedy_tsp_larger(self):
        pois = [
            _poi("A", location={"longitude": 116.0, "latitude": 39.0}),
            _poi("B", location={"longitude": 116.1, "latitude": 39.1}),
            _poi("C", location={"longitude": 116.2, "latitude": 39.2}),
            _poi("D", location={"longitude": 116.3, "latitude": 39.3}),
        ]
        result = self.gen._greedy_tsp_order(pois)
        assert len(result) == 4

    def test_haversine_km(self):
        d = self.gen._haversine_km(39.908, 116.397, 39.918, 116.407)
        assert 0.5 < d < 3.0

    def test_collect_hard_conflicts_missing_poi(self):
        cs = ConstraintSet()
        cs.hard.must_visit_pois = ["故宫"]
        pois = [_poi("颐和园")]
        conflicts = self.gen._collect_hard_conflicts(pois, cs)
        assert any("故宫" in c for c in conflicts)

    def test_collect_hard_conflicts_budget_exceeded(self):
        cs = ConstraintSet()
        cs.hard.daily_budget_limit = 100
        cs.hard.total_days = 1
        pois = [_poi("A", cost=200)]
        conflicts = self.gen._collect_hard_conflicts(pois, cs)
        assert any("超出" in c for c in conflicts)

    def test_pick_pois_respects_daily_budget_limit(self):
        cs = ConstraintSet()
        cs.hard.destination = "测试"
        cs.hard.daily_budget_limit = 120
        cs.hard.total_days = 1
        pool = [
            _poi("高价景点", ["outdoor"], cost=500),
            _poi("平价景点A", ["outdoor"], cost=60),
            _poi("平价景点B", ["outdoor"], cost=40),
            _poi("平价景点C", ["indoor"], cost=20),
        ]

        candidates = self.gen.generate_candidates(
            destination="测试",
            start_date=date(2025, 5, 1),
            end_date=date(2025, 5, 1),
            constraint_set=cs,
            poi_pool=pool,
            weather_forecast=None,
        )

        for c in candidates:
            assert all(poi.name != "高价景点" for poi in c.selected_pois)

    def test_pick_pois_enforces_preference_coverage(self):
        cs = ConstraintSet()
        cs.hard.destination = "测试"
        cs.soft.shopping_preference = "high"
        pool = [
            _poi("自然公园", ["outdoor"], cost=20),
            _poi("城市商场", ["shopping", "indoor"], indoor=0.9, shopping_friendly=True, cost=50),
            _poi("历史街区", ["outdoor"], cost=30),
        ]

        candidates = self.gen.generate_candidates(
            destination="测试",
            start_date=date(2025, 5, 1),
            end_date=date(2025, 5, 1),
            constraint_set=cs,
            poi_pool=pool,
            weather_forecast=None,
        )

        for c in candidates:
            assert any(poi.shopping_friendly for poi in c.selected_pois)

    def test_weather_forecast_lookup(self):
        forecast = {
            "forecast_days": [
                {"date": "2025-05-01", "weather_type": "晴", "temperature_range": "20-28"},
            ],
        }
        text = self.gen._lookup_weather_text(forecast, date(2025, 5, 1))
        assert "晴" in text

        text2 = self.gen._lookup_weather_text(forecast, date(2025, 5, 2))
        assert isinstance(text2, str)

        text3 = self.gen._lookup_weather_text(None, date(2025, 5, 1))
        assert text3 == "天气待确认"


# ═══════════════════════════════════════════════════════════════════════
# ItineraryScorer
# ═══════════════════════════════════════════════════════════════════════

class TestItineraryScorer:
    def setup_method(self):
        self.scorer = ItineraryScorer()

    def _make_candidate(self, strategy="balanced", weather_mode="sunny", **kwargs):
        from app.schemas.travel import ActivityItem, DayItinerary
        day = DayItinerary(
            date="2025-05-01",
            day_title="Day 1",
            activities=[
                ActivityItem(time="09:30", title="景点A", location="地址", duration="2h"),
                ActivityItem(time="12:30", title="午餐：餐厅", location="地址", duration="1h"),
                ActivityItem(time="15:30", title="休息/自由活动", location="酒店", duration="1h"),
            ],
        )
        defaults = dict(
            candidate_id=f"{strategy}-{weather_mode}",
            label=strategy,
            strategy=strategy,
            weather_mode=weather_mode,
            itinerary=[day],
            selected_pois=[_poi("景点A")],
            total_estimated_cost=200,
            daily_estimated_costs=[200],
            route_distance_hint_km=5.0,
            outdoor_activity_ratio=0.5,
            rest_slots=1,
            meal_slots=1,
        )
        defaults.update(kwargs)
        return TravelPlanCandidate(**defaults)

    def test_score_basic(self):
        cs = ConstraintSet()
        candidates = [self._make_candidate()]
        result = self.scorer.score_candidates(
            candidates=candidates, constraint_set=cs,
            weather_forecast=None,
        )
        assert result["best"] is not None
        assert result["best"]["total_score"] > 0

    def test_rejected_with_conflicts(self):
        cs = ConstraintSet()
        c = self._make_candidate(hard_conflicts=["缺少必去点"])
        result = self.scorer.score_candidates(
            candidates=[c], constraint_set=cs,
            weather_forecast=None,
        )
        assert result["rejected"][0]["status"] == "rejected"

    def test_multiple_candidates_ranked(self):
        cs = ConstraintSet()
        cs.soft.pace_preference = "low"
        candidates = [
            self._make_candidate("balanced"),
            self._make_candidate("relaxed"),
        ]
        result = self.scorer.score_candidates(
            candidates=candidates, constraint_set=cs,
            weather_forecast=None,
        )
        assert len(result["accepted"]) == 2
        assert result["best"]["total_score"] >= result["secondary"]["total_score"]

    def test_constraint_satisfaction_missing_poi(self):
        cs = ConstraintSet()
        cs.hard.must_visit_pois = ["故宫"]
        c = self._make_candidate()
        score = self.scorer._score_constraint_satisfaction(c, cs)
        assert score < 100

    def test_constraint_satisfaction_family(self):
        cs = ConstraintSet()
        cs.hard.traveler_groups = ["family"]
        c = self._make_candidate(selected_pois=[_poi("A", family_friendly=False)])
        score = self.scorer._score_constraint_satisfaction(c, cs)
        assert score < 100

    def test_weather_score_rainy_candidate(self):
        c = self._make_candidate("weather_safe", "rainy", outdoor_activity_ratio=0.1)
        forecast = {"overall_rain_probability": 70}
        score = self.scorer._score_weather(c, forecast, None)
        assert score > 60

    def test_weather_score_no_forecast(self):
        c = self._make_candidate()
        score = self.scorer._score_weather(c, None, None)
        assert score == 70.0

    def test_budget_score_within(self):
        cs = ConstraintSet()
        cs.hard.daily_budget_limit = 500
        c = self._make_candidate(daily_estimated_costs=[300])
        score = self.scorer._score_budget(c, cs)
        assert score == 100.0

    def test_budget_score_over(self):
        cs = ConstraintSet()
        cs.hard.daily_budget_limit = 100
        c = self._make_candidate(daily_estimated_costs=[200])
        score = self.scorer._score_budget(c, cs)
        assert score < 100

    def test_budget_no_limit(self):
        cs = ConstraintSet()
        c = self._make_candidate(total_estimated_cost=200)
        score = self.scorer._score_budget(c, cs)
        assert score == 75.0

    def test_preference_match_food(self):
        cs = ConstraintSet()
        cs.soft.food_preferences = ["美食"]
        c = self._make_candidate(selected_pois=[_poi("美食街", food_friendly=True)])
        score = self.scorer._score_preference_match(c, cs)
        assert score > 60

    def test_preference_match_shopping(self):
        cs = ConstraintSet()
        cs.soft.shopping_preference = "high"
        c = self._make_candidate(selected_pois=[_poi("商场", shopping_friendly=True)])
        score = self.scorer._score_preference_match(c, cs)
        assert score > 60

    def test_rest_balance(self):
        cs = ConstraintSet()
        c = self._make_candidate(meal_slots=1, rest_slots=1)
        score = self.scorer._score_rest_balance(c, cs)
        assert score == 100.0

    def test_rest_balance_no_rest(self):
        cs = ConstraintSet()
        c = self._make_candidate(meal_slots=1, rest_slots=0)
        score = self.scorer._score_rest_balance(c, cs)
        assert score < 100


# ═══════════════════════════════════════════════════════════════════════
# ReplanService
# ═══════════════════════════════════════════════════════════════════════

class TestReplanService:
    def setup_method(self):
        self.rp = ReplanService()

    def test_build_weather_replan_basic(self):
        primary = [
            {"day": 1, "activities": [{"title": "公园", "time": "09:00"}]},
        ]
        alternate = [
            {"day": 1, "activities": [{"title": "博物馆", "time": "09:00"}]},
        ]
        result = self.rp.build_weather_replan(
            primary_plan=primary,
            alternate_weather_plan=alternate,
            weather_forecast=None,
            real_time_weather=None,
        )
        assert "switch_conditions" in result
        assert len(result["weather_impacted_items"]) == 1

    def test_switch_conditions_rain(self):
        forecast = {"overall_rain_probability": 70}
        conditions = self.rp._build_switch_conditions(forecast, None)
        rain = next(c for c in conditions if c["trigger"] == "rain_probability")
        assert rain["triggered"] is True

    def test_switch_conditions_heat(self):
        forecast = {
            "forecast_days": [{"temperature_range": "30/38"}],
        }
        conditions = self.rp._build_switch_conditions(forecast, None)
        heat = next(c for c in conditions if c["trigger"] == "extreme_heat")
        assert heat["triggered"] is True

    def test_switch_conditions_cold(self):
        forecast = {
            "forecast_days": [{"temperature_range": "-5/3"}],
        }
        conditions = self.rp._build_switch_conditions(forecast, None)
        cold = next(c for c in conditions if c["trigger"] == "extreme_cold")
        assert cold["triggered"] is True

    def test_switch_conditions_air_quality(self):
        forecast = {"air_quality": {"aqi": 200}}
        conditions = self.rp._build_switch_conditions(forecast, None)
        aq = next(c for c in conditions if c["trigger"] == "poor_air_quality")
        assert aq["triggered"] is True

    def test_switch_conditions_severe_weather(self):
        forecast = {
            "forecast_days": [{"weather_type": "暴雨"}],
        }
        conditions = self.rp._build_switch_conditions(forecast, None)
        severe = next(c for c in conditions if c["trigger"] == "severe_weather_alert")
        assert severe["triggered"] is True

    def test_severe_weather_real_time(self):
        real_time = {"weather": "台风"}
        result = self.rp._contains_severe_weather(None, real_time)
        assert result is True

    def test_no_severe_weather(self):
        result = self.rp._contains_severe_weather(None, None)
        assert result is False

    def test_compare_plan_diff_no_alternate(self):
        impacted = self.rp._compare_plan_diff(
            [{"activities": [{"title": "A"}]}], []
        )
        assert impacted == []

    def test_compare_plan_diff_same(self):
        plan = [{"activities": [{"title": "A", "time": "09:00"}]}]
        impacted = self.rp._compare_plan_diff(plan, plan)
        assert impacted == []

    def test_compare_plan_diff_different(self):
        primary = [
            {"date": "2025-05-01", "activities": [{"title": "公园", "time": "09:00"}]},
        ]
        alternate = [
            {"date": "2025-05-01", "activities": [{"title": "博物馆", "time": "09:00"}]},
        ]
        impacted = self.rp._compare_plan_diff(primary, alternate)
        assert len(impacted) == 1
        assert impacted[0]["original_item"] == "公园"
        assert impacted[0]["replacement_item"] == "博物馆"

    def test_temperature_bounds_extraction(self):
        forecast = {
            "forecast_days": [
                {"temperature_range": "15/25"},
                {"temperature_range": "10/30"},
            ],
        }
        max_t, min_t = self.rp._extract_temperature_bounds(forecast)
        assert max_t == 30
        assert min_t == 10
