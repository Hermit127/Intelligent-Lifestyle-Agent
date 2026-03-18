"""Concrete tool definitions that wrap existing domain services.

Each tool is a thin adapter: Pydantic input model -> service call -> output dict.
The ToolExecutor handles timeout, retry, and fallback automatically.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.core.tools.base import ToolDefinition


# =====================================================================
# Input / Output models
# =====================================================================

class WeatherLookupInput(BaseModel):
    """Look up weather forecast for a city and date range."""
    city: str = Field(..., description="City name, e.g. '苏州'")
    start_date: str = Field(..., description="ISO date, e.g. '2026-03-20'")
    end_date: str = Field(..., description="ISO date, e.g. '2026-03-22'")


class RestaurantSearchInput(BaseModel):
    """Search nearby restaurants via AMap."""
    location: str = Field(..., description="'lng,lat' string, e.g. '120.62,31.30'")
    keywords: str = Field("", description="Search keywords, e.g. '清淡 素食'")
    radius: int = Field(2000, description="Search radius in meters")


class AttractionSearchInput(BaseModel):
    """Search attractions/POIs via AMap."""
    city: str = Field(..., description="City name")
    keywords: str = Field("", description="Optional keywords")


class RoutePlanInput(BaseModel):
    """Plan a route between two points."""
    origin: str = Field(..., description="'lng,lat' of origin")
    destination: str = Field(..., description="'lng,lat' of destination")
    mode: str = Field("driving", description="driving | walking | transit")


class UserPreferenceLookupInput(BaseModel):
    """Retrieve user preference profile from the RAG knowledge base."""
    user_id: int
    query_text: str = Field("", description="Semantic query to match preferences")
    domain: str = Field("general", description="dining | travel | general")


class DishAnalysisInput(BaseModel):
    """Analyze nutritional info and allergens for dishes."""
    dish_names: List[str] = Field(..., description="List of dish names to analyze")
    user_allergies: List[str] = Field(default_factory=list)


class CalorieLookupInput(BaseModel):
    """Look up today's calorie intake for a user."""
    user_id: int


class ImageRecognitionInput(BaseModel):
    """Recognize content from an image (menu, scene, etc.)."""
    image_base64: str = Field(..., description="Base64 encoded image")
    domain_hint: str = Field("general", description="dining | travel | general")


# =====================================================================
# Handler functions (lazy imports to avoid circular deps at module load)
# =====================================================================

async def _handle_weather_lookup(inp: WeatherLookupInput) -> Dict[str, Any]:
    from datetime import date
    from app.services.user.ai_client import AMapWeatherClient
    client = AMapWeatherClient()
    start = date.fromisoformat(inp.city) if False else date.fromisoformat(inp.start_date)
    end = date.fromisoformat(inp.end_date)
    return await client.get_weather_forecast(inp.city, start, end)


async def _handle_restaurant_search(inp: RestaurantSearchInput) -> Dict[str, Any]:
    from app.services.travel.amap_service import AMapService
    svc = AMapService()
    results = await svc.search_nearby(
        location=inp.location,
        keywords=inp.keywords,
        radius=inp.radius,
        types="050000",
    )
    return {"restaurants": results[:10]}


async def _handle_attraction_search(inp: AttractionSearchInput) -> Dict[str, Any]:
    from app.services.travel.amap_service import AMapService
    svc = AMapService()
    results = await svc.search_attractions(city=inp.city, keywords=inp.keywords)
    return {"attractions": results[:15]}


async def _handle_route_plan(inp: RoutePlanInput) -> Dict[str, Any]:
    from app.services.travel.amap_service import AMapService
    svc = AMapService()
    result = await svc.get_route(
        origin=inp.origin,
        destination=inp.destination,
        mode=inp.mode,
    )
    return result


async def _handle_user_preference(inp: UserPreferenceLookupInput) -> Dict[str, Any]:
    from app.services.rag.retriever import PreferenceRetriever
    retriever = PreferenceRetriever()
    from app.db.session import async_session
    async with async_session() as db:
        return await retriever.retrieve(
            user_id=inp.user_id,
            db=db,
            query_text=inp.query_text,
            domain=inp.domain,
        )


async def _handle_dish_analysis(inp: DishAnalysisInput) -> Dict[str, Any]:
    from app.services.user.ai_client import DeepSeekClient
    client = DeepSeekClient()
    return await client.analyze_dishes_map(
        dish_names=inp.dish_names,
        user_allergies=inp.user_allergies or None,
    )


async def _handle_calorie_lookup(inp: CalorieLookupInput) -> Dict[str, Any]:
    from app.services.health.calories import get_today_calories_for_user
    from app.db.session import async_session
    async with async_session() as db:
        return await get_today_calories_for_user(inp.user_id, db)


async def _handle_image_recognition(inp: ImageRecognitionInput) -> Dict[str, Any]:
    from app.services.user.ai_client import QwenVLClient
    client = QwenVLClient()
    prompt_map = {
        "dining": "请识别图片中的菜单或菜品，列出所有菜品名称、价格和描述。",
        "travel": "请描述图片中的景点或场景，包括地点名称和特征。",
        "general": "请描述图片中的内容。",
    }
    prompt = prompt_map.get(inp.domain_hint, prompt_map["general"])
    text = await client.recognize_image(inp.image_base64, prompt)
    return {"recognized_text": text, "domain": inp.domain_hint}


# =====================================================================
# Tool registration
# =====================================================================

ALL_TOOL_DEFINITIONS: List[ToolDefinition] = [
    ToolDefinition(
        name="weather_lookup",
        input_model=WeatherLookupInput,
        output_model=None,
        handler=_handle_weather_lookup,
        timeout_seconds=15.0,
        max_retries=1,
    ),
    ToolDefinition(
        name="restaurant_search",
        input_model=RestaurantSearchInput,
        output_model=None,
        handler=_handle_restaurant_search,
        timeout_seconds=15.0,
        max_retries=1,
    ),
    ToolDefinition(
        name="attraction_search",
        input_model=AttractionSearchInput,
        output_model=None,
        handler=_handle_attraction_search,
        timeout_seconds=15.0,
        max_retries=1,
    ),
    ToolDefinition(
        name="route_plan",
        input_model=RoutePlanInput,
        output_model=None,
        handler=_handle_route_plan,
        timeout_seconds=15.0,
        max_retries=1,
    ),
    ToolDefinition(
        name="user_preference_lookup",
        input_model=UserPreferenceLookupInput,
        output_model=None,
        handler=_handle_user_preference,
        timeout_seconds=10.0,
        max_retries=0,
    ),
    ToolDefinition(
        name="dish_analysis",
        input_model=DishAnalysisInput,
        output_model=None,
        handler=_handle_dish_analysis,
        timeout_seconds=30.0,
        max_retries=1,
    ),
    ToolDefinition(
        name="calorie_lookup",
        input_model=CalorieLookupInput,
        output_model=None,
        handler=_handle_calorie_lookup,
        timeout_seconds=10.0,
        max_retries=0,
    ),
    ToolDefinition(
        name="image_recognition",
        input_model=ImageRecognitionInput,
        output_model=None,
        handler=_handle_image_recognition,
        timeout_seconds=60.0,
        max_retries=1,
    ),
]


def register_all_tools(registry: "ToolRegistry") -> None:  # noqa: F821
    """Register every built-in tool into the given registry."""
    for defn in ALL_TOOL_DEFINITIONS:
        registry.register(defn)
