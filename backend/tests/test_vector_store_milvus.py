"""Integration tests: VectorStore with a REAL Milvus instance.

Skipped automatically when Milvus is unreachable (e.g. Apple Silicon Mac).
Runs in CI on x86 Linux where Milvus is available.
"""

import json
import logging
import pytest
from unittest.mock import AsyncMock, MagicMock

from app.services.rag.vector_store import (
    VectorStore,
    _ensure_connection,
    _collection_name,
    _milvus_available,
)

logger = logging.getLogger(__name__)

_MILVUS_REACHABLE = _ensure_connection()

pytestmark = pytest.mark.skipif(
    not _MILVUS_REACHABLE,
    reason="Milvus not reachable — skipping integration tests",
)

_TEST_USER_ID = 99999
_DIM = 128


def _make_embedding(seed_index: int = 0) -> list[float]:
    vec = [0.0] * _DIM
    vec[seed_index % _DIM] = 1.0
    return vec


def _stub_db():
    """Minimal async db mock — Milvus tests don't need real SQL."""
    fake_result = MagicMock()
    fake_result.scalar_one_or_none.return_value = None
    scalars_mock = MagicMock()
    scalars_mock.all.return_value = []
    fake_result.scalars.return_value = scalars_mock

    db = AsyncMock()
    db.execute = AsyncMock(return_value=fake_result)
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.delete = AsyncMock()
    return db


def _cleanup_collection(user_id: int, collection: str):
    """Drop the test collection from Milvus if it exists."""
    if not _milvus_available:
        return
    try:
        from pymilvus import utility
        col_name = _collection_name(user_id, collection)
        if utility.has_collection(col_name):
            utility.drop_collection(col_name)
    except Exception:
        pass


@pytest.mark.asyncio
class TestMilvusUpsertAndQuery:
    """Verify that data written to Milvus can be queried back."""

    COLLECTION = "milvus_integ_upsert"

    @pytest.fixture(autouse=True)
    def setup_and_teardown(self):
        _cleanup_collection(_TEST_USER_ID, self.COLLECTION)
        yield
        _cleanup_collection(_TEST_USER_ID, self.COLLECTION)

    async def test_upsert_then_query_returns_result(self):
        vs = VectorStore()
        db = _stub_db()
        embedding = _make_embedding(0)

        await vs.upsert_document(
            db=db,
            user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="integ_doc_1",
            content="Milvus集成测试内容",
            embedding=embedding,
            metadata={"source": "integration_test"},
        )

        results = vs._query_milvus(
            user_id=_TEST_USER_ID,
            collections=[self.COLLECTION],
            query_embedding=embedding,
            top_k=5,
        )

        assert len(results) >= 1, "Milvus should return at least 1 result"
        assert results[0]["content"] == "Milvus集成测试内容"
        assert results[0]["score"] > 0.99
        meta = results[0].get("metadata", {})
        assert meta.get("source") == "integration_test"
        logger.info("✅ Milvus upsert+query passed, score=%.4f", results[0]["score"])

    async def test_upsert_overwrites_existing_key(self):
        vs = VectorStore()
        db = _stub_db()
        embedding = _make_embedding(1)

        await vs.upsert_document(
            db=db,
            user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="overwrite_doc",
            content="version_1",
            embedding=embedding,
        )

        await vs.upsert_document(
            db=db,
            user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="overwrite_doc",
            content="version_2",
            embedding=embedding,
        )

        results = vs._query_milvus(
            user_id=_TEST_USER_ID,
            collections=[self.COLLECTION],
            query_embedding=embedding,
            top_k=10,
        )

        contents = [r["content"] for r in results]
        assert "version_2" in contents
        v1_count = contents.count("version_1")
        assert v1_count == 0, "Old version should be replaced"
        logger.info("✅ Milvus overwrite test passed")

    async def test_query_nonexistent_collection_returns_empty(self):
        vs = VectorStore()
        results = vs._query_milvus(
            user_id=_TEST_USER_ID,
            collections=["nonexistent_collection_xyz"],
            query_embedding=_make_embedding(0),
            top_k=5,
        )
        assert results == []

    async def test_multiple_documents_ranked_by_similarity(self):
        vs = VectorStore()
        db = _stub_db()

        vec_a = [0.0] * _DIM
        vec_a[0] = 1.0

        vec_b = [0.0] * _DIM
        vec_b[1] = 1.0

        await vs.upsert_document(
            db=db,
            user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="doc_a",
            content="document A",
            embedding=vec_a,
        )

        await vs.upsert_document(
            db=db,
            user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="doc_b",
            content="document B",
            embedding=vec_b,
        )

        query = [0.0] * _DIM
        query[0] = 1.0

        results = vs._query_milvus(
            user_id=_TEST_USER_ID,
            collections=[self.COLLECTION],
            query_embedding=query,
            top_k=5,
        )

        assert len(results) >= 2
        assert results[0]["content"] == "document A"
        assert results[0]["score"] > results[1]["score"]
        logger.info("✅ Milvus ranking test passed")


