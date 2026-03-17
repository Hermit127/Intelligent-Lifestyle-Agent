from app.schemas.map_services import DiningIntent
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
