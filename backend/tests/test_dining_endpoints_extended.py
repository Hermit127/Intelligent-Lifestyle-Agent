"""
Dining endpoints extended tests.
Covers error paths and edge cases not in test_dining_endpoints.py:
  - invalid mode / recommendation_mode -> 422
  - orchestrator exception -> 500
  - GET /dining/history (success + empty)
"""
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dining import MenuAnalysis
from app.models.user import User


_IMAGE_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="


# ---------------------------------------------------------------------------
# POST /dining/recognize -- error paths
# ---------------------------------------------------------------------------
class TestRecognizeMenuErrors:
    @pytest.mark.asyncio
    async def test_invalid_mode_422(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        resp = await client.post(
            "/api/v1/dining/recognize",
            json={"image_base64": _IMAGE_B64, "mode": "TOTALLY_INVALID"},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_invalid_recommendation_mode_422(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        resp = await client.post(
            "/api/v1/dining/recognize",
            json={
                "image_base64": _IMAGE_B64,
                "mode": None,
                "recommendation_mode": "WRONG",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_orchestrator_exception_500(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
    ):
        with patch(
            "app.api.v1.endpoints.dining.TaskOrchestrator"
        ) as MockOrch:
            instance = MockOrch.return_value
            instance.execute = AsyncMock(side_effect=RuntimeError("boom"))

            resp = await client.post(
                "/api/v1/dining/recognize",
                json={"image_base64": _IMAGE_B64},
                headers=auth_headers,
            )
        assert resp.status_code == 500
        assert "识别失败" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/dining/recognize",
            json={"image_base64": _IMAGE_B64},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# GET /dining/history
# ---------------------------------------------------------------------------
class TestGetAnalysisHistory:
    @pytest.mark.asyncio
    async def test_with_records(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession,
    ):
        analysis = MenuAnalysis(
            user_id=test_user.id,
            dishes=json.dumps([{"name": "宫保鸡丁"}], ensure_ascii=False),
            recommendations=json.dumps([{"name": "清蒸鲈鱼"}], ensure_ascii=False),
            allergy_warnings=json.dumps([], ensure_ascii=False),
            tokens_used=10,
        )
        test_db.add(analysis)
        await test_db.commit()

        resp = await client.get("/api/v1/dining/history", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        assert data[0]["dishes"][0]["name"] == "宫保鸡丁"

    @pytest.mark.asyncio
    async def test_empty(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        resp = await client.get("/api/v1/dining/history", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json() == []
