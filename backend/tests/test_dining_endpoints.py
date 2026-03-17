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

    def scalar_one_or_none(self):
        return self._values[0] if self._values else None


class FakeAsyncSession:
    def __init__(self, user: FakeUser | None = None, analyses=None):
        self._user = user
        self._analyses = analyses or []
        self.added = []
        self.committed = False
        self._execute_calls = 0

    async def execute(self, _query):
        self._execute_calls += 1
        q = str(_query).lower()

        # 历史记录查询
        if "menu_analys" in q:
            return _ScalarsResult(self._analyses)

        # 每日状态查询
        if "daily_status" in q:
            return _ScalarsResult([])

        # 用户查询（endpoint 与 UserContextService 都会查）
        if "user" in q and self._user is not None:
            return _ScalarResult(self._user)

        # 回退：仅用于 history 用例
        if self._analyses and self._user is None:
            return _ScalarsResult(self._analyses)

        if self._user is not None:
            return _ScalarResult(self._user)

        # 每日状态等其他查询返回空集合
        return _ScalarsResult([])

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        self.committed = True


class FakeDiningService:
    def __init__(self, *args, **kwargs):
        pass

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


async def _fake_build_dining_context(_user_id, _db):
    return {"prompt_snippet": ""}


async def _fake_from_user_config(_user_id, _db):
    return None


@pytest.mark.asyncio
async def test_recognize_menu_deducts_tokens_and_saves_records(monkeypatch):
    # monkeypatch 掉 endpoint 内部 new DiningService()
    import app.api.v1.endpoints.dining as dining_endpoint

    monkeypatch.setattr(dining_endpoint, "DiningService", FakeDiningService)
    monkeypatch.setattr(
        dining_endpoint.UserContextService,
        "build_dining_context",
        staticmethod(_fake_build_dining_context),
    )
    monkeypatch.setattr(
        dining_endpoint.DeepSeekClient,
        "from_user_config",
        staticmethod(_fake_from_user_config),
    )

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
    monkeypatch.setattr(
        dining_endpoint.UserContextService,
        "build_dining_context",
        staticmethod(_fake_build_dining_context),
    )
    monkeypatch.setattr(
        dining_endpoint.DeepSeekClient,
        "from_user_config",
        staticmethod(_fake_from_user_config),
    )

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
