from datetime import date

from app.schemas.travel import ActivityItem, DayItinerary
from app.services.travel.constraints import TravelConstraintBuilder
from app.services.travel.itinerary_generator import ItineraryGenerator
from app.services.travel.replan_service import ReplanService
from app.services.travel.ticketing_service import TicketingService
from app.services.validation.planning_validator import PlanningValidator


def _sample_attractions():
    return [
        {
            "id": "poi-1",
            "name": "苏州博物馆",
            "type": "博物馆",
            "address": "东北街204号",
            "location": {"longitude": 120.628, "latitude": 31.324},
            "rating": "4.8",
            "cost": "60",
            "open_status": {"open_hours": "09:00-17:00", "is_open": True},
        },
        {
            "id": "poi-2",
            "name": "拙政园",
            "type": "园林",
            "address": "东北街178号",
            "location": {"longitude": 120.629, "latitude": 31.326},
            "rating": "4.9",
            "cost": "80",
            "open_status": {"open_hours": "07:30-17:30", "is_open": True},
        },
        {
            "id": "poi-3",
            "name": "平江路历史街区",
            "type": "历史街区",
            "address": "平江路",
            "location": {"longitude": 120.634, "latitude": 31.318},
            "rating": "4.7",
            "cost": "0",
            "open_status": {"open_hours": "全天开放", "is_open": True},
        },
        {
            "id": "poi-4",
            "name": "诚品书店",
            "type": "书店",
            "address": "工业园区",
            "location": {"longitude": 120.730, "latitude": 31.299},
            "rating": "4.6",
            "cost": "0",
            "open_status": {"open_hours": "10:00-22:00", "is_open": True},
        },
    ]


def test_constraint_builder_extracts_structured_constraint_set():
    constraint_set = TravelConstraintBuilder.build(
        text_input="从上海出发，带老人和孩子去苏州玩2天，每天预算不超过300元，必去拙政园和苏州博物馆，想拍照吃美食，不想太累",
        destination="苏州",
        days=2,
    )

    assert constraint_set.hard.origin == "上海"
    assert "family" in constraint_set.hard.traveler_groups
    assert "elderly" in constraint_set.hard.traveler_groups
    assert constraint_set.hard.daily_budget_limit == 300
    assert "拙政园" in constraint_set.hard.must_visit_pois
    assert "苏州博物馆" in constraint_set.hard.must_visit_pois
    assert constraint_set.soft.photography_preference == "high"
    assert constraint_set.soft.food_preferences
    assert constraint_set.soft.pace_preference == "low"


def test_constraint_builder_extracts_high_intensity_preference():
    constraint_set = TravelConstraintBuilder.build(
        text_input="想来一趟高强度特种兵一日游，尽量多玩一些景点",
        destination="苏州",
        days=1,
    )

    assert constraint_set.soft.pace_preference == "high"


def test_itinerary_generator_family_and_elderly_plan_includes_rest_and_meals():
    ticketing_service = TicketingService()
    generator = ItineraryGenerator()
    raw = ticketing_service.enrich_pois(_sample_attractions())
    constraint_set = TravelConstraintBuilder.build(
        text_input="带老人和孩子去苏州两天，不想太累",
        destination="苏州",
        days=2,
        preferences=["亲子"],
    )

    poi_pool = generator.build_poi_pool(attractions_raw=raw, constraint_set=constraint_set)
    candidates = generator.generate_candidates(
        destination="苏州",
        start_date=date(2026, 4, 4),
        end_date=date(2026, 4, 5),
        constraint_set=constraint_set,
        poi_pool=poi_pool,
        weather_forecast=None,
    )
    relaxed = next(candidate for candidate in candidates if candidate.strategy == "relaxed")

    assert len(relaxed.itinerary) == 2
    assert relaxed.rest_slots >= 2
    assert relaxed.meal_slots >= 2


def test_itinerary_generator_supports_multi_day_continuous_planning():
    generator = ItineraryGenerator()
    raw = TicketingService().enrich_pois(_sample_attractions())
    constraint_set = TravelConstraintBuilder.build(
        text_input="苏州三天旅行",
        destination="苏州",
        days=3,
    )

    poi_pool = generator.build_poi_pool(attractions_raw=raw, constraint_set=constraint_set)
    candidates = generator.generate_candidates(
        destination="苏州",
        start_date=date(2026, 5, 1),
        end_date=date(2026, 5, 3),
        constraint_set=constraint_set,
        poi_pool=poi_pool,
        weather_forecast=None,
    )

    assert all(len(candidate.itinerary) == 3 for candidate in candidates)


