import asyncio

from app.schemas.map_services import DiningIntent
from app.schemas.map_services import EmergencyService, Location
from app.schemas.map_services import EmergencyScenario, EmergencyServiceRequest
from app.services.map_services.emergency_service import EmergencyServiceRecommendationService
from app.services.map_services.restaurant_service import RestaurantRecommendationService
from app.services.travel.amap_service import AMapService


def test_restaurant_hard_filter_hotpot_excludes_milktea():
    service = RestaurantRecommendationService()
    intent = DiningIntent(
        cuisine_type="火锅",
        core_terms=["火锅"],
        exclude_terms=["奶茶", "饮品", "甜品"],
    )

    restaurants = [
        {
            "id": "1",
            "name": "重庆老火锅",
            "type": "餐饮服务;火锅",
            "address": "测试路1号",
            "business_area": "商圈A",
            "distance": 800,
        },
        {
            "id": "2",
            "name": "超大杯奶茶",
            "type": "餐饮服务;饮品店",
            "address": "测试路2号",
            "business_area": "商圈B",
            "distance": 500,
        },
    ]

    filtered, stats = service._apply_hard_filters(
        restaurants=restaurants,
        intent=intent,
        strict_filtering=True,
    )

    assert len(filtered) == 1
    assert filtered[0]["id"] == "1"
    assert stats["after_count"] == 1
    assert stats["filtered_reasons"]["exclude_term_hit"] >= 1


def test_emergency_filter_dedup_and_require_open():
    service = EmergencyServiceRecommendationService()
    services = [
        {
            "id": "h1",
            "service_type": "hospital",
            "distance": 2000,
            "open_status": {"is_open": True},
        },
        {
            "id": "h1",
            "service_type": "hospital",
            "distance": 1200,
            "open_status": {"is_open": True},
        },
        {
            "id": "h2",
            "service_type": "hospital",
            "distance": 900,
            "open_status": {"is_open": False},
        },
        {
            "id": "c1",
            "service_type": "convenience_store",
            "distance": 300,
            "open_status": {"is_open": True},
        },
    ]

    filtered, stats = service._filter_and_deduplicate_services(
        services=services,
        allowed_types={"hospital"},
        require_open=True,
        strict_filtering=True,
    )

    assert len(filtered) == 1
    assert filtered[0]["id"] == "h1"
    assert filtered[0]["distance"] == 1200
    assert stats["filtered_reasons"]["closed_or_unknown"] >= 1
    assert stats["filtered_reasons"]["type_mismatch"] >= 1


def test_open_status_time_window_parsing():
    amap = AMapService()

    open_day = amap._parse_open_status({"open_time": "09:00-18:00"}, current_time="10:30")
    closed_night = amap._parse_open_status({"open_time": "09:00-18:00"}, current_time="22:30")
    open_cross_day = amap._parse_open_status({"open_time": "22:00-02:00"}, current_time="01:00")

    assert open_day["is_open"] is True
    assert closed_night["is_open"] is False
    assert open_cross_day["is_open"] is True


def test_emergency_diversify_services_keeps_multi_type_coverage():
    service = EmergencyServiceRecommendationService()
    ranked = [
        EmergencyService(
            id="h1",
            name="医院A",
            address="地址1",
            location=Location(longitude=116.1, latitude=39.9),
            distance=800,
            service_type="hospital",
            priority_score=99,
        ),
        EmergencyService(
            id="h2",
            name="医院B",
            address="地址2",
            location=Location(longitude=116.2, latitude=39.9),
            distance=1000,
            service_type="hospital",
            priority_score=98,
        ),
        EmergencyService(
            id="g1",
            name="加油站A",
            address="地址3",
            location=Location(longitude=116.3, latitude=39.9),
            distance=1200,
            service_type="gas_station",
            priority_score=60,
        ),
        EmergencyService(
            id="p1",
            name="派出所A",
            address="地址4",
            location=Location(longitude=116.4, latitude=39.9),
            distance=1400,
            service_type="police_station",
            priority_score=55,
        ),
    ]

    diversified = service._diversify_services(
        ranked_services=ranked,
        target_service_types=["hospital", "gas_station", "police_station"],
        limit=10,
    )

    got_types = {item.service_type for item in diversified}
    assert "hospital" in got_types
    assert "gas_station" in got_types
    assert "police_station" in got_types


