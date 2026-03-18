"""Tests for UserContextService static DB helper methods with mocked DB."""

import json
import pytest
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock

from app.services.user.user_context_service import UserContextService


def _mock_user(*, allergies=None, dietary_preferences=None, nickname="用户",
               username="user1", height_cm=175, weight_kg=70, gender="male",
               birth_date=None, activity_level="moderate", target_calories=2000):
    user = MagicMock()
    user.nickname = nickname
    user.username = username
    user.allergies = allergies
    user.dietary_preferences = dietary_preferences
    user.height_cm = height_cm
    user.weight_kg = weight_kg
    user.gender = gender
    user.birth_date = birth_date
    user.activity_level = activity_level
    user.target_calories = target_calories
    user.health_goals = None
    user.medical_restrictions = None
    user.forbidden_foods = None
    return user


class TestExtractProfile:
    def test_basic(self):
        user = _mock_user(allergies='["花生"]', dietary_preferences='["素食"]')
        profile = UserContextService._extract_profile(user)
        assert profile["allergies"] == ["花生"]
        assert profile["dietary_preferences"] == ["素食"]

    def test_list_allergies(self):
        user = _mock_user(allergies=["花生", "虾"], dietary_preferences=[])
        profile = UserContextService._extract_profile(user)
        assert profile["allergies"] == ["花生", "虾"]

    def test_none_allergies(self):
        user = _mock_user(allergies=None, dietary_preferences=None)
        profile = UserContextService._extract_profile(user)
        assert profile["allergies"] == []
        assert profile["dietary_preferences"] == []

    def test_invalid_json(self):
        user = _mock_user(allergies="not json", dietary_preferences="also not json")
        profile = UserContextService._extract_profile(user)
        assert profile["allergies"] == []
        assert profile["dietary_preferences"] == []


class TestExtractHealth:
    def test_with_birth_date(self):
        user = _mock_user(birth_date=date(1990, 1, 1))
        health = UserContextService._extract_health(user)
        assert health["age"] > 30
        assert health["height_cm"] == 175

    def test_without_birth_date(self):
        user = _mock_user(birth_date=None)
        health = UserContextService._extract_health(user)
        assert health["age"] is None


@pytest.mark.asyncio
class TestGetTodayStatus:
    async def test_with_status(self):
        rec = MagicMock()
        rec.status_list = '["运动日"]'
        rec.mood = "good"
        rec.energy_level = 8
        rec.special_needs = None
        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = rec
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        result = await UserContextService._get_today_status(1, db)
        assert result is not None
        assert result["status_list"] == ["运动日"]
        assert result["mood"] == "good"

    async def test_no_status(self):
        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = None
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        result = await UserContextService._get_today_status(1, db)
        assert result is None

    async def test_invalid_json_status(self):
        rec = MagicMock()
        rec.status_list = "not json"
        rec.mood = None
        rec.energy_level = None
        rec.special_needs = None
        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = rec
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        result = await UserContextService._get_today_status(1, db)
        assert result["status_list"] == []


@pytest.mark.asyncio
class TestGetRecentDining:
    async def test_with_records(self):
        rec1 = MagicMock()
        rec1.created_at = datetime(2025, 5, 1)
        rec1.dishes = json.dumps([{"name": "宫保鸡丁"}, {"name": "米饭"}])
        rec1.allergy_warnings = json.dumps([{"dish_name": "宫保鸡丁"}])

        scalars = MagicMock()
        scalars.all.return_value = [rec1]
        fake_result = MagicMock()
        fake_result.scalars.return_value = scalars
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        history = await UserContextService._get_recent_dining(1, db)
        assert len(history) == 1
        assert "宫保鸡丁" in history[0]["dishes"]

    async def test_empty(self):
        scalars = MagicMock()
        scalars.all.return_value = []
        fake_result = MagicMock()
        fake_result.scalars.return_value = scalars
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        history = await UserContextService._get_recent_dining(1, db)
        assert history == []

    async def test_malformed_json(self):
        rec = MagicMock()
        rec.created_at = datetime(2025, 5, 1)
        rec.dishes = "not valid json"
        rec.allergy_warnings = "also not valid"

        scalars = MagicMock()
        scalars.all.return_value = [rec]
        fake_result = MagicMock()
        fake_result.scalars.return_value = scalars
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        history = await UserContextService._get_recent_dining(1, db)
        assert len(history) == 1
        assert history[0]["dishes"] == []


@pytest.mark.asyncio
class TestGetRecentTravel:
    async def test_with_plans(self):
        plan = MagicMock()
        plan.created_at = datetime(2025, 5, 1)
        plan.destination = "北京"
        plan.title = "北京之旅"
        plan.start_date = date(2025, 5, 1)
        plan.end_date = date(2025, 5, 3)

        scalars = MagicMock()
        scalars.all.return_value = [plan]
        fake_result = MagicMock()
        fake_result.scalars.return_value = scalars
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        history = await UserContextService._get_recent_travel(1, db)
        assert len(history) == 1
        assert history[0]["destination"] == "北京"


@pytest.mark.asyncio
class TestGetTodayCalories:
    async def test_with_record(self):
        rec = MagicMock()
        rec.consumed_calories = 500
        rec.target_calories = 2000
        rec.consumed_protein_g = 30
        rec.consumed_carbs_g = 50
        rec.consumed_fat_g = 20

        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = rec
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        result = await UserContextService._get_today_calories(1, db)
        assert result is not None
        assert result["total_calories"] == 500

    async def test_no_record(self):
        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = None
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        result = await UserContextService._get_today_calories(1, db)
        assert result is None