@pytest.mark.asyncio
class TestMilvusDelete:
    """Verify delete operations on real Milvus."""

    COLLECTION = "milvus_integ_delete"

    @pytest.fixture(autouse=True)
    def setup_and_teardown(self):
        _cleanup_collection(_TEST_USER_ID, self.COLLECTION)
        yield
        _cleanup_collection(_TEST_USER_ID, self.COLLECTION)

    async def test_delete_missing_removes_from_milvus(self):
        vs = VectorStore()
        db = _stub_db()
        embedding = _make_embedding(2)

        await vs.upsert_document(
            db=db,
            user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="keep_me",
            content="should stay",
            embedding=embedding,
        )

        await vs.upsert_document(
            db=db,
            user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="delete_me",
            content="should be removed",
            embedding=embedding,
        )

        db_del = _stub_db()
        await vs.delete_missing_documents(
            db=db_del,
            user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            keep_keys=["keep_me"],
        )

        results = vs._query_milvus(
            user_id=_TEST_USER_ID,
            collections=[self.COLLECTION],
            query_embedding=embedding,
            top_k=10,
        )

        keys = [r["document_key"] for r in results]
        assert "keep_me" in keys, "Kept document should still exist"
        assert "delete_me" not in keys, "Deleted document should be gone"
        logger.info("✅ Milvus delete test passed")


@pytest.mark.asyncio
class TestMilvusQueryHighLevel:
    """Verify the high-level query() method uses Milvus (not SQL fallback)."""

    COLLECTION = "milvus_integ_highlevel"

    @pytest.fixture(autouse=True)
    def setup_and_teardown(self):
        _cleanup_collection(_TEST_USER_ID, self.COLLECTION)
        yield
        _cleanup_collection(_TEST_USER_ID, self.COLLECTION)

    async def test_query_uses_milvus_path(self):
        vs = VectorStore()
        db = _stub_db()
        embedding = _make_embedding(3)

        await vs.upsert_document(
            db=db,
            user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="hl_doc",
            content="high level query test",
            embedding=embedding,
        )

        results = await vs.query(
            db=db,
            user_id=_TEST_USER_ID,
            collections=[self.COLLECTION],
            query_embedding=embedding,
            top_k=5,
        )

        assert len(results) >= 1
        assert results[0]["content"] == "high level query test"
        db.execute.assert_called_once()
        logger.info("✅ High-level query() used Milvus path")


@pytest.mark.asyncio
class TestMilvusEnsureCollection:
    """Verify _ensure_collection creates collection with correct schema."""

    COLLECTION = "milvus_integ_schema"

    @pytest.fixture(autouse=True)
    def setup_and_teardown(self):
        _cleanup_collection(_TEST_USER_ID, self.COLLECTION)
        yield
        _cleanup_collection(_TEST_USER_ID, self.COLLECTION)

    async def test_collection_created_with_index(self):
        from pymilvus import utility, Collection

        vs = VectorStore()
        db = _stub_db()
        embedding = _make_embedding(4)

        await vs.upsert_document(
            db=db,
            user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="schema_doc",
            content="schema test",
            embedding=embedding,
        )

        col_name = _collection_name(_TEST_USER_ID, self.COLLECTION)
        assert utility.has_collection(col_name), "Collection should be created"

        col = Collection(col_name)
        fields = {f.name for f in col.schema.fields}
        assert "pk" in fields
        assert "embedding" in fields
        assert "content" in fields
        assert "metadata_json" in fields
        logger.info("✅ Collection schema verified: %s", fields)