def test_emergency_multi_service_route_plan(monkeypatch):
    service = EmergencyServiceRecommendationService()

    async def _fake_route(origin, destination, waypoints=None, strategy=10):
        return {"distance": 1000, "duration": 600}

    monkeypatch.setattr(service.amap_service, "calculate_route", _fake_route)

    services = [
        EmergencyService(
            id="h1",
            name="医院A",
            address="地址1",
            location=Location(longitude=116.1, latitude=39.9),
            distance=800,
            service_type="hospital",
            priority_score=90,
        ),
        EmergencyService(
            id="g1",
            name="加油站A",
            address="地址2",
            location=Location(longitude=116.2, latitude=39.91),
            distance=1200,
            service_type="gas_station",
            priority_score=80,
        ),
        EmergencyService(
            id="p1",
            name="派出所A",
            address="地址3",
            location=Location(longitude=116.25, latitude=39.92),
            distance=1600,
            service_type="police_station",
            priority_score=70,
        ),
    ]

    route_plan = asyncio.run(
        service._build_multi_service_route(
            user_location=Location(longitude=116.0, latitude=39.9),
            services=services,
            target_service_types=["hospital", "gas_station", "police_station"],
        )
    )

    assert route_plan is not None
    assert route_plan.ordered_service_types == ["hospital", "gas_station", "police_station"]
    assert len(route_plan.stops) == 3
    assert len(route_plan.legs) == 3
    assert route_plan.total_distance == 3000
    assert route_plan.total_duration == 1800


def test_emergency_relax_open_filter_when_empty(monkeypatch):
    service = EmergencyServiceRecommendationService()

    async def _fake_identify(user_input, current_time=None):
        return EmergencyScenario(
            scenario_type="夜间应急",
            severity="medium",
            service_types=["hospital"],
            keywords=["应急"],
            time_sensitive=True,
            description=user_input,
            primary_service_type="hospital",
            forbidden_service_types=[],
            confidence=0.9,
        )

    async def _fake_search(location, service_type, radius=5000, only_open=False, limit=10, current_time=None):
        return [
            {
                "id": "h1",
                "name": "医院A",
                "address": "地址1",
                "location": {"longitude": 116.1, "latitude": 39.9},
                "distance": 1000,
                "tel": "010-12345678",
                "open_status": {"is_open": False},
                "service_type": service_type,
            }
        ]

    async def _fake_route(origin, destination, waypoints=None, strategy=10):
        return {"distance": 1000, "duration": 600}

    monkeypatch.setattr(service, "_identify_emergency_scenario", _fake_identify)
    monkeypatch.setattr(service.amap_service, "search_emergency_services", _fake_search)
    monkeypatch.setattr(service.amap_service, "calculate_route", _fake_route)

    request = EmergencyServiceRequest(
        user_input="夜间不舒服，想找医院",
        user_location=Location(longitude=116.0, latitude=39.9),
        current_time="23:30",
        radius=5000,
        strict_filtering=True,
    )

    result = asyncio.run(service.recommend_emergency_services(request))

    assert result.total_count == 1
    assert result.services[0].id == "h1"
    assert result.filter_stats is not None
    assert result.filter_stats.get("open_filter_relaxed") is True


def test_extract_explicit_service_types_and_radius_plan():
    service = EmergencyServiceRecommendationService()

    types = service._extract_explicit_service_types("我车没油了，附近哪里有加油站")
    assert types
    assert types[0] == "gas_station"

    plan_with_explicit = service._build_radius_plan(base_radius=5000, has_explicit_demand=True)
    plan_without_explicit = service._build_radius_plan(base_radius=5000, has_explicit_demand=False)

    assert plan_with_explicit[0] == 5000
    assert plan_with_explicit[-1] >= plan_without_explicit[-1]
    assert plan_with_explicit[-1] >= 20000
