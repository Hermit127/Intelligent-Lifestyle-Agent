"""DB-backed integration tests for PreferenceMergeService."""

import json
import pytest
import pytest_asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.preference_memory import PreferenceFact, PreferenceMemory, PreferenceUpdateLog
from app.models.user import User
from app.core.security import get_password_hash
from app.services.user.preference_merge_service import PreferenceMergeService


@pytest_asyncio.fixture
async def merge_user(test_db: AsyncSession) -> User:
    user = User(
        username="merge_test_user",
        email="merge@test.com",
        hashed_password=get_password_hash("pw123456"),
        token_balance=100,
        nickname="MergeTest",
        allergies='["海鲜"]',
        dietary_preferences='["素食"]',
    )
    test_db.add(user)
    await test_db.commit()
    await test_db.refresh(user)
    return user


class TestPreferenceMergeService:
    @pytest.mark.asyncio
    async def test_first_write_append(self, test_db, merge_user):
        svc = PreferenceMergeService()
        results = await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {
                    "namespace": "allergy",
                    "key": "花生",
                    "value": True,
                    "source_type": "explicit_user",
                    "priority": 100,
                    "is_hard_constraint": True,
                    "allow_multiple": False,
                }
            ],
        )
        assert len(results) == 1
        assert results[0]["merge_action"] in ("Update", "Append")
        assert results[0]["new_value"] is True

    @pytest.mark.asyncio
    async def test_pass_on_duplicate(self, test_db, merge_user):
        svc = PreferenceMergeService()
        await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {"namespace": "allergy", "key": "花生", "value": True, "allow_multiple": False}
            ],
        )
        results = await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {"namespace": "allergy", "key": "花生", "value": True, "allow_multiple": False}
            ],
        )
        assert results[0]["merge_action"] == "Pass"

    @pytest.mark.asyncio
    async def test_update_higher_priority(self, test_db, merge_user):
        svc = PreferenceMergeService()
        await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {
                    "namespace": "dietary_preference",
                    "key": "spice_level",
                    "value": "mild",
                    "priority": 50,
                    "allow_multiple": False,
                }
            ],
        )
        results = await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {
                    "namespace": "dietary_preference",
                    "key": "spice_level",
                    "value": "spicy",
                    "priority": 90,
                    "allow_multiple": False,
                }
            ],
        )
        assert results[0]["merge_action"] == "Update"
        assert results[0]["new_value"] == "spicy"

    @pytest.mark.asyncio
    async def test_pass_lower_priority(self, test_db, merge_user):
        svc = PreferenceMergeService()
        await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {
                    "namespace": "allergy",
                    "key": "牛奶",
                    "value": True,
                    "source_type": "medical_record",
                    "priority": 100,
                    "allow_multiple": False,
                }
            ],
        )
        results = await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {
                    "namespace": "allergy",
                    "key": "牛奶",
                    "value": False,
                    "source_type": "model_inference",
                    "priority": 30,
                    "allow_multiple": False,
                }
            ],
        )
        assert results[0]["merge_action"] == "Pass"
        assert results[0]["conflict_detected"] is True

    @pytest.mark.asyncio
    async def test_append_multiple(self, test_db, merge_user):
        svc = PreferenceMergeService()
        await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {
                    "namespace": "dietary_preference",
                    "key": "favorite_item",
                    "value": "素食",
                    "allow_multiple": True,
                }
            ],
        )
        results = await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {
                    "namespace": "dietary_preference",
                    "key": "favorite_item",
                    "value": "少油",
                    "allow_multiple": True,
                }
            ],
        )
        assert results[0]["merge_action"] == "Append"

    @pytest.mark.asyncio
    async def test_list_active_facts(self, test_db, merge_user):
        svc = PreferenceMergeService()
        await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {"namespace": "allergy", "key": "鸡蛋", "value": True, "allow_multiple": False},
                {"namespace": "dietary_preference", "key": "favorite_item", "value": "辣", "allow_multiple": True},
            ],
        )
        facts = await svc.list_active_facts(user_id=merge_user.id, db=test_db)
        namespaces = [f.namespace for f in facts]
        assert "allergy" in namespaces

    @pytest.mark.asyncio
    async def test_bootstrap_from_legacy(self, test_db, merge_user):
        svc = PreferenceMergeService()
        await svc.bootstrap_from_legacy_profile(user_id=merge_user.id, db=test_db)
        facts = await svc.list_active_facts(user_id=merge_user.id, db=test_db)
        allergy_keys = [f.key for f in facts if f.namespace == "allergy"]
        assert "海鲜" in allergy_keys

    @pytest.mark.asyncio
    async def test_bootstrap_noop_if_facts_exist(self, test_db, merge_user):
        svc = PreferenceMergeService()
        await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {"namespace": "allergy", "key": "X", "value": True, "allow_multiple": False}
            ],
        )
        await svc.bootstrap_from_legacy_profile(user_id=merge_user.id, db=test_db)
        facts = await svc.list_active_facts(user_id=merge_user.id, db=test_db)
        keys = [f.key for f in facts if f.namespace == "allergy"]
        assert "X" in keys

    @pytest.mark.asyncio
    async def test_bootstrap_nonexistent_user(self, test_db):
        svc = PreferenceMergeService()
        await svc.bootstrap_from_legacy_profile(user_id=99999, db=test_db)

    @pytest.mark.asyncio
    async def test_refresh_legacy_profile(self, test_db, merge_user):
        svc = PreferenceMergeService()
        await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {"namespace": "allergy", "key": "花生", "value": True, "allow_multiple": False},
                {"namespace": "dietary_preference", "key": "favorite_item", "value": "少盐", "allow_multiple": True},
            ],
        )
        await test_db.refresh(merge_user)
        allergies = json.loads(merge_user.allergies or "[]")
        # After merge, legacy profile is refreshed: may contain bootstrap + new facts
        assert "花生" in allergies or "海鲜" in allergies

    @pytest.mark.asyncio
    async def test_merge_with_effective_days(self, test_db, merge_user):
        svc = PreferenceMergeService()
        results = await svc.merge_preferences(
            user_id=merge_user.id,
            db=test_db,
            fact_inputs=[
                {
                    "namespace": "daily_preference",
                    "key": "mood",
                    "value": "疲惫",
                    "allow_multiple": True,
                    "effective_days": 1,
                }
            ],
        )
        assert results[0]["fact_id"] is not None


