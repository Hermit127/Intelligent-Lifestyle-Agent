"""
User endpoints extended tests.
Covers the untested portions of endpoints/user.py:
  - DELETE /user/avatar
  - POST/GET /user/daily-status, GET /user/daily-status/history
  - GET/PUT /user/preferred-mode
  - _delete_avatar_file_if_local, _serialize_preference_fact helpers
"""
import json
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, DailyStatusRecord


# ---------------------------------------------------------------------------
# Unit: _delete_avatar_file_if_local
# ---------------------------------------------------------------------------
class TestDeleteAvatarFileHelper:
    def test_none_url(self):
        from app.api.v1.endpoints.user import _delete_avatar_file_if_local
        _delete_avatar_file_if_local(None)

    def test_non_local_url(self):
        from app.api.v1.endpoints.user import _delete_avatar_file_if_local
        _delete_avatar_file_if_local("https://cdn.example.com/avatar.jpg")

    def test_local_file_exists(self, tmp_path: Path):
        from app.api.v1.endpoints.user import _delete_avatar_file_if_local
        fake_file = tmp_path / "test.jpg"
        fake_file.write_bytes(b"img")
        with patch("app.api.v1.endpoints.user.Path") as MockPath:
            p = MagicMock()
            p.exists.return_value = True
            p.is_file.return_value = True
            MockPath.return_value = p
            _delete_avatar_file_if_local("/static/avatars/test.jpg")
            p.unlink.assert_called_once()

    def test_local_file_oserror(self):
        from app.api.v1.endpoints.user import _delete_avatar_file_if_local
        with patch("app.api.v1.endpoints.user.Path") as MockPath:
            p = MagicMock()
            p.exists.return_value = True
            p.is_file.return_value = True
            p.unlink.side_effect = OSError("perm denied")
            MockPath.return_value = p
            _delete_avatar_file_if_local("/static/avatars/x.jpg")


# ---------------------------------------------------------------------------
# Unit: _serialize_preference_fact
# ---------------------------------------------------------------------------
class TestSerializePreferenceFact:
    def test_basic(self):
        from app.api.v1.endpoints.user import _serialize_preference_fact
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        fact = MagicMock()
        fact.id = 1
        fact.namespace = "allergy"
        fact.key = "seafood"
        fact.value_json = json.dumps(True)
        fact.source_type = "explicit_user"
        fact.source_domain = "profile"
        fact.confidence = 1.0
        fact.priority = 100
        fact.is_hard_constraint = True
        fact.allow_multiple = False
        fact.effective_until = None
        fact.is_active = True
        fact.summary_text = None
        fact.created_at = now
        fact.updated_at = now

        result = _serialize_preference_fact(fact)
        assert result["namespace"] == "allergy"
        assert result["value"] is True
        assert result["is_hard_constraint"] is True


# ---------------------------------------------------------------------------
# DELETE /user/avatar
# ---------------------------------------------------------------------------
class TestDeleteAvatar:
    @pytest.mark.asyncio
    async def test_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession,
    ):
        test_user.avatar_url = "https://cdn.example.com/avatar.jpg"
        await test_db.commit()

        resp = await client.delete("/api/v1/user/avatar", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["success"] is True

        await test_db.refresh(test_user)
        assert test_user.avatar_url is None

    @pytest.mark.asyncio
    async def test_no_avatar(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
    ):
        resp = await client.delete("/api/v1/user/avatar", headers=auth_headers)
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.delete("/api/v1/user/avatar")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /user/daily-status
# ---------------------------------------------------------------------------
class TestUpdateDailyStatus:
    @pytest.mark.asyncio
    async def test_create_new(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
    ):
        resp = await client.post(
            "/api/v1/user/daily-status",
            json={
                "status_list": ["训练日", "工作繁忙"],
                "mood": "开心",
                "energy_level": 8,
                "special_needs": "需要高蛋白饮食",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status_list"] == ["训练日", "工作繁忙"]
        assert data["mood"] == "开心"
        assert data["energy_level"] == 8

    @pytest.mark.asyncio
    async def test_update_existing(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession,
    ):
        record = DailyStatusRecord(
            user_id=test_user.id,
            date=date.today(),
            status_list=json.dumps(["生病"], ensure_ascii=False),
            mood="不好",
            energy_level=3,
        )
        test_db.add(record)
        await test_db.commit()

        resp = await client.post(
            "/api/v1/user/daily-status",
            json={"mood": "好转", "energy_level": 6},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["mood"] == "好转"
        assert data["energy_level"] == 6


# ---------------------------------------------------------------------------
# GET /user/daily-status
# ---------------------------------------------------------------------------
class TestGetDailyStatus:
    @pytest.mark.asyncio
    async def test_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession,
    ):
        record = DailyStatusRecord(
            user_id=test_user.id,
            date=date.today(),
            status_list=json.dumps(["聚餐"], ensure_ascii=False),
            mood="期待",
        )
        test_db.add(record)
        await test_db.commit()

        resp = await client.get("/api/v1/user/daily-status", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status_list"] == ["聚餐"]

    @pytest.mark.asyncio
    async def test_not_set_404(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
    ):
        resp = await client.get("/api/v1/user/daily-status", headers=auth_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /user/daily-status/history
# ---------------------------------------------------------------------------
class TestGetDailyStatusHistory:
    @pytest.mark.asyncio
    async def test_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession,
    ):
        record = DailyStatusRecord(
            user_id=test_user.id,
            date=date.today(),
            status_list=json.dumps(["熬夜"], ensure_ascii=False),
        )
        test_db.add(record)
        await test_db.commit()

        resp = await client.get(
            "/api/v1/user/daily-status/history", headers=auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1

    @pytest.mark.asyncio
    async def test_empty(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
    ):
        resp = await client.get(
            "/api/v1/user/daily-status/history", headers=auth_headers
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 0


# ---------------------------------------------------------------------------
# GET /user/preferred-mode
# ---------------------------------------------------------------------------
class TestGetPreferredMode:
    @pytest.mark.asyncio
    async def test_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
    ):
        resp = await client.get("/api/v1/user/preferred-mode", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["mode"] in ("conservative", "standard", "exploratory")
        assert "description" in data

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.get("/api/v1/user/preferred-mode")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# PUT /user/preferred-mode
# ---------------------------------------------------------------------------
class TestUpdatePreferredMode:
    @pytest.mark.asyncio
    async def test_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
    ):
        resp = await client.put(
            "/api/v1/user/preferred-mode",
            json={"mode": "exploratory"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["mode"] == "exploratory"

    @pytest.mark.asyncio
    async def test_invalid_mode_400(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
    ):
        resp = await client.put(
            "/api/v1/user/preferred-mode",
            json={"mode": "INVALID"},
            headers=auth_headers,
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_conservative_mode(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
    ):
        resp = await client.put(
            "/api/v1/user/preferred-mode",
            json={"mode": "conservative"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["mode"] == "conservative"
