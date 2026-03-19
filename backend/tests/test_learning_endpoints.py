"""
Learning endpoints API tests.
Covers all 5 learning-mode endpoints via mocked LearningSessionService.
"""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from app.models.user import User


_NOW_ISO = datetime.now(timezone.utc).replace(tzinfo=None)

_SESSION_SNAPSHOT = {
    "session_id": 1,
    "domain": "travel",
    "current_stage": "requirement_analysis",
    "follow_up_points": ["确认出行日期"],
    "confirmed_constraints": {},
    "last_validation_result": {},
    "created_at": _NOW_ISO.isoformat(),
    "updated_at": _NOW_ISO.isoformat(),
}

_PLANNING_PAYLOAD = {
    "protocol_version": "v1",
    "domain": "travel",
    "mode": "standard",
    "headline": "学习模式",
    "sections": [],
    "metrics": [],
    "notices": [],
    "extras": {},
}

_REASONING_PAYLOAD = {
    "protocol_version": "v1",
    "mode": "standard",
    "granularity": "compact",
    "summary": "test",
    "decision_tags": [],
    "key_factors": [],
    "steps": [],
    "alternatives": [],
}

_TASK_STATE = {
    "planning": _PLANNING_PAYLOAD,
    "reasoning": _REASONING_PAYLOAD,
    "validation_checks": [],
    "failed_checks": [],
    "adjustment_actions": [],
}


# ---------------------------------------------------------------------------
# POST /learning/start
# ---------------------------------------------------------------------------
class TestStartLearningSession:
    @pytest.mark.asyncio
    async def test_success(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        with patch(
            "app.api.v1.endpoints.learning.LearningSessionService.start_session",
            new_callable=AsyncMock,
            return_value={
                "success": True,
                "session": _SESSION_SNAPSHOT,
                "state": _TASK_STATE,
            },
        ):
            resp = await client.post(
                "/api/v1/learning/start",
                json={"domain": "travel", "task_payload": {"destination": "苏州"}},
                headers=auth_headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["session"]["session_id"] == 1

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/learning/start",
            json={"domain": "travel"},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /learning/next-step
# ---------------------------------------------------------------------------
class TestNextLearningStep:
    @pytest.mark.asyncio
    async def test_success(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        with patch(
            "app.api.v1.endpoints.learning.LearningSessionService.next_step",
            new_callable=AsyncMock,
            return_value={
                "success": True,
                "session": _SESSION_SNAPSHOT,
                "current_layer": "resource_retrieval",
                "layer_title": "资源检索",
                "layer_summary": "获取天气与路线",
                "items": [{"key": "weather", "value": "晴天"}],
            },
        ):
            resp = await client.post(
                "/api/v1/learning/next-step",
                json={"session_id": 1},
                headers=auth_headers,
            )
        assert resp.status_code == 200
        assert resp.json()["current_layer"] == "resource_retrieval"

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/learning/next-step", json={"session_id": 1}
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /learning/ask-why
# ---------------------------------------------------------------------------
class TestAskLearningWhy:
    @pytest.mark.asyncio
    async def test_success(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        with patch(
            "app.api.v1.endpoints.learning.LearningSessionService.ask_why",
            new_callable=AsyncMock,
            return_value={
                "success": True,
                "session": _SESSION_SNAPSHOT,
                "answer": "因为天气原因推荐室内活动",
                "cited_layers": ["resource_retrieval"],
                "suggested_next_stage": "decision_making",
            },
        ):
            resp = await client.post(
                "/api/v1/learning/ask-why",
                json={"session_id": 1, "question": "为什么推荐室内活动？"},
                headers=auth_headers,
            )
        assert resp.status_code == 200
        assert "天气" in resp.json()["answer"]

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/learning/ask-why",
            json={"session_id": 1, "question": "why"},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /learning/confirm-constraint
# ---------------------------------------------------------------------------
class TestConfirmLearningConstraint:
    @pytest.mark.asyncio
    async def test_success(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        with patch(
            "app.api.v1.endpoints.learning.LearningSessionService.confirm_constraint",
            new_callable=AsyncMock,
            return_value={
                "success": True,
                "session": {**_SESSION_SNAPSHOT, "confirmed_constraints": {"budget": 500}},
                "confirmed_constraints": {"budget": 500},
                "suggested_action": "proceed_to_decision",
            },
        ):
            resp = await client.post(
                "/api/v1/learning/confirm-constraint",
                json={
                    "session_id": 1,
                    "constraint_key": "budget",
                    "constraint_value": 500,
                },
                headers=auth_headers,
            )
        assert resp.status_code == 200
        assert resp.json()["confirmed_constraints"]["budget"] == 500

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/learning/confirm-constraint",
            json={"session_id": 1, "constraint_key": "k", "constraint_value": "v"},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /learning/replan
# ---------------------------------------------------------------------------
class TestReplanLearningSession:
    @pytest.mark.asyncio
    async def test_success(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        with patch(
            "app.api.v1.endpoints.learning.LearningSessionService.replan",
            new_callable=AsyncMock,
            return_value={
                "success": True,
                "session": _SESSION_SNAPSHOT,
                "state": _TASK_STATE,
            },
        ):
            resp = await client.post(
                "/api/v1/learning/replan",
                json={"session_id": 1, "extra_constraints": {"max_daily_cost": 200}},
                headers=auth_headers,
            )
        assert resp.status_code == 200
        assert resp.json()["success"] is True

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/learning/replan",
            json={"session_id": 1},
        )
        assert resp.status_code == 401
