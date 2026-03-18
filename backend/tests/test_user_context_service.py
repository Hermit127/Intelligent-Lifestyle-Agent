"""Tests for UserContextService with mocked DB and retriever."""

import json
import pytest
from datetime import datetime, timezone, date
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.calorie_tracking import DailyCalorieRecord
from app.core.security import get_password_hash
from app.services.user.user_context_service import UserContextService


@pytest.fixture
def mock_retriever():
    with patch("app.services.user.user_context_service.PreferenceRetriever") as MockRetriever:
        instance = AsyncMock()
        instance.retrieve = AsyncMock(return_value={
            "preference_hits": [],
            "history_hits": [],
            "feedback_hits": [],
            "resolved_constraints": [],
        })
        MockRetriever.return_value = instance
        yield instance


@pytest.mark.asyncio
class TestBuildDiningContext:
    async def test_nonexistent_user_returns_empty(self, test_db, mock_retriever):
        result = await UserContextService.build_dining_context(99999, test_db)
        assert result["prompt_snippet"] == ""

    async def test_builds_context_for_user(self, test_db, test_user, mock_retriever):
        result = await UserContextService.build_dining_context(test_user.id, test_db, query_text="lunch")
        assert "profile" in result
        assert "health" in result
        assert "prompt_snippet" in result
        assert isinstance(result["prompt_snippet"], str)

    async def test_context_includes_calorie_data(self, test_db, test_user, mock_retriever):
        record = DailyCalorieRecord(
            user_id=test_user.id,
            date=date.today(),
            consumed_calories=500,
            consumed_protein_g=30.0,
            consumed_fat_g=20.0,
            consumed_carbs_g=60.0,
        )
        test_db.add(record)
        await test_db.flush()

        result = await UserContextService.build_dining_context(test_user.id, test_db)
        assert "calorie_today" in result


@pytest.mark.asyncio
class TestBuildTravelContext:
    async def test_nonexistent_user_returns_empty(self, test_db, mock_retriever):
        result = await UserContextService.build_travel_context(99999, test_db)
        assert result["prompt_snippet"] == ""

    async def test_builds_context_for_user(self, test_db, test_user, mock_retriever):
        result = await UserContextService.build_travel_context(test_user.id, test_db, query_text="trip")
        assert "profile" in result
        assert "prompt_snippet" in result