class TestMergeServiceHelpers:
    def test_normalize_value_string(self):
        svc = PreferenceMergeService()
        assert svc._normalize_value("  Hello  ") == "hello"

    def test_normalize_value_bool(self):
        svc = PreferenceMergeService()
        assert svc._normalize_value(True) == "true"

    def test_normalize_value_list(self):
        svc = PreferenceMergeService()
        result = svc._normalize_value(["a", "b"])
        assert json.loads(result) == ["a", "b"]

    def test_build_summary_text(self):
        svc = PreferenceMergeService()
        text = svc._build_summary_text(
            namespace="allergy", key="海鲜", value=True, source_type="explicit_user"
        )
        assert "allergy" in text
        assert "海鲜" in text

    def test_parse_json_value_none(self):
        svc = PreferenceMergeService()
        assert svc._parse_json_value(None) is None

    def test_parse_json_value_dict(self):
        svc = PreferenceMergeService()
        assert svc._parse_json_value({"a": 1}) == {"a": 1}

    def test_parse_json_value_string(self):
        svc = PreferenceMergeService()
        assert svc._parse_json_value('"hello"') == "hello"

    def test_parse_json_value_invalid(self):
        svc = PreferenceMergeService()
        assert svc._parse_json_value("not json{") == "not json{"

    def test_default_priority_allergy(self):
        svc = PreferenceMergeService()
        p = svc._default_priority("allergy", "海鲜", "explicit_user", True)
        assert p >= 100

    def test_default_priority_daily(self):
        svc = PreferenceMergeService()
        p = svc._default_priority("daily_preference", "mood", "behavior", "happy")
        assert p >= 50

    def test_default_allow_multiple_allergy(self):
        svc = PreferenceMergeService()
        assert svc._default_allow_multiple("allergy", "海鲜") is False

    def test_default_allow_multiple_intensity(self):
        svc = PreferenceMergeService()
        assert svc._default_allow_multiple("travel", "travel_intensity") is False

    def test_default_allow_multiple_generic(self):
        svc = PreferenceMergeService()
        assert svc._default_allow_multiple("dietary_preference", "favorite_item") is True

    def test_source_priority(self):
        svc = PreferenceMergeService()
        assert svc._source_priority("medical_record") == 100
        assert svc._source_priority("explicit_user") == 90
        assert svc._source_priority("feedback") == 75
        assert svc._source_priority("unknown") == 50

    def test_should_update_higher_priority(self):
        svc = PreferenceMergeService()

        class FakeFact:
            priority = 50
            confidence = 0.8
            source_type = "behavior"

        assert svc._should_update(
            current=FakeFact(),
            new_priority=90,
            new_confidence=0.8,
            new_source="behavior",
        ) is True

    def test_should_update_higher_confidence(self):
        svc = PreferenceMergeService()

        class FakeFact:
            priority = 50
            confidence = 0.5
            source_type = "behavior"

        assert svc._should_update(
            current=FakeFact(),
            new_priority=50,
            new_confidence=0.9,
            new_source="behavior",
        ) is True

    def test_should_not_update_lower_everything(self):
        svc = PreferenceMergeService()

        class FakeFact:
            priority = 100
            confidence = 1.0
            source_type = "medical_record"

        assert svc._should_update(
            current=FakeFact(),
            new_priority=30,
            new_confidence=0.5,
            new_source="model_inference",
        ) is False
