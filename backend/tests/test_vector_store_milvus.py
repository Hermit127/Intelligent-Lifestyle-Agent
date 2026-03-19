"""Integration tests: VectorStore with Milvus Lite (local file mode).

Uses milvus-lite — a lightweight, in-process Milvus that runs anywhere
(Mac ARM, Linux x86, CI) without Docker, etcd, or MinIO.
"""

import json
import logging
import os
import shutil
import tempfile

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

logger = logging.getLogger(__name__)

_lite_available = False
try:
    from pymilvus import connections, utility, Collection

    _probe_path = os.path.join(tempfile.gettempdir(), "_milvus_probe.db")
    connections.connect(alias="__probe__", uri=_probe_path)
    connections.disconnect("__probe__")
    _lite_available = True
except Exception:
    pass
finally:
    if os.path.exists(_probe_path if "_probe_path" in dir() else ""):
        try:
            os.remove(_probe_path)
        except OSError:
            pass

pytestmark = pytest.mark.skipif(
    not _lite_available,
    reason="pymilvus + milvus-lite not available",
)

_DIM = 128
_TEST_USER_ID = 99999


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


@pytest.fixture(scope="module")
def milvus_lite_db():
    """Start Milvus Lite on the 'default' alias so VectorStore code works unchanged."""
    tmpdir = tempfile.mkdtemp(prefix="milvus_lite_test_")
    uri = os.path.join(tmpdir, "test.db")

    try:
        connections.disconnect("default")
    except Exception:
        pass

    connections.connect(alias="default", uri=uri)
    yield uri

    try:
        connections.disconnect("default")
    except Exception:
        pass
    shutil.rmtree(tmpdir, ignore_errors=True)


@pytest.fixture(autouse=True)
def _use_milvus_lite(milvus_lite_db):
    """Patch _ensure_connection to return True (already connected via fixture)
    and _ensure_collection to use FLAT index (Milvus Lite doesn't support IVF_FLAT)."""

    def _fake_ensure():
        return True

    def _fake_ensure_collection(name, dim):
        from pymilvus import (
            Collection, CollectionSchema, DataType, FieldSchema, utility,
        )
        if utility.has_collection(name):
            col = Collection(name)
            col.load()
            return col

        fields = [
            FieldSchema(name="pk", dtype=DataType.VARCHAR, is_primary=True, max_length=200),
            FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=dim),
            FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=8192),
            FieldSchema(name="metadata_json", dtype=DataType.VARCHAR, max_length=4096),
        ]
        schema = CollectionSchema(fields, description=name)
        col = Collection(name, schema)
        col.create_index("embedding", {
            "index_type": "FLAT",
            "metric_type": "COSINE",
            "params": {},
        })
        col.load()
        return col

    with patch("app.services.rag.vector_store._ensure_connection", side_effect=_fake_ensure), \
         patch("app.services.rag.vector_store._ensure_collection", side_effect=_fake_ensure_collection):
        yield


def _col_name(collection: str) -> str:
    from app.services.rag.vector_store import _collection_name
    return _collection_name(_TEST_USER_ID, collection)


def _cleanup_collection(name: str):
    try:
        if utility.has_collection(name):
            utility.drop_collection(name)
    except Exception:
        pass


