"""
Real POI resource enrichment for travel plans.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List
from urllib.parse import quote

from app.schemas.travel import ActivityItem, Attraction


class TicketingService:
    """Attach opening hours, price hints, reservation hints, and jump links."""

    def enrich_pois(self, attractions_raw: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        enriched: List[Dict[str, Any]] = []
        for poi in attractions_raw:
            raw_copy = dict(poi)
            raw_copy["ticketing"] = self._build_ticketing_payload(poi)
            enriched.append(raw_copy)
        return enriched

    def apply_to_itinerary(self, itinerary: List[Any], attractions_raw: List[Dict[str, Any]]) -> None:
        resource_map = {str(poi.get("name") or ""): poi.get("ticketing") or {} for poi in attractions_raw}
        for day in itinerary:
            for activity in day.activities:
                ticketing = self._match_ticketing(activity.title, resource_map)
                if not ticketing:
                    continue
                activity.ticket_link = ticketing.get("external_link")
                activity.map_link = ticketing.get("external_link")
                activity.opening_hours = ticketing.get("opening_hours")
                activity.reservation_required = ticketing.get("reservation_required")
                activity.reference_price = ticketing.get("reference_price")
                activity.external_link = ticketing.get("external_link")

    def apply_to_attractions(self, attractions: List[Attraction], attractions_raw: List[Dict[str, Any]]) -> None:
        resource_map = {str(poi.get("name") or ""): poi.get("ticketing") or {} for poi in attractions_raw}
        for attraction in attractions:
            ticketing = self._match_ticketing(attraction.name, resource_map)
            if not ticketing:
                continue
            attraction.opening_hours = ticketing.get("opening_hours")
            attraction.reservation_required = ticketing.get("reservation_required")
            attraction.reference_price = ticketing.get("reference_price")
            attraction.external_link = ticketing.get("external_link")

    def _build_ticketing_payload(self, poi: Dict[str, Any]) -> Dict[str, Any]:
        open_status = poi.get("open_status") or {}
        location = poi.get("location") or {}
        price = self._normalize_price(poi.get("cost"))
        return {
            "opening_hours": open_status.get("open_hours") or "未提供营业时间",
            "reservation_required": self._infer_reservation_required(poi),
            "reference_price": price,
            "external_link": self._build_jump_link(poi.get("name"), location),
            "source": "amap_poi_search",
        }

    @staticmethod
    def _normalize_price(raw_value: Any) -> str:
        if raw_value in (None, "", [], {}):
            return "未提供票价"
        if isinstance(raw_value, (int, float)):
            return f"{raw_value}元"
        value = str(raw_value)
        match = re.search(r"(\d+(?:\.\d+)?)", value)
        if not match:
            return value
        return f"{match.group(1)}元"

    @staticmethod
    def _infer_reservation_required(poi: Dict[str, Any]) -> bool:
        text = f"{poi.get('name') or ''} {poi.get('type') or ''}"
        return any(token in text for token in ["博物馆", "美术馆", "乐园", "故居", "园林", "热门景区"])

    @staticmethod
    def _build_jump_link(name: Any, location: Dict[str, Any]) -> str | None:
        longitude = location.get("longitude")
        latitude = location.get("latitude")
        if not longitude or not latitude or not name:
            return None
        encoded_name = quote(str(name))
        return (
            "https://uri.amap.com/marker"
            f"?position={longitude},{latitude}&name={encoded_name}&src=intelligent-lifestyle-agent"
        )

    @staticmethod
    def _match_ticketing(title: str, resource_map: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        for poi_name, payload in resource_map.items():
            if poi_name and (poi_name in title or title in poi_name):
                return payload
        return {}
