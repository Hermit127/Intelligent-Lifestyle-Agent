"""Tests for PreferenceRetriever with mocked DB and embedding services."""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.rag.retriever import PreferenceRetriever


def _make_fake_fact(*, fact_id=1, namespace="allergy", key="花生", value="true",
                    priority=90, source_type="explicit_user", is_hard=True,
                    allow_multiple=False, effective_until=None):
    fact = MagicMock()
    fact.id = fact_id
    fact.namespace = namespace
    fact.key = key
    fact.value_json = value
    fact.normalized_value = key
    fact.summary_text = f"{namespace}: {key}"
    fact.priority = priority
    fact.source_type = source_type
    fact.is_hard_constraint = is_hard
    fact.allow_multiple = allow_multiple
    fact.effective_until = effective_until
    fact.is_active = True
    fact.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    return fact


class TestResolveConstraints:
    def test_basic_resolution(self):
        retriever = PreferenceRetriever.__new__(PreferenceRetriever)
        facts = [
            _make_fake_fact(fact_id=1, namespace="allergy", key="花生", priority=90, is_hard=True),
            _make_fake_fact(fact_id=2, namespace="taste", key="辣", priority=50, is_hard=False),
        ]
        constraints = retriever.resolve_constraints(facts, domain="dining")
        assert len(constraints) == 2
        assert constraints[0]["is_hard_constraint"] is True
        assert constraints[0]["domain"] == "dining"

    def test_exclusive_key_dedup(self):
        retriever = PreferenceRetriever.__new__(PreferenceRetriever)
        f1 = _make_fake_fact(fact_id=1, namespace="allergy", key="花生", priority=90)
        f2 = _make_fake_fact(fact_id=2, namespace="allergy", key="花生", priority=80)
        constraints = retriever.resolve_constraints([f1, f2], domain="dining")
        assert len(constraints) == 1

    def test_allow_multiple(self):
        retriever = PreferenceRetriever.__new__(PreferenceRetriever)
        f1 = _make_fake_fact(fact_id=1, namespace="taste", key="辣", priority=80, allow_multiple=True)
        f2 = _make_fake_fact(fact_id=2, namespace="taste", key="辣", priority=70, allow_multiple=True)
        constraints = retriever.resolve_constraints([f1, f2], domain="dining")
        assert len(constraints) == 2


class TestSourcePriority:
    def test_priorities(self):
        retriever = PreferenceRetriever.__new__(PreferenceRetriever)
        assert retriever._source_priority("medical_record") == 100
        assert retriever._source_priority("explicit_user") == 90
        assert retriever._source_priority("behavior") == 60
        assert retriever._source_priority("unknown") == 50
        assert retriever._source_priority(None) == 50


class TestSafeJsonLoad:
    def test_none(self):
        retriever = PreferenceRetriever.__new__(PreferenceRetriever)
        assert retriever._safe_json_load(None) is None

    def test_dict(self):
        retriever = PreferenceRetriever.__new__(PreferenceRetriever)
        assert retriever._safe_json_load({"a": 1}) == {"a": 1}

    def test_list(self):
        retriever = PreferenceRetriever.__new__(PreferenceRetriever)
        assert retriever._safe_json_load([1, 2]) == [1, 2]

    def test_json_string(self):
        retriever = PreferenceRetriever.__new__(PreferenceRetriever)
        assert retriever._safe_json_load('["花生"]') == ["花生"]

    def test_invalid_json(self):
        retriever = PreferenceRetriever.__new__(PreferenceRetriever)
        assert retriever._safe_json_load("not json") == "not json"

    def test_bool_passthrough(self):
        retriever = PreferenceRetriever.__new__(PreferenceRetriever)
        assert retriever._safe_json_load(True) is True


@pytest.mark.asyncio
class TestRetrieve:
    @patch("app.services.rag.retriever.PreferenceMergeService")
    async def test_full_retrieve_flow(self, MockMerge):
        retriever = PreferenceRetriever.__new__(PreferenceRetriever)
        retriever.embedding_service = MagicMock()
        retriever.embedding_service.embed_text = AsyncMock(return_value=[0.1, 0.2, 0.3])
        retriever.vector_store = MagicMock()
        retriever.vector_store.query = AsyncMock(return_value=[
            {"collection": "preference_facts", "document_key": "fact:1",
             "content": "花生过敏", "score": 0.95, "source": "preference_facts", "metadata": {}},
            {"collection": "travel_history", "document_key": "travel:1",
             "content": "北京之旅", "score": 0.80, "source": "travel_history", "metadata": {}},
            {"collection": "dining_history", "document_key": "dining:1",
             "content": "川菜", "score": 0.70, "source": "dining_history", "metadata": {}},
            {"collection": "feedback", "document_key": "feedback:1",
             "content": "偏好辣", "score": 0.60, "source": "feedback", "metadata": {}},
        ])
        retriever.vector_store.upsert_document = AsyncMock()
        retriever.vector_store.delete_missing_documents = AsyncMock()

        merge_instance = MagicMock()
        merge_instance.bootstrap_from_legacy_profile = AsyncMock()
        MockMerge.return_value = merge_instance

        fact = _make_fake_fact()

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [fact]
        fake_result = MagicMock()
        fake_result.scalars.return_value = scalars_mock

        empty_scalars = MagicMock()
        empty_scalars.all.return_value = []
        empty_result = MagicMock()
        empty_result.scalars.return_value = empty_scalars

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            fake_result,   # _get_active_facts for _sync_preference_facts
            empty_result,  # _sync_travel_history
            empty_result,  # _sync_dining_history
            empty_result,  # _sync_feedback
            fake_result,   # _get_active_facts in retrieve
        ])

        result = await retriever.retrieve(
            user_id=1, db=db, query_text="推荐川菜", domain="dining",
        )

        assert "preference_hits" in result
        assert "history_hits" in result
        assert "feedback_hits" in result
        assert "resolved_constraints" in result
        assert len(result["preference_hits"]) == 1
        assert len(result["history_hits"]) == 2
