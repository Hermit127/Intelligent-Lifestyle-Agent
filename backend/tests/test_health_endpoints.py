"""
Health endpoints API tests.
Covers: GET/PUT /health/profile, POST /health/calculator,
        GET /health/calories/today, POST /health/calories/track,
        POST /health/meals/confirm, and _json_list helper.
"""
import json
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.calorie_tracking import DailyCalorieRecord
from app.core.security import get_password_hash, create_access_token


# ---------------------------------------------------------------------------
# Helper unit tests
# ---------------------------------------------------------------------------
class TestJsonList:
    def test_none_returns_empty(self):
        from app.api.v1.endpoints.health import _json_list
        assert _json_list(None) == []

    def test_list_passthrough(self):
        from app.api.v1.endpoints.health import _json_list
        assert _json_list(["a", "b"]) == ["a", "b"]

    def test_json_string(self):
        from app.api.v1.endpoints.health import _json_list
        assert _json_list('["x","y"]') == ["x", "y"]

    def test_invalid_json(self):
        from app.api.v1.endpoints.health import _json_list
        assert _json_list("{bad}") == []

    def test_json_non_list(self):
        from app.api.v1.endpoints.health import _json_list
        assert _json_list('"scalar"') == []


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
async def health_user(test_db: AsyncSession) -> User:
    user = User(
        username="healthuser",
        email="health@example.com",
        hashed_password=get_password_hash("password123"),
        token_balance=500,
        nickname="健康用户",
        height_cm=175,
        weight_kg=70,
        gender="male",
        birth_date=date(1995, 6, 15),
        activity_level="moderate",
        target_calories=2200,
        health_goals=json.dumps(["控糖", "减脂"], ensure_ascii=False),
        medical_restrictions=json.dumps(["高血压"], ensure_ascii=False),
        forbidden_foods=json.dumps(["花生"], ensure_ascii=False),
    )
    test_db.add(user)
    await test_db.commit()
    await test_db.refresh(user)
    return user


