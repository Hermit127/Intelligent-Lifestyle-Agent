"""Tests for LearningSessionService async methods with mocked DB."""

import json
import pytest
from datetime import date, datetime, timezone
from typing import Any, Dict
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import HTTPException

from app.constants.modes import UnifiedMode
from app.schemas.common.planning import (
    PlanningPayload,
    PlanningSection,
    PlanningItem,
    PlanningMetric,
    ValidationCheck,
)
from app.schemas.common.reasoning import ReasoningPayload, ReasoningLayer
from app.schemas.learning import LearningDomain, LearningStage
from app.services.learning.session_service import LearningSessionService


def _make_planning(**kwargs) -> PlanningPayload:
    defaults = dict(
        domain="travel",
        mode="standard",
        sections=[
            PlanningSection(
                key="itinerary",
                title="行程安排",
                items=[
                    PlanningItem(
                        title="西湖公园",
                        subtitle="风景名胜",
                        item_type="attraction",
                    ),
                ],
            ),
        ],
        validation_checks=[
            ValidationCheck(
                key="weather_conflict",
                label="天气冲突检查",
                status="passed",
                source="weather_api",
                detail="暂无天气冲突",
            ),
            ValidationCheck(
                key="route_timeout",
                label="路线超时检查",
                status="passed",
                source="route_api",
                detail="路线合理",
            ),
        ],
    )
    defaults.update(kwargs)
    return PlanningPayload(**defaults)


def _make_reasoning(**kwargs) -> ReasoningPayload:
    defaults = dict(
        mode="standard",
        granularity="compact",
        layers={
            LearningStage.REQUIREMENT_ANALYSIS.value: ReasoningLayer(
                title="需求分析", summary="用户需要旅游规划",
            ),
            LearningStage.DECISION_MAKING.value: ReasoningLayer(
                title="决策生成", summary="根据偏好推荐西湖",
            ),
            LearningStage.VALIDATION.value: ReasoningLayer(
                title="校验", summary="所有校验通过",
            ),
        },
    )
    defaults.update(kwargs)
    return ReasoningPayload(**defaults)


def _make_session(*, session_id=1, domain="travel", mode="standard",
                  stage=LearningStage.REQUIREMENT_ANALYSIS.value):
    planning = _make_planning()
    reasoning = _make_reasoning()
    session = MagicMock()
    session.id = session_id
    session.user_id = 1
    session.domain = domain
    session.mode = mode
    session.current_stage = stage
    session.follow_up_points = "[]"
    session.confirmed_constraints = "{}"
    session.task_payload = json.dumps({"destination": "杭州", "total_days": 2})
    session.planning_snapshot = json.dumps(planning.model_dump(mode="json"))
    session.reasoning_snapshot = json.dumps(reasoning.model_dump(mode="json"))
    session.last_validation_result = json.dumps({
        "validation_checks": [], "failed_checks": [], "needs_replan": False,
    })
    session.created_at = datetime.now(timezone.utc).replace(tzinfo=None)
    session.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    return session


def _mock_db_for_session(session):
    fake_result = MagicMock()
    fake_result.scalar_one_or_none.return_value = session
    db = AsyncMock()
    db.execute = AsyncMock(return_value=fake_result)
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    return db


@pytest.mark.asyncio
class TestStartSession:
    @patch("app.services.learning.session_service.LearningSessionService._run_domain_task")
    async def test_start_travel_session(self, mock_task):
        planning = _make_planning()
        reasoning = _make_reasoning()
        mock_task.return_value = {
            "planning": planning.model_dump(mode="json"),
            "reasoning": reasoning.model_dump(mode="json"),
        }

        db = AsyncMock()
        db.add = MagicMock()
        db.commit = AsyncMock()

        async def fake_refresh(obj):
            obj.id = 10
        db.refresh = AsyncMock(side_effect=fake_refresh)

        result = await LearningSessionService.start_session(
            user_id=1,
            db=db,
            domain=LearningDomain.TRAVEL,
            task_payload={"destination": "杭州", "total_days": 2},
            mode="standard",
        )

        assert "session" in result
        assert "state" in result
        db.commit.assert_awaited_once()


