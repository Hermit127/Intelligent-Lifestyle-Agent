"""
Centralized weather context parsing for travel and dining weighting.
Supports direct AMap API calls and per-day granularity.
"""
from __future__ import annotations

import logging
from datetime import date
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class DayWeatherContext(BaseModel):
    """Per-day weather context for multi-day itineraries."""
    date: str
    condition: str = "unknown"
    temperature_c: Optional[float] = None
    rain_probability: float = 0.0
    is_hot: bool = False
    is_cold: bool = False
    is_rainy: bool = False
    is_extreme: bool = False
    dining_weights: Dict[str, float] = Field(default_factory=dict)
    travel_weights: Dict[str, float] = Field(default_factory=dict)


class WeatherContext(BaseModel):
    condition: str = "unknown"
    temperature_c: Optional[float] = None
    rain_probability: float = 0.0
    is_hot: bool = False
    is_cold: bool = False
    is_rainy: bool = False
    is_extreme: bool = False
    dining_weights: Dict[str, float] = Field(default_factory=dict)
    travel_weights: Dict[str, float] = Field(default_factory=dict)
    summary: Optional[str] = None
    per_day: List[DayWeatherContext] = Field(default_factory=list)


class WeatherContextService:
    """Build normalized weather-aware weights for downstream ranking."""

    HOT_THRESHOLD = 30.0
    COLD_THRESHOLD = 10.0
    RAIN_THRESHOLD = 45.0

    @classmethod
    async def fetch_and_build(
        cls,
        *,
        city: str,
        start_date: date,
        end_date: date,
    ) -> WeatherContext:
        """Fetch weather directly from AMap API and build context."""
        try:
            from app.services.user.ai_client import AMapWeatherClient
            client = AMapWeatherClient()
            forecast = await client.get_weather_forecast(city, start_date, end_date)

            city_code = await client.get_city_code(city)
            real_time = None
            if city_code and client.api_key:
                import httpx
                async with httpx.AsyncClient(timeout=10.0) as http:
                    resp = await http.get(
                        f"{client.api_base}/weather/weatherInfo",
                        params={"key": client.api_key, "city": city_code, "extensions": "base"},
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        if data.get("status") == "1" and data.get("lives"):
                            live = data["lives"][0]
                            real_time = {
                                "weather": live.get("weather"),
                                "temperature": live.get("temperature"),
                                "humidity": live.get("humidity"),
                                "wind_direction": live.get("winddirection"),
                                "wind_power": live.get("windpower"),
                                "report_time": live.get("reporttime"),
                            }
        except Exception as exc:
            logger.warning("Direct weather API fetch failed: %s", exc)
            forecast = None
            real_time = None

        return cls.build(
            weather_forecast=forecast,
            real_time_weather=real_time,
        )

    @classmethod
    def build(
        cls,
        *,
        weather_forecast: Optional[Dict[str, Any]] = None,
        real_time_weather: Optional[Dict[str, Any]] = None,
        weather_hint: Optional[str] = None,
    ) -> WeatherContext:
        condition = str(
            (real_time_weather or {}).get("weather")
            or weather_hint
            or cls._pick_forecast_condition(weather_forecast)
            or "unknown"
        )
        temperature_c = cls._pick_temperature(weather_forecast, real_time_weather)
        rain_probability = float(
            (real_time_weather or {}).get("rain_probability")
            or (weather_forecast or {}).get("overall_rain_probability")
            or 0
        )

        is_rainy = rain_probability >= cls.RAIN_THRESHOLD or any(
            token in condition for token in ["雨", "雷", "暴"]
        )
        is_hot = temperature_c is not None and temperature_c >= cls.HOT_THRESHOLD
        is_cold = temperature_c is not None and temperature_c <= cls.COLD_THRESHOLD
        is_extreme = is_hot or is_cold or any(token in condition for token in ["台风", "暴雨", "大风", "冰雹"])

        dining_weights = cls._compute_dining_weights(is_hot, is_cold, is_rainy)
        travel_weights = cls._compute_travel_weights(is_rainy, is_extreme)

        per_day = cls._build_per_day_contexts(weather_forecast)

        return WeatherContext(
            condition=condition,
            temperature_c=temperature_c,
            rain_probability=rain_probability,
            is_hot=is_hot,
            is_cold=is_cold,
            is_rainy=is_rainy,
            is_extreme=is_extreme,
            dining_weights=dining_weights,
            travel_weights=travel_weights,
            summary=cls._build_summary(
                condition=condition,
                temperature_c=temperature_c,
                rain_probability=rain_probability,
                is_hot=is_hot,
                is_cold=is_cold,
                is_rainy=is_rainy,
                is_extreme=is_extreme,
            ),
            per_day=per_day,
        )

    @classmethod
    def _build_per_day_contexts(
        cls,
        weather_forecast: Optional[Dict[str, Any]],
    ) -> List[DayWeatherContext]:
        days = (weather_forecast or {}).get("forecast_days") or []
        result: List[DayWeatherContext] = []
        for day_info in days:
            condition = str(day_info.get("weather_type") or "unknown")
            temp = cls._extract_temperature_from_range(str(day_info.get("temperature_range", "")))
            rain_prob = float(day_info.get("rain_probability") or 0)

            is_rainy = rain_prob >= cls.RAIN_THRESHOLD or any(t in condition for t in ["雨", "雷", "暴"])
            is_hot = temp is not None and temp >= cls.HOT_THRESHOLD
            is_cold = temp is not None and temp <= cls.COLD_THRESHOLD
            is_extreme = is_hot or is_cold or any(t in condition for t in ["台风", "暴雨", "大风", "冰雹"])

            result.append(DayWeatherContext(
                date=str(day_info.get("date", "")),
                condition=condition,
                temperature_c=temp,
                rain_probability=rain_prob,
                is_hot=is_hot,
                is_cold=is_cold,
                is_rainy=is_rainy,
                is_extreme=is_extreme,
                dining_weights=cls._compute_dining_weights(is_hot, is_cold, is_rainy),
                travel_weights=cls._compute_travel_weights(is_rainy, is_extreme),
            ))
        return result

    @staticmethod
    def _compute_dining_weights(is_hot: bool, is_cold: bool, is_rainy: bool) -> Dict[str, float]:
        return {
            "light_food_boost": 1.2 if is_hot else 1.0,
            "cold_food_boost": 1.15 if is_hot else 1.0,
            "hydration_boost": 1.2 if is_hot else 1.0,
            "hot_food_boost": 1.18 if is_cold else 1.0,
            "soup_boost": 1.2 if is_cold or is_rainy else 1.0,
            "nearby_restaurant_boost": 1.18 if is_rainy else 1.0,
            "indoor_restaurant_boost": 1.15 if is_rainy else 1.0,
        }

    @staticmethod
    def _compute_travel_weights(is_rainy: bool, is_extreme: bool) -> Dict[str, float]:
        return {
            "outdoor_boost": 1.18 if not is_rainy and not is_extreme else 0.9,
            "indoor_boost": 1.22 if is_rainy else 1.0,
            "distance_penalty": 1.25 if is_extreme else (1.1 if is_rainy else 1.0),
            "weather_safety_boost": 1.18 if is_extreme else 1.0,
        }

    @staticmethod
    def _pick_forecast_condition(weather_forecast: Optional[Dict[str, Any]]) -> Optional[str]:
        days = (weather_forecast or {}).get("forecast_days") or []
        if not days:
            return None
        return str(days[0].get("weather_type") or "")

    @classmethod
    def _pick_temperature(
        cls,
        weather_forecast: Optional[Dict[str, Any]],
        real_time_weather: Optional[Dict[str, Any]],
    ) -> Optional[float]:
        if real_time_weather and real_time_weather.get("temperature") not in (None, ""):
            try:
                return float(real_time_weather.get("temperature"))
            except (TypeError, ValueError):
                pass

        for item in (weather_forecast or {}).get("forecast_days") or []:
            temperature_range = str(item.get("temperature_range") or "")
            parsed = cls._extract_temperature_from_range(temperature_range)
            if parsed is not None:
                return parsed
        return None

    @staticmethod
    def _extract_temperature_from_range(raw: str) -> Optional[float]:
        numbers: list[float] = []
        current = ""
        for char in raw:
            if char.isdigit() or char == ".":
                current += char
            elif current:
                numbers.append(float(current))
                current = ""
        if current:
            numbers.append(float(current))
        if not numbers:
            return None
        return round(sum(numbers) / len(numbers), 1)

    @staticmethod
    def _build_summary(
        *,
        condition: str,
        temperature_c: Optional[float],
        rain_probability: float,
        is_hot: bool,
        is_cold: bool,
        is_rainy: bool,
        is_extreme: bool,
    ) -> str:
        parts = [condition]
        if temperature_c is not None:
            parts.append(f"{temperature_c:.0f}C")
        if rain_probability:
            parts.append(f"rain={rain_probability:.0f}%")
        if is_hot:
            parts.append("hot")
        if is_cold:
            parts.append("cold")
        if is_rainy:
            parts.append("rainy")
        if is_extreme:
            parts.append("extreme")
        return ", ".join(parts)