@pytest.fixture
def health_headers(health_user: User) -> dict:
    token = create_access_token(data={"sub": str(health_user.id)})
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# GET /health/profile
# ---------------------------------------------------------------------------
class TestGetHealthProfile:
    @pytest.mark.asyncio
    async def test_success_full_profile(
        self, client: AsyncClient, health_user: User, health_headers: dict
    ):
        resp = await client.get("/api/v1/health/profile", headers=health_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["height_cm"] == 175
        assert data["weight_kg"] == 70
        assert data["gender"] == "male"
        assert data["bmi"] is not None
        assert data["bmr"] is not None
        assert data["tdee"] is not None
        assert data["age"] is not None
        assert data["health_goals"] == ["控糖", "减脂"]
        assert data["forbidden_foods"] == ["花生"]

    @pytest.mark.asyncio
    async def test_minimal_profile(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        resp = await client.get("/api/v1/health/profile", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["bmi"] is None
        assert data["bmr"] is None

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.get("/api/v1/health/profile")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# PUT /health/profile
# ---------------------------------------------------------------------------
class TestUpdateHealthProfile:
    @pytest.mark.asyncio
    async def test_update_basic_fields(
        self, client: AsyncClient, health_user: User, health_headers: dict
    ):
        resp = await client.put(
            "/api/v1/health/profile",
            json={"height_cm": 180, "weight_kg": 75},
            headers=health_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["height_cm"] == 180
        assert data["weight_kg"] == 75

    @pytest.mark.asyncio
    async def test_update_birth_date(
        self, client: AsyncClient, health_user: User, health_headers: dict
    ):
        resp = await client.put(
            "/api/v1/health/profile",
            json={"birth_date": "2000-01-01"},
            headers=health_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["birth_date"] == "2000-01-01"

    @pytest.mark.asyncio
    async def test_invalid_birth_date(
        self, client: AsyncClient, health_user: User, health_headers: dict
    ):
        resp = await client.put(
            "/api/v1/health/profile",
            json={"birth_date": "not-a-date"},
            headers=health_headers,
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_update_json_fields(
        self, client: AsyncClient, health_user: User, health_headers: dict
    ):
        resp = await client.put(
            "/api/v1/health/profile",
            json={
                "health_goals": ["增肌"],
                "medical_restrictions": ["糖尿病"],
                "forbidden_foods": ["虾"],
            },
            headers=health_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["health_goals"] == ["增肌"]
        assert data["medical_restrictions"] == ["糖尿病"]
        assert data["forbidden_foods"] == ["虾"]

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.put("/api/v1/health/profile", json={"height_cm": 180})
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /health/calculator
# ---------------------------------------------------------------------------
class TestCalorieCalculator:
    @pytest.mark.asyncio
    async def test_success(self, client: AsyncClient, auth_headers: dict):
        resp = await client.post(
            "/api/v1/health/calculator",
            json={
                "height_cm": 175,
                "weight_kg": 70,
                "gender": "male",
                "age": 30,
                "activity_level": "moderate",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "bmr" in data
        assert "tdee" in data
        assert "bmi" in data
        assert "bmi_category" in data
        assert "recommended_calories" in data
        assert "activity_description" in data

    @pytest.mark.asyncio
    async def test_validation_error(self, client: AsyncClient, auth_headers: dict):
        resp = await client.post(
            "/api/v1/health/calculator",
            json={"height_cm": 10, "weight_kg": 5, "gender": "male", "age": 0, "activity_level": "moderate"},
            headers=auth_headers,
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# GET /health/calories/today
# ---------------------------------------------------------------------------
class TestGetTodayCalories:
    @pytest.mark.asyncio
    async def test_success_with_record(
        self,
        client: AsyncClient,
        health_user: User,
        health_headers: dict,
        test_db: AsyncSession,
    ):
        record = DailyCalorieRecord(
            user_id=health_user.id,
            date=date.today(),
            bmr=1700,
            tdee=2600,
            target_calories=2200,
            consumed_calories=800,
            remaining_calories=1400,
        )
        test_db.add(record)
        await test_db.commit()

        resp = await client.get("/api/v1/health/calories/today", headers=health_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["consumed_calories"] == 800
        assert data["target_calories"] == 2200

    @pytest.mark.asyncio
    async def test_no_record_creates_one(
        self,
        client: AsyncClient,
        health_user: User,
        health_headers: dict,
    ):
        resp = await client.get("/api/v1/health/calories/today", headers=health_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["date"] == str(date.today())

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.get("/api/v1/health/calories/today")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /health/calories/track
# ---------------------------------------------------------------------------
class TestTrackCalories:
    @pytest.mark.asyncio
    async def test_track_estimated(
        self,
        client: AsyncClient,
        health_user: User,
        health_headers: dict,
        test_db: AsyncSession,
    ):
        record = DailyCalorieRecord(
            user_id=health_user.id,
            date=date.today(),
            target_calories=2200,
            consumed_calories=0,
            remaining_calories=2200,
        )
        test_db.add(record)
        await test_db.commit()

        resp = await client.post(
            "/api/v1/health/calories/track",
            json={
                "consumed_calories": 500,
                "protein_g": 25.0,
                "carbs_g": 60.0,
                "fat_g": 15.0,
                "nutrition_precision": "estimated",
            },
            headers=health_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["consumed_calories"] == 500
        assert data["estimated_calories_total"] == 500
        assert data["estimated_entry_count"] == 1
        assert data["exact_entry_count"] == 0

    @pytest.mark.asyncio
    async def test_track_exact(
        self,
        client: AsyncClient,
        health_user: User,
        health_headers: dict,
        test_db: AsyncSession,
    ):
        record = DailyCalorieRecord(
            user_id=health_user.id,
            date=date.today(),
            target_calories=2200,
            consumed_calories=0,
            remaining_calories=2200,
        )
        test_db.add(record)
        await test_db.commit()

        resp = await client.post(
            "/api/v1/health/calories/track",
            json={"consumed_calories": 300, "nutrition_precision": "exact"},
            headers=health_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["exact_calories_total"] == 300
        assert data["exact_entry_count"] == 1

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/health/calories/track",
            json={"consumed_calories": 100},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /health/meals/confirm
# ---------------------------------------------------------------------------
class TestConfirmMealRecord:
    @pytest.mark.asyncio
    async def test_success(
        self,
        client: AsyncClient,
        health_user: User,
        health_headers: dict,
        test_db: AsyncSession,
    ):
        mock_result = {
            "meal_record": {
                "id": 1,
                "user_id": health_user.id,
                "meal_type": "lunch",
                "meal_time": datetime.now(timezone.utc).isoformat(),
                "dishes": [],
                "total_calories": 600,
                "protein_g": 30,
                "carbs_g": 70,
                "fat_g": 20,
                "fiber_g": 5,
                "sodium_mg": 800,
                "sugar_g": 10,
                "nutrition_precision": "estimated",
                "nutrition_source": "menu_analysis",
                "budget": None,
                "actual_cost": None,
                "notes": None,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        }

        with patch(
            "app.services.health.meal_logging_service.MealLoggingService"
        ) as MockService:
            instance = MockService.return_value
            instance.confirm_meal = AsyncMock(return_value=mock_result)

            resp = await client.post(
                "/api/v1/health/meals/confirm",
                json={
                    "meal_type": "lunch",
                    "dishes": [{"name": "宫保鸡丁", "quantity": 1, "unit": "份"}],
                },
                headers=health_headers,
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["meal_type"] == "lunch"
        assert data["total_calories"] == 600