@pytest.mark.asyncio
class TestNextStep:
    async def test_next_step(self):
        session = _make_session()
        db = _mock_db_for_session(session)

        result = await LearningSessionService.next_step(
            user_id=1, db=db, session_id=1,
        )

        assert "current_layer" in result
        assert result["current_layer"] == LearningStage.REQUIREMENT_ANALYSIS.value
        db.commit.assert_awaited_once()

    async def test_next_step_cycles_stages(self):
        session = _make_session(stage=LearningStage.VALIDATION.value)
        db = _mock_db_for_session(session)

        result = await LearningSessionService.next_step(
            user_id=1, db=db, session_id=1,
        )
        assert result["current_layer"] == LearningStage.VALIDATION.value

    async def test_session_not_found(self):
        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = None
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        with pytest.raises(HTTPException) as exc_info:
            await LearningSessionService.next_step(user_id=1, db=db, session_id=999)
        assert exc_info.value.status_code == 404


@pytest.mark.asyncio
class TestAskWhy:
    @patch("app.services.learning.session_service.GIERPipeline")
    @patch("app.services.learning.session_service.DeepSeekClient")
    async def test_ask_why_rain_question(self, MockDS, MockGIER):
        session = _make_session()
        db = _mock_db_for_session(session)

        mock_ds_instance = MagicMock()
        MockDS.from_user_config = AsyncMock(return_value=mock_ds_instance)
        mock_pipeline = MagicMock()
        mock_pipeline.run = AsyncMock(return_value=MagicMock(
            final_text="下雨时切换室内方案",
            model_dump=MagicMock(return_value={"enabled": False}),
        ))
        MockGIER.for_scene.return_value = mock_pipeline

        result = await LearningSessionService.ask_why(
            user_id=1, db=db, session_id=1,
            question="如果下雨怎么办？",
            target_option=None,
        )

        assert "answer" in result
        assert "cited_layers" in result
        assert LearningStage.VALIDATION.value in result["cited_layers"]

    @patch("app.services.learning.session_service.GIERPipeline")
    @patch("app.services.learning.session_service.DeepSeekClient")
    async def test_ask_why_not_recommended(self, MockDS, MockGIER):
        session = _make_session()
        db = _mock_db_for_session(session)

        mock_ds_instance = MagicMock()
        MockDS.from_user_config = AsyncMock(return_value=mock_ds_instance)
        mock_pipeline = MagicMock()
        mock_pipeline.run = AsyncMock(return_value=MagicMock(
            final_text="因为风险评估结果",
            model_dump=MagicMock(return_value={"enabled": False}),
        ))
        MockGIER.for_scene.return_value = mock_pipeline

        result = await LearningSessionService.ask_why(
            user_id=1, db=db, session_id=1,
            question="为什么不推荐灵隐寺？",
            target_option="灵隐寺",
        )

        assert "answer" in result
        assert LearningStage.DECISION_MAKING.value in result["cited_layers"]

    @patch("app.services.learning.session_service.GIERPipeline")
    @patch("app.services.learning.session_service.DeepSeekClient")
    async def test_ask_why_walk_too_much(self, MockDS, MockGIER):
        session = _make_session()
        db = _mock_db_for_session(session)

        mock_ds_instance = MagicMock()
        MockDS.from_user_config = AsyncMock(return_value=mock_ds_instance)
        mock_pipeline = MagicMock()
        mock_pipeline.run = AsyncMock(return_value=MagicMock(
            final_text="会减少步行距离",
            model_dump=MagicMock(return_value={"enabled": False}),
        ))
        MockGIER.for_scene.return_value = mock_pipeline

        result = await LearningSessionService.ask_why(
            user_id=1, db=db, session_id=1,
            question="走太多路了",
            target_option=None,
        )

        assert "answer" in result
        assert LearningStage.REQUIREMENT_ANALYSIS.value in result["cited_layers"]

    @patch("app.services.learning.session_service.GIERPipeline")
    @patch("app.services.learning.session_service.DeepSeekClient")
    async def test_ask_why_generic_question(self, MockDS, MockGIER):
        session = _make_session()
        db = _mock_db_for_session(session)

        mock_ds_instance = MagicMock()
        MockDS.from_user_config = AsyncMock(return_value=mock_ds_instance)
        mock_pipeline = MagicMock()
        mock_pipeline.run = AsyncMock(return_value=MagicMock(
            final_text="综合解释",
            model_dump=MagicMock(return_value={"enabled": False}),
        ))
        MockGIER.for_scene.return_value = mock_pipeline

        result = await LearningSessionService.ask_why(
            user_id=1, db=db, session_id=1,
            question="为什么这样安排？",
            target_option=None,
        )

        assert "answer" in result


