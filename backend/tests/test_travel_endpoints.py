"""
Travel endpoints API tests.
Covers: POST /travel/plan, GET /travel/history, GET /travel/{id},
        PUT /travel/{id}/save-locally, DELETE /travel/{id}.
"""
import json
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.travel import TravelPlan
from app.models.user import User


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
async def travel_plan_in_db(test_user: User, test_db: AsyncSession) -> TravelPlan:
    itinerary = [
        {
            "date": "2025-06-01",
            "day_title": "第一天",
            "activities": [],
            "weather": "晴",
        }
    ]
    plan = TravelPlan(
        user_id=test_user.id,
        title="苏州两日游",
        destination="苏州",
        start_date=date(2025, 6, 1),
        end_date=date(2025, 6, 2),
        itinerary=json.dumps(itinerary, ensure_ascii=False),
        weather_info=json.dumps({"summary": "晴天为主"}, ensure_ascii=False),
        route_info=json.dumps({"summary": "全程约20km"}, ensure_ascii=False),
        tokens_used=50,
    )
    test_db.add(plan)
    await test_db.commit()
    await test_db.refresh(plan)
    return plan


# ---------------------------------------------------------------------------
# POST /travel/plan
# ---------------------------------------------------------------------------
class TestCreateTravelPlan:
    @pytest.mark.asyncio
    async def test_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession,
    ):
        mock_data = {
            "protocol_version": "v1",
            "success": True,
            "mode": "standard",
            "planning": {
                "protocol_version": "v1",
                "domain": "travel",
                "mode": "standard",
                "headline": "苏州两日游",
                "sections": [],
                "metrics": [],
                "notices": [],
                "extras": {},
            },
            "reasoning": {
                "protocol_version": "v1",
                "mode": "standard",
                "granularity": "compact",
                "summary": "综合考虑",
                "decision_tags": [],
                "key_factors": [],
                "steps": [],
                "alternatives": [],
            },
            "plan_id": 1,
            "title": "苏州两日游",
            "destination": "苏州",
            "itinerary": [],
            "tokens_used": 50,
            "remaining_balance": 450,
        }

        with patch(
            "app.api.v1.endpoints.travel.create_travel_plan_for_user",
            new_callable=AsyncMock,
            return_value=mock_data,
        ):
            resp = await client.post(
                "/api/v1/travel/plan",
                json={
                    "text_input": "苏州两日游",
                    "destination": "苏州",
                    "days": 2,
                },
                headers=auth_headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["destination"] == "苏州"

    @pytest.mark.asyncio
    async def test_invalid_mode_422(
        self, client: AsyncClient, auth_headers: dict
    ):
        resp = await client.post(
            "/api/v1/travel/plan",
            json={
                "text_input": "test",
                "destination": "test",
                "mode": "INVALID_MODE",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_handler_exception_500(
        self, client: AsyncClient, auth_headers: dict
    ):
        with patch(
            "app.api.v1.endpoints.travel.create_travel_plan_for_user",
            new_callable=AsyncMock,
            side_effect=RuntimeError("boom"),
        ):
            resp = await client.post(
                "/api/v1/travel/plan",
                json={"text_input": "test", "destination": "test"},
                headers=auth_headers,
            )
        assert resp.status_code == 500

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/travel/plan",
            json={"text_input": "test", "destination": "test"},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# GET /travel/history
# ---------------------------------------------------------------------------
class TestGetTravelHistory:
    @pytest.mark.asyncio
    async def test_with_records(
        self,
        client: AsyncClient,
        travel_plan_in_db: TravelPlan,
        auth_headers: dict,
    ):
        resp = await client.get("/api/v1/travel/history", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        assert data[0]["destination"] == "苏州"

    @pytest.mark.asyncio
    async def test_empty(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        resp = await client.get("/api/v1/travel/history", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json() == []

    @pytest.mark.asyncio
    async def test_pagination(
        self,
        client: AsyncClient,
        travel_plan_in_db: TravelPlan,
        auth_headers: dict,
    ):
        resp = await client.get(
            "/api/v1/travel/history?limit=1&offset=0", headers=auth_headers
        )
        assert resp.status_code == 200
        assert len(resp.json()) <= 1


# ---------------------------------------------------------------------------
# GET /travel/{plan_id}
# ---------------------------------------------------------------------------
class TestGetTravelPlanDetail:
    @pytest.mark.asyncio
    async def test_success(
        self,
        client: AsyncClient,
        travel_plan_in_db: TravelPlan,
        auth_headers: dict,
    ):
        resp = await client.get(
            f"/api/v1/travel/{travel_plan_in_db.id}", headers=auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["plan_id"] == travel_plan_in_db.id
        assert data["destination"] == "苏州"

    @pytest.mark.asyncio
    async def test_not_found(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        resp = await client.get("/api/v1/travel/99999", headers=auth_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# PUT /travel/{plan_id}/save-locally
# ---------------------------------------------------------------------------
class TestMarkSavedLocally:
    @pytest.mark.asyncio
    async def test_success(
        self,
        client: AsyncClient,
        travel_plan_in_db: TravelPlan,
        auth_headers: dict,
    ):
        resp = await client.put(
            f"/api/v1/travel/{travel_plan_in_db.id}/save-locally",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["success"] is True

    @pytest.mark.asyncio
    async def test_not_found(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        resp = await client.put(
            "/api/v1/travel/99999/save-locally", headers=auth_headers
        )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# DELETE /travel/{plan_id}
# ---------------------------------------------------------------------------
class TestDeleteTravelPlan:
    @pytest.mark.asyncio
    async def test_success(
        self,
        client: AsyncClient,
        travel_plan_in_db: TravelPlan,
        auth_headers: dict,
    ):
        resp = await client.delete(
            f"/api/v1/travel/{travel_plan_in_db.id}", headers=auth_headers
        )
        assert resp.status_code == 200
        assert resp.json()["success"] is True

        resp2 = await client.get(
            f"/api/v1/travel/{travel_plan_in_db.id}", headers=auth_headers
        )
        assert resp2.status_code == 404

    @pytest.mark.asyncio
    async def test_not_found(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        resp = await client.delete("/api/v1/travel/99999", headers=auth_headers)
        assert resp.status_code == 404