@pytest.mark.asyncio
class TestMilvusLiteUpsertAndQuery:
    """Verify upsert + query via real Milvus Lite engine."""

    COLLECTION = "lite_upsert"

    @pytest.fixture(autouse=True)
    def cleanup(self):
        _cleanup_collection(_col_name(self.COLLECTION))
        yield
        _cleanup_collection(_col_name(self.COLLECTION))

    async def test_upsert_then_query_returns_result(self):
        from app.services.rag.vector_store import VectorStore
        vs = VectorStore()
        db = _stub_db()
        embedding = _make_embedding(0)

        await vs.upsert_document(
            db=db, user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="doc_1",
            content="Milvus Lite 集成测试内容",
            embedding=embedding,
            metadata={"source": "integration_test"},
        )

        results = vs._query_milvus(
            user_id=_TEST_USER_ID,
            collections=[self.COLLECTION],
            query_embedding=embedding, top_k=5,
        )

        assert len(results) >= 1, "Should return at least 1 result"
        assert results[0]["content"] == "Milvus Lite 集成测试内容"
        assert results[0]["score"] > 0.99
        logger.info("✅ upsert+query passed, score=%.4f", results[0]["score"])

    async def test_upsert_overwrites_existing_key(self):
        from app.services.rag.vector_store import VectorStore
        vs = VectorStore()
        db = _stub_db()
        embedding = _make_embedding(1)

        await vs.upsert_document(
            db=db, user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="overwrite_doc",
            content="version_1", embedding=embedding,
        )
        await vs.upsert_document(
            db=db, user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="overwrite_doc",
            content="version_2", embedding=embedding,
        )

        results = vs._query_milvus(
            user_id=_TEST_USER_ID,
            collections=[self.COLLECTION],
            query_embedding=embedding, top_k=10,
        )

        contents = [r["content"] for r in results]
        assert "version_2" in contents
        assert contents.count("version_1") == 0, "Old version should be replaced"

    async def test_query_nonexistent_collection_returns_empty(self):
        from app.services.rag.vector_store import VectorStore
        vs = VectorStore()
        results = vs._query_milvus(
            user_id=_TEST_USER_ID,
            collections=["nonexistent_xyz"],
            query_embedding=_make_embedding(0), top_k=5,
        )
        assert results == []

    async def test_multiple_docs_ranked_by_similarity(self):
        from app.services.rag.vector_store import VectorStore
        vs = VectorStore()
        db = _stub_db()

        vec_a = [0.0] * _DIM
        vec_a[0] = 1.0
        vec_b = [0.0] * _DIM
        vec_b[1] = 1.0

        await vs.upsert_document(
            db=db, user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="doc_a", content="document A", embedding=vec_a,
        )
        await vs.upsert_document(
            db=db, user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="doc_b", content="document B", embedding=vec_b,
        )

        query = [0.0] * _DIM
        query[0] = 1.0
        results = vs._query_milvus(
            user_id=_TEST_USER_ID,
            collections=[self.COLLECTION],
            query_embedding=query, top_k=5,
        )

        assert len(results) >= 2
        assert results[0]["content"] == "document A"
        assert results[0]["score"] > results[1]["score"]


@pytest.mark.asyncio
class TestMilvusLiteDelete:
    """Verify delete via real Milvus Lite engine."""

    COLLECTION = "lite_delete"

    @pytest.fixture(autouse=True)
    def cleanup(self):
        _cleanup_collection(_col_name(self.COLLECTION))
        yield
        _cleanup_collection(_col_name(self.COLLECTION))

    async def test_delete_removes_document(self):
        from app.services.rag.vector_store import VectorStore
        vs = VectorStore()
        db = _stub_db()
        embedding = _make_embedding(2)

        await vs.upsert_document(
            db=db, user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="keep_me", content="should stay", embedding=embedding,
        )
        await vs.upsert_document(
            db=db, user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="delete_me", content="should go", embedding=embedding,
        )

        db_del = _stub_db()
        await vs.delete_missing_documents(
            db=db_del, user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION, keep_keys=["keep_me"],
        )

        results = vs._query_milvus(
            user_id=_TEST_USER_ID,
            collections=[self.COLLECTION],
            query_embedding=embedding, top_k=10,
        )

        keys = [r["document_key"] for r in results]
        assert "keep_me" in keys
        assert "delete_me" not in keys


@pytest.mark.asyncio
class TestMilvusLiteHighLevel:
    """Verify the high-level query() method uses Milvus path."""

    COLLECTION = "lite_highlevel"

    @pytest.fixture(autouse=True)
    def cleanup(self):
        _cleanup_collection(_col_name(self.COLLECTION))
        yield
        _cleanup_collection(_col_name(self.COLLECTION))

    async def test_query_uses_milvus_path(self):
        from app.services.rag.vector_store import VectorStore
        vs = VectorStore()
        db = _stub_db()
        embedding = _make_embedding(3)

        await vs.upsert_document(
            db=db, user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="hl_doc", content="high level test", embedding=embedding,
        )

        results = await vs.query(
            db=db, user_id=_TEST_USER_ID,
            collections=[self.COLLECTION],
            query_embedding=embedding, top_k=5,
        )

        assert len(results) >= 1
        assert results[0]["content"] == "high level test"


@pytest.mark.asyncio
class TestMilvusLiteSchema:
    """Verify collection is created with correct schema."""

    COLLECTION = "lite_schema"

    @pytest.fixture(autouse=True)
    def cleanup(self):
        _cleanup_collection(_col_name(self.COLLECTION))
        yield
        _cleanup_collection(_col_name(self.COLLECTION))

    async def test_collection_has_correct_fields(self):
        from app.services.rag.vector_store import VectorStore
        vs = VectorStore()
        db = _stub_db()
        embedding = _make_embedding(4)

        await vs.upsert_document(
            db=db, user_id=_TEST_USER_ID,
            collection_name=self.COLLECTION,
            document_key="schema_doc", content="schema test", embedding=embedding,
        )

        col_name = _col_name(self.COLLECTION)
        assert utility.has_collection(col_name)

        col = Collection(col_name)
        fields = {f.name for f in col.schema.fields}
        assert "pk" in fields
        assert "embedding" in fields
        assert "content" in fields
        assert "metadata_json" in fields