def test_replan_service_marks_rain_switch_and_impacted_items():
    service = ReplanService()
    result = service.build_weather_replan(
        primary_plan=[
            {
                "date": "2026-05-01",
                "activities": [{"time": "09:30", "title": "拙政园"}],
            }
        ],
        alternate_weather_plan=[
            {
                "date": "2026-05-01",
                "activities": [{"time": "09:30", "title": "苏州博物馆"}],
            }
        ],
        weather_forecast={
            "overall_rain_probability": 85,
            "forecast_days": [
                {"date": "2026-05-01", "weather_type": "暴雨", "temperature_range": "18~25℃"}
            ],
        },
        real_time_weather={"weather": "暴雨"},
    )

    rain_condition = next(item for item in result["switch_conditions"] if item["trigger"] == "rain_probability")
    severe_condition = next(item for item in result["switch_conditions"] if item["trigger"] == "severe_weather_alert")
    assert rain_condition["triggered"] is True
    assert severe_condition["triggered"] is True
    assert result["weather_impacted_items"][0]["replacement_item"] == "苏州博物馆"


def test_ticketing_service_enriches_activity_resources():
    ticketing_service = TicketingService()
    raw = ticketing_service.enrich_pois(_sample_attractions())
    itinerary = [
        DayItinerary(
            date="2026-04-04",
            day_title="第1天",
            activities=[ActivityItem(time="09:30", title="苏州博物馆")],
        )
    ]

    ticketing_service.apply_to_itinerary(itinerary, raw)

    activity = itinerary[0].activities[0]
    assert activity.opening_hours == "09:00-17:00"
    assert activity.reference_price == "60元"
    assert activity.reservation_required is True
    assert "uri.amap.com/marker" in activity.external_link


def test_travel_validator_flags_budget_insufficient():
    itinerary = [
        DayItinerary(
            date="2026-04-04",
            day_title="第1天",
            activities=[
                ActivityItem(time="09:30", title="拙政园"),
                ActivityItem(time="12:30", title="午餐：当地特色美食"),
                ActivityItem(time="15:30", title="休息/自由活动"),
            ],
        )
    ]
    validation = PlanningValidator.validate_travel_plan(
        itinerary=itinerary,
        weather_forecast=None,
        route=None,
        current_plan_type="sunny",
        constraint_set={"hard": {"daily_budget_limit": 100}},
        daily_estimated_costs=[220],
    )

    failed = {item["key"]: item["detail"] for item in validation["validation_checks"] if item["status"] == "failed"}
    assert "budget_limit" in failed


def test_travel_validator_flags_must_visit_conflict():
    itinerary = [
        DayItinerary(
            date="2026-04-04",
            day_title="第1天",
            activities=[
                ActivityItem(time="09:30", title="苏州博物馆"),
                ActivityItem(time="12:30", title="午餐：当地特色美食"),
                ActivityItem(time="15:30", title="休息/自由活动"),
            ],
        )
    ]
    validation = PlanningValidator.validate_travel_plan(
        itinerary=itinerary,
        weather_forecast=None,
        route=None,
        current_plan_type="sunny",
        constraint_set={"hard": {"must_visit_pois": ["拙政园"]}},
    )

    failed_keys = {item["key"] for item in validation["validation_checks"] if item["status"] == "failed"}
    assert "must_visit_coverage" in failed_keys


def test_travel_validator_flags_route_timeout():
    itinerary = [
        DayItinerary(
            date="2026-04-04",
            day_title="第1天",
            activities=[
                ActivityItem(time="09:30", title="景点A"),
                ActivityItem(time="12:30", title="午餐：当地特色美食"),
                ActivityItem(time="15:30", title="休息/自由活动"),
            ],
        )
    ]
    validation = PlanningValidator.validate_travel_plan(
        itinerary=itinerary,
        weather_forecast=None,
        route=None,
        current_plan_type="sunny",
        route_distance_hint_km=25,
    )

    failed_keys = {item["key"] for item in validation["validation_checks"] if item["status"] == "failed"}
    assert "route_timeout" in failed_keys
