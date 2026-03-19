"""
Security module unit tests.
Covers: decode_access_token, get_current_user_id, create_access_token.
"""
from datetime import timedelta

import pytest
from fastapi import HTTPException

from app.core.security import (
    create_access_token,
    decode_access_token,
    get_current_user_id,
    verify_password,
    get_password_hash,
)


class TestCreateAccessToken:
    def test_default_expiry(self):
        token = create_access_token(data={"sub": "42"})
        assert isinstance(token, str)
        assert len(token) > 20

    def test_custom_expiry(self):
        token = create_access_token(
            data={"sub": "1"}, expires_delta=timedelta(minutes=1)
        )
        payload = decode_access_token(token)
        assert payload is not None
        assert payload["sub"] == "1"


class TestDecodeAccessToken:
    def test_valid_token(self):
        token = create_access_token(data={"sub": "99", "extra": "data"})
        payload = decode_access_token(token)
        assert payload is not None
        assert payload["sub"] == "99"
        assert payload["extra"] == "data"
        assert "exp" in payload

    def test_expired_token(self):
        token = create_access_token(
            data={"sub": "1"}, expires_delta=timedelta(seconds=-1)
        )
        payload = decode_access_token(token)
        assert payload is None

    def test_tampered_token(self):
        token = create_access_token(data={"sub": "1"})
        tampered = token[:-5] + "XXXXX"
        payload = decode_access_token(tampered)
        assert payload is None

    def test_garbage_string(self):
        payload = decode_access_token("not.a.jwt.at.all")
        assert payload is None


class TestGetCurrentUserId:
    @pytest.mark.asyncio
    async def test_valid_token(self):
        token = create_access_token(data={"sub": "42"})
        user_id = await get_current_user_id(token)
        assert user_id == 42

    @pytest.mark.asyncio
    async def test_invalid_token_raises_401(self):
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user_id("bad_token")
        assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_missing_sub_raises_401(self):
        token = create_access_token(data={"role": "admin"})
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user_id(token)
        assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_expired_token_raises_401(self):
        token = create_access_token(
            data={"sub": "1"}, expires_delta=timedelta(seconds=-1)
        )
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user_id(token)
        assert exc_info.value.status_code == 401


class TestPasswordHashing:
    def test_verify_correct(self):
        hashed = get_password_hash("secret")
        assert verify_password("secret", hashed)

    def test_verify_wrong(self):
        hashed = get_password_hash("secret")
        assert not verify_password("wrong", hashed)
