"""
Weather-driven replanning helpers for travel plans.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


class ReplanService:
    """Produce weather switch conditions and explain impacted activities."""

    def build_weather_replan(
        self,
        *,
        primary_plan: List[Dict[str, Any]],
        alternate_weather_plan: Optional[List[Dict[str, Any]]],
        weather_forecast: Optional[Dict[str, Any]],
        real_time_weather: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        conditions = self._build_switch_conditions(weather_forecast, real_time_weather)
        impacted_items = self._compare_plan_diff(primary_plan, alternate_weather_plan or [])
        return {
            "primary_plan": primary_plan,
            "alternate_weather_plan": alternate_weather_plan,
            "switch_conditions": conditions,
            "weather_impacted_items": impacted_items,
        }

    def _build_switch_conditions(
        self,
        weather_forecast: Optional[Dict[str, Any]],
        real_time_weather: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        avg_rain = float((weather_forecast or {}).get("overall_rain_probability") or 0)
        max_temp, min_temp = self._extract_temperature_bounds(weather_forecast)
        severe_weather = self._contains_severe_weather(weather_forecast, real_time_weather)
        poor_air_quality = bool(
            ((weather_forecast or {}).get("air_quality") or {}).get("aqi", 0) >= 150
        )
        return [
            {
                "trigger": "rain_probability",
                "threshold": 55,
                "current_value": avg_rain,
                "triggered": avg_rain >= 55,
                "reason": "降雨概率超过阈值时切换到天气保守方案",
            },
            {
                "trigger": "extreme_heat",
                "threshold": 35,
                "current_value": max_temp,
                "triggered": max_temp is not None and max_temp >= 35,
                "reason": "高温天气减少正午长时户外活动",
            },
            {
                "trigger": "extreme_cold",
                "threshold": 5,
                "current_value": min_temp,
                "triggered": min_temp is not None and min_temp <= 5,
                "reason": "低温天气增加室内活动占比",
            },
            {
                "trigger": "poor_air_quality",
                "threshold": 150,
                "current_value": ((weather_forecast or {}).get("air_quality") or {}).get("aqi"),
                "triggered": poor_air_quality,
                "reason": "空气质量不佳时减少暴露时长",
            },
            {
                "trigger": "severe_weather_alert",
                "threshold": "暴雨/台风/强对流",
                "current_value": severe_weather,
                "triggered": severe_weather,
                "reason": "台风或暴雨类天气信号优先切换替代方案",
            },
        ]

    @staticmethod
    def _extract_temperature_bounds(weather_forecast: Optional[Dict[str, Any]]) -> tuple[Optional[int], Optional[int]]:
        max_temp: Optional[int] = None
        min_temp: Optional[int] = None
        for day in (weather_forecast or {}).get("forecast_days", []):
            match = re.findall(r"-?\d+", str(day.get("temperature_range") or ""))
            if len(match) >= 2:
                low, high = int(match[0]), int(match[1])
                max_temp = high if max_temp is None else max(max_temp, high)
                min_temp = low if min_temp is None else min(min_temp, low)
        return max_temp, min_temp

    @staticmethod
    def _contains_severe_weather(
        weather_forecast: Optional[Dict[str, Any]],
        real_time_weather: Optional[Dict[str, Any]],
    ) -> bool:
        severe_tokens = ("暴雨", "台风", "雷暴", "强对流", "大暴雨", "冰雹")
        for day in (weather_forecast or {}).get("forecast_days", []):
            if any(token in str(day.get("weather_type") or "") for token in severe_tokens):
                return True
        return any(token in str((real_time_weather or {}).get("weather") or "") for token in severe_tokens)

    @staticmethod
    def _compare_plan_diff(
        primary_plan: List[Dict[str, Any]],
        alternate_plan: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        impacted: List[Dict[str, Any]] = []
        if not alternate_plan:
            return impacted

        for day_index, primary_day in enumerate(primary_plan):
            if day_index >= len(alternate_plan):
                break
            alternate_day = alternate_plan[day_index]
            primary_activities = primary_day.get("activities") or []
            alternate_activities = alternate_day.get("activities") or []
            for activity_index, primary_activity in enumerate(primary_activities):
                if activity_index >= len(alternate_activities):
                    break
                alternate_activity = alternate_activities[activity_index]
                if primary_activity.get("title") == alternate_activity.get("title"):
                    continue
                impacted.append(
                    {
                        "date": primary_day.get("date"),
                        "time": primary_activity.get("time"),
                        "original_item": primary_activity.get("title"),
                        "replacement_item": alternate_activity.get("title"),
                        "reason": "天气触发后替换为更稳妥的室内/低风险安排",
                    }
                )
        return impacted
