import json
from dataclasses import dataclass
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.api.v1.endpoints.dining import get_analysis_history, recognize_menu
from app.schemas.dining import MenuRecognitionRequest
from app.core.config import settings


@dataclass
class FakeUser:
    id: int
    token_balance: int
    allergies: str | None = None
    dietary_preferences: str | None = None


@dataclass
class FakeMenuAnalysis:
    id: int
    dishes: str | None
    recommendations: str | None
    allergy_warnings: str | None
    tokens_used: int
    created_at: datetime


class _ScalarResult:
    def __init__(self, value):
        self._value = value

    def scalar_one_or_none(self):
        return self._value


class _Scalars:
    def __init__(self, values):
        self._values = values

    def all(self):
        return list(self._values)

    def first(self):
        return self._values[0] if self._values else None


class _ScalarsResult:
    def __init__(self, values):
        self._values = values

    def scalars(self):
        return _Scalars(self._values)


class FakeAsyncSession:
    def __init__(self, user: FakeUser | None = None, analyses=None):
        self._user = user
        self._analyses = analyses or []
        self.added = []
        self.committed = False
        self._execute_calls = 0

    async def execute(self, _query):
        self._execute_calls += 1
        # recognize_menu() 会先查 User；get_analysis_history() 会查 MenuAnalysis 列表
        if self._execute_calls == 1 and self._user is not None:
            return _ScalarResult(self._user)
        return _ScalarsResult(self._analyses)

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        self.committed = True


class FakeDiningService:
    async def recognize_and_analyze(
        self,
        image_base64: str,
        user_allergies=None,
        user_tags=None,
        dietary_preferences=None,
        learning_mode=False,
        daily_status=None,
        recommendation_mode="balanced",
        meal_budget=None,
        target_calories=None,
        **kwargs,
    ):
        # 返回结构必须与 endpoint 契约一致
        dishes = [
            {
                "name": "宫保鸡丁",
                "category": "热菜",
                "price": "¥38",
                "description": "经典川菜",
                "estimated_calories": 520,
                "ingredients": ["鸡肉", "花生"],
                "allergens": ["花生"],
                "tags": ["高蛋白"],
            }
        ]
        warnings = [{"dish_name": "宫保鸡丁", "allergens": ["花生"], "severity": "high"}]
        recommendations = dishes
        return {
            "dishes": dishes,
            "recommendations": recommendations,
            "warnings": warnings,
            "dishes_json": json.dumps(dishes, ensure_ascii=False),
            "recommendations_json": json.dumps(recommendations, ensure_ascii=False),
            "warnings_json": json.dumps(warnings, ensure_ascii=False),
        }


@pytest.mark.asyncio
async def test_recognize_menu_deducts_tokens_and_saves_records(monkeypatch):
    # monkeypatch 掉 endpoint 内部 new DiningService()
    import app.api.v1.endpoints.dining as dining_endpoint

    monkeypatch.setattr(dining_endpoint, "DiningService", FakeDiningService)

    user = FakeUser(id=1, token_balance=100, allergies=json.dumps(["花生"]))
    db = FakeAsyncSession(user=user)

    request = MenuRecognitionRequest(image_base64="ZmFrZV9pbWFnZV9iYXNlNjQ=", user_tags=["高蛋白"])

    resp = await recognize_menu(request=request, user_id=user.id, db=db)

    assert resp.success is True
    assert resp.tokens_used == settings.TOKEN_MENU_RECOGNITION
    assert resp.remaining_balance == 100 - settings.TOKEN_MENU_RECOGNITION

    # user 扣费
    assert user.token_balance == 100 - settings.TOKEN_MENU_RECOGNITION

    # 保存了 TokenRecord + MenuAnalysis
    assert len(db.added) == 2
    assert db.committed is True


@pytest.mark.asyncio
async def test_recognize_menu_insufficient_tokens(monkeypatch):
    import app.api.v1.endpoints.dining as dining_endpoint

    monkeypatch.setattr(dining_endpoint, "DiningService", FakeDiningService)

    user = FakeUser(id=1, token_balance=0, allergies=None)
    db = FakeAsyncSession(user=user)

    request = MenuRecognitionRequest(image_base64="ZmFrZQ==", user_tags=None)

    with pytest.raises(HTTPException) as exc:
        await recognize_menu(request=request, user_id=user.id, db=db)

    assert exc.value.status_code == 402


@pytest.mark.asyncio
async def test_get_analysis_history_parses_json():
    analyses = [
        FakeMenuAnalysis(
            id=1,
            dishes=json.dumps([{"name": "A"}], ensure_ascii=False),
            recommendations=json.dumps([{"name": "B"}], ensure_ascii=False),
            allergy_warnings=json.dumps([
                {"dish_name": "A", "allergens": ["X"], "severity": "high"}
            ], ensure_ascii=False),
            tokens_used=10,
            created_at=datetime.now(timezone.utc),
        )
    ]
    db = FakeAsyncSession(user=None, analyses=analyses)

    history = await get_analysis_history(limit=10, user_id=1, db=db)

    assert len(history) == 1
    assert history[0]["id"] == 1
    assert history[0]["dishes"][0]["name"] == "A"
    assert history[0]["recommendations"][0]["name"] == "B"
    assert history[0]["allergy_warnings"][0]["dish_name"] == "A"
