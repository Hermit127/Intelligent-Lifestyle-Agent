"""Tests for health/calories.py functions with mocked DB."""

import json
import pytest
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock

from fastapi import HTTPException
from app.services.health.calories import (
    get_today_calories_for_user,
    record_meal_for_user,
    _create_daily_record,
    _parse_meal_time,
    _serialize_daily_record,
    _sum_dish_nutrients,
)


class TestParseMealTime:
    def test_none_returns_now(self):
        result = _parse_meal_time(None)
        assert isinstance(result, datetime)

    def test_valid_iso(self):
        result = _parse_meal_time("2025-05-01T12:00:00")
        assert result.year == 2025
        assert result.month == 5

    def test_invalid_raises(self):
        with pytest.raises(ValueError):
            _parse_meal_time("not-a-date")


class TestSumDishNutrients:
    def test_empty_list(self):
        result = _sum_dish_nutrients([])
        assert result["calories_kcal"] == 0

    def test_single_dish(self):
        result = _sum_dish_nutrients([
            {"calories_kcal": 300, "protein_g": 20, "carbs_g": 30, "fat_g": 10},
        ])
        assert result["calories_kcal"] == 300
        assert result["protein_g"] == 20

    def test_with_quantity(self):
        result = _sum_dish_nutrients([
            {"calories_kcal": 100, "protein_g": 10, "quantity": 2},
        ])
        assert result["calories_kcal"] == 200
        assert result["protein_g"] == 20

    def test_multiple_dishes(self):
        result = _sum_dish_nutrients([
            {"calories_kcal": 100, "fiber_g": 5},
            {"calories_kcal": 200, "sodium_mg": 300, "sugar_g": 10},
        ])
        assert result["calories_kcal"] == 300
        assert result["fiber_g"] == 5
        assert result["sodium_mg"] == 300

    def test_missing_fields(self):
        result = _sum_dish_nutrients([{"name": "unknown"}])
        assert result["calories_kcal"] == 0


class TestSerializeDailyRecord:
    def test_basic(self):
        record = MagicMock()
        record.date = date(2025, 5, 1)
        record.bmr = 1500
        record.tdee = 2000
        record.target_calories = 2000
        record.consumed_calories = 500
        record.remaining_calories = 1500
        record.consumed_protein_g = 30
        record.consumed_carbs_g = 50
        record.consumed_fat_g = 20
        record.consumed_fiber_g = 10
        record.consumed_sodium_mg = 800
        record.consumed_sugar_g = 15
        record.estimated_calories_total = 500
        record.exact_calories_total = 0
        record.estimated_entry_count = 1
        record.exact_entry_count = 0

        result = _serialize_daily_record(record)
        assert result["date"] == "2025-05-01"
        assert result["consumed_calories"] == 500
        assert result["bmr"] == 1500

    def test_none_fields(self):
        record = MagicMock()
        record.date = date.today()
        record.bmr = None
        record.tdee = None
        record.target_calories = None
        record.consumed_calories = 0
        record.remaining_calories = None
        record.consumed_protein_g = None
        record.consumed_carbs_g = None
        record.consumed_fat_g = None
        record.consumed_fiber_g = None
        record.consumed_sodium_mg = None
        record.consumed_sugar_g = None
        record.estimated_calories_total = None
        record.exact_calories_total = None
        record.estimated_entry_count = None
        record.exact_entry_count = None

        result = _serialize_daily_record(record)
        assert result["consumed_protein_g"] == 0
        assert result["consumed_sugar_g"] == 0


@pytest.mark.asyncio
class TestGetTodayCalories:
    async def test_existing_record(self):
        record = MagicMock()
        record.date = date.today()
        record.bmr = 1500
        record.tdee = 2000
        record.target_calories = 2000
        record.consumed_calories = 300
        record.remaining_calories = 1700
        record.consumed_protein_g = 20
        record.consumed_carbs_g = 30
        record.consumed_fat_g = 10
        record.consumed_fiber_g = 5
        record.consumed_sodium_mg = 200
        record.consumed_sugar_g = 8
        record.estimated_calories_total = 300
        record.exact_calories_total = 0
        record.estimated_entry_count = 1
        record.exact_entry_count = 0

        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = record
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        result = await get_today_calories_for_user(1, db)
        assert result["consumed_calories"] == 300


@pytest.mark.asyncio
class TestCreateDailyRecord:
    async def test_creates_record_with_bmr(self):
        from datetime import date as d

        user = MagicMock()
        user.id = 1
        user.weight_kg = 70
        user.height_cm = 175
        user.gender = "male"
        user.birth_date = d(1990, 1, 1)
        user.activity_level = "moderate"
        user.target_calories = None

        user_result = MagicMock()
        user_result.scalar_one_or_none.return_value = user
        db = AsyncMock()
        db.execute = AsyncMock(return_value=user_result)
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()

        record = await _create_daily_record(1, db, today=d.today())
        assert record is not None
        db.commit.assert_awaited_once()

    async def test_user_not_found(self):
        user_result = MagicMock()
        user_result.scalar_one_or_none.return_value = None
        db = AsyncMock()
        db.execute = AsyncMock(return_value=user_result)

        with pytest.raises(HTTPException) as exc_info:
            await _create_daily_record(999, db, today=date.today())
        assert exc_info.value.status_code == 404


@pytest.mark.asyncio
class TestRecordMeal:
    async def test_record_meal_estimated(self):
        daily_record = MagicMock()
        daily_record.id = 1
        daily_record.consumed_calories = 0
        daily_record.consumed_protein_g = 0
        daily_record.consumed_carbs_g = 0
        daily_record.consumed_fat_g = 0
        daily_record.consumed_fiber_g = 0
        daily_record.consumed_sodium_mg = 0
        daily_record.consumed_sugar_g = 0
        daily_record.target_calories = 2000
        daily_record.remaining_calories = 2000
        daily_record.estimated_calories_total = 0
        daily_record.exact_calories_total = 0
        daily_record.estimated_entry_count = 0
        daily_record.exact_entry_count = 0
        daily_record.date = date.today()
        daily_record.bmr = 1500
        daily_record.tdee = 2000

        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = daily_record
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()

        result = await record_meal_for_user(
            user_id=1,
            db=db,
            meal_payload={
                "meal_type": "lunch",
                "dishes": [
                    {"name": "米饭", "calories_kcal": 200, "protein_g": 5, "carbs_g": 45},
                    {"name": "鸡肉", "calories_kcal": 300, "protein_g": 30, "fat_g": 15},
                ],
            },
        )

        assert "meal_record" in result
        assert "daily_record" in result
        db.commit.assert_awaited_once()