@pytest.mark.asyncio
class TestConfirmConstraint:
    async def test_confirm_walk_constraint(self):
        session = _make_session()
        db = _mock_db_for_session(session)

        result = await LearningSessionService.confirm_constraint(
            user_id=1, db=db, session_id=1,
            constraint_key="少走路",
            constraint_value=True,
            note="腿不方便",
        )

        assert "confirmed_constraints" in result
        assert "少走路" in result["confirmed_constraints"]
        assert "少走路" in result["suggested_action"]

    async def test_confirm_budget_constraint(self):
        session = _make_session()
        db = _mock_db_for_session(session)

        result = await LearningSessionService.confirm_constraint(
            user_id=1, db=db, session_id=1,
            constraint_key="预算",
            constraint_value=500,
            note=None,
        )

        assert "预算" in result["suggested_action"]

    async def test_confirm_rain_constraint(self):
        session = _make_session()
        db = _mock_db_for_session(session)

        result = await LearningSessionService.confirm_constraint(
            user_id=1, db=db, session_id=1,
            constraint_key="天气",
            constraint_value="下雨",
            note=None,
        )

        assert "天气" in result["suggested_action"] or "雨" in result["suggested_action"]

    async def test_confirm_generic_constraint(self):
        session = _make_session()
        db = _mock_db_for_session(session)

        result = await LearningSessionService.confirm_constraint(
            user_id=1, db=db, session_id=1,
            constraint_key="特殊需求",
            constraint_value="无障碍设施",
            note=None,
        )

        assert "约束已记录" in result["suggested_action"]


@pytest.mark.asyncio
class TestReplan:
    @patch("app.services.learning.session_service.LearningSessionService._run_domain_task")
    async def test_replan_success(self, mock_task):
        planning = _make_planning()
        reasoning = _make_reasoning()
        mock_task.return_value = {
            "planning": planning.model_dump(mode="json"),
            "reasoning": reasoning.model_dump(mode="json"),
        }

        session = _make_session()
        db = _mock_db_for_session(session)

        result = await LearningSessionService.replan(
            user_id=1, db=db, session_id=1,
            extra_constraints={"少走路": True},
        )

        assert "session" in result
        assert "state" in result


class TestApplyConstraints:
    def test_travel_walk_constraint(self):
        result = LearningSessionService._apply_constraints(
            domain=LearningDomain.TRAVEL,
            task_payload={"destination": "杭州", "preferences": []},
            constraints={"少走路": True},
        )
        assert "低强度" in result["preferences"] or "少走路" in result["preferences"]

    def test_travel_rain_constraint(self):
        result = LearningSessionService._apply_constraints(
            domain=LearningDomain.TRAVEL,
            task_payload={"destination": "杭州", "preferences": ["休闲"]},
            constraints={"weather": "rain"},
        )
        assert result.get("plan_type") == "rainy"

    def test_dining_budget_constraint(self):
        result = LearningSessionService._apply_constraints(
            domain=LearningDomain.DINING,
            task_payload={"image_base64": "xxx"},
            constraints={"meal_budget": 100, "target_calories": 600},
        )
        assert result["meal_budget"] == 100
        assert result["target_calories"] == 600

    def test_dining_allergy_constraint(self):
        result = LearningSessionService._apply_constraints(
            domain=LearningDomain.DINING,
            task_payload={"image_base64": "xxx"},
            constraints={"过敏原": "花生"},
        )
        assert "花生" in result["user_tags"]


class TestNormalizeDiningDailyStatus:
    def test_dict_passthrough(self):
        payload = {"daily_status": {"status_list": ["运动日"], "mood": "good"}}
        result = LearningSessionService._normalize_dining_daily_status(payload)
        assert result == {"status_list": ["运动日"], "mood": "good"}

    def test_none_status(self):
        result = LearningSessionService._normalize_dining_daily_status({})
        assert result is None

    def test_from_mood_field(self):
        result = LearningSessionService._normalize_dining_daily_status({"mood": "happy"})
        assert result is not None
        assert result["mood"] == "happy"


class TestParseIntAndDate:
    def test_parse_int(self):
        assert LearningSessionService._parse_int(42) == 42
        assert LearningSessionService._parse_int("100") == 100
        assert LearningSessionService._parse_int(None) is None
        assert LearningSessionService._parse_int("") is None
        assert LearningSessionService._parse_int("abc") is None

    def test_parse_date(self):
        assert LearningSessionService._parse_date(None) is None
        assert LearningSessionService._parse_date(date(2025, 5, 1)) == date(2025, 5, 1)
        assert LearningSessionService._parse_date("2025-05-01") == date(2025, 5, 1)
        assert LearningSessionService._parse_date("invalid") is None
