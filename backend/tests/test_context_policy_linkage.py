from types import SimpleNamespace

import pytest

from app.schemas.travel import ActivityItem, DayItinerary, Location
from app.services.context.weather_context_service import WeatherContextService
from app.services.cross_domain.linkage_service import CrossDomainLinkageService
from app.services.health.meal_logging_service import MealLoggingService
from app.services.policy.mode_policy_service import ModePolicyService
from app.services.travel.constraints import TravelConstraintBuilder


class _FakeAMapService:
    async def search_restaurants(self, *, location, radius, keywords, max_price, sort_by, limit):
        assert radius <= 1500
        return [
            {
                "id": "rest-1",
                "name": "轻食小馆",
                "address": "平江路 18 号",
                "distance": 280,
                "rating_float": 4.7,
                "cost": "68",
                "cost_int": 68,
                "business_area": "平江路",
                "open_status": {"is_open": True},
            }
        ]


class _FakeHotelService:
    async def recommend_hotels(self, request):
        assert request.destination == "苏州"
        return SimpleNamespace(
            success=True,
            center_name="苏州核心区",
            hotels=[
                SimpleNamespace(
                    name="平江路雅致酒店",
                    business_area="平江路",
                    cost="268",
                    rating="4.8",
                    recommendation_reason="交通便利，步行可达核心景点",
                )
            ],
        )


def test_weather_context_service_builds_hot_and_rainy_weights():
    weather_context = WeatherContextService.build(
        real_time_weather={"weather": "大雨", "temperature": "32", "rain_probability": 78}
    )

    assert weather_context.is_hot is True
    assert weather_context.is_rainy is True
    assert weather_context.dining_weights["light_food_boost"] > 1.0
    assert weather_context.dining_weights["nearby_restaurant_boost"] > 1.0
    assert weather_context.travel_weights["indoor_boost"] > 1.0


def test_mode_policy_service_returns_shared_mode_profile():
    conservative = ModePolicyService.get_policy(mode="conservative", domain="travel")
    exploratory = ModePolicyService.get_policy(mode="exploratory", domain="dining")

    assert conservative["safety_multiplier"] > exploratory["safety_multiplier"]
    assert conservative["novelty_multiplier"] < exploratory["novelty_multiplier"]
    assert conservative["alternative_count"] < exploratory["alternative_count"]


@pytest.mark.asyncio
async def test_cross_domain_linkage_service_inserts_meals_and_stay_area():
    service = CrossDomainLinkageService(
        amap_service=_FakeAMapService(),
        hotel_service=_FakeHotelService(),
    )
    constraint_set = TravelConstraintBuilder.build(
        text_input="去苏州两天，预算每天300，想吃清淡一点，不想走太多路",
        destination="苏州",
        days=2,
        preferences=["美食"],
    )
    itinerary = [
        DayItinerary(
            date="2026-05-01",
            day_title="第1天",
            activities=[
                ActivityItem(
                    time="09:30",
                    title="苏州博物馆",
                    location_coords=Location(longitude=120.628, latitude=31.324),
                ),
                ActivityItem(time="12:30", title="午餐：就近用餐"),
            ],
        )
    ]
    weather_context = WeatherContextService.build(
        real_time_weather={"weather": "中雨", "temperature": "22", "rain_probability": 66}
    )
    linkage = await service.build(
        destination="苏州",
        itinerary=itinerary,
        constraint_set=constraint_set,
        user_context={
            "profile": {"dietary_preferences": ["清淡"], "health_goals": ["低盐"]},
            "health": {"health_goals": ["低盐"]},
        },
        weather_context=weather_context,
    )

    assert linkage["recommended_area_to_stay"]["area"] == "平江路"
    assert linkage["meal_spot_insertions"][0]["restaurant_name"] == "轻食小馆"
    assert any("轻食小馆" in a.title for a in itinerary[0].activities)
    assert any("雨天" in note for note in linkage["travel_dining_balance_notes"])


def test_meal_logging_service_builds_preview_with_analysis_id():
    preview = MealLoggingService.build_preview(
        recommendations=[
            SimpleNamespace(
                name="鸡胸肉沙拉",
                estimated_calories=320,
                nutrition=SimpleNamespace(
                    macros_g={"protein": 32, "carbs": 18, "fat": 10, "fiber": 6, "sodium": 420, "sugar": 5}
                ),
            )
        ]
    )
    bound = MealLoggingService.bind_analysis_id(preview, 42)

    assert bound["source_analysis_id"] == 42
    assert bound["dishes"][0]["protein_g"] == 32
    assert bound["risk_tips"]
