"""Tests for user signin logic (daily check-in)."""

import pytest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import HTTPException
from app.services.user.signin_logic import do_daily_signin


def _make_user(*, last_signin_date=None, signin_streak=0, balance=100):
    user = MagicMock()
    user.id = 1
    user.last_signin_date = last_signin_date
    user.signin_streak = signin_streak
    user.token_balance = balance
    return user


def _make_db(user):
    fake_result = MagicMock()
    fake_result.scalar_one_or_none.return_value = user
    db = AsyncMock()
    db.execute = AsyncMock(return_value=fake_result)
    db.commit = AsyncMock()
    db.add = MagicMock()
    return db


@pytest.mark.asyncio
class TestDailySignin:
    async def test_first_signin(self):
        user = _make_user(last_signin_date=None)
        db = _make_db(user)
        result = await do_daily_signin(user_id=1, db=db)

        assert result["success"] is True
        assert result["tokens_gained"] > 0
        assert result["streak"] == 1
        db.commit.assert_awaited_once()

    async def test_consecutive_signin(self):
        yesterday = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)
        user = _make_user(last_signin_date=yesterday, signin_streak=3, balance=100)
        db = _make_db(user)
        result = await do_daily_signin(user_id=1, db=db)

        assert result["success"] is True
        assert result["streak"] == 4
        assert result["tokens_gained"] > 0

    async def test_broken_streak(self):
        two_days_ago = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=3)
        user = _make_user(last_signin_date=two_days_ago, signin_streak=5, balance=50)
        db = _make_db(user)
        result = await do_daily_signin(user_id=1, db=db)

        assert result["success"] is True
        assert result["streak"] == 1

    async def test_duplicate_signin_raises(self):
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        user = _make_user(last_signin_date=now, signin_streak=3, balance=100)
        db = _make_db(user)

        with pytest.raises(HTTPException) as exc_info:
            await do_daily_signin(user_id=1, db=db)
        assert exc_info.value.status_code == 400

    async def test_user_not_found_raises(self):
        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = None
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        with pytest.raises(HTTPException) as exc_info:
            await do_daily_signin(user_id=999, db=db)
        assert exc_info.value.status_code == 404
