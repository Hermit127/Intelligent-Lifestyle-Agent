"""Tests for VectorStore SQL fallback paths (no Milvus required)."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.rag.vector_store import VectorStore, _collection_name


class TestCollectionName:
    def test_basic(self):
        name = _collection_name(42, "preference_facts")
        assert "u42" in name
        assert "preference_facts" in name

    def test_dash_replaced(self):
        name = _collection_name(1, "my-collection")
        assert "-" not in name


class TestCosine:
    def test_identical_vectors(self):
        vs = VectorStore()
        assert abs(vs._cosine_similarity([1, 0, 0], [1, 0, 0]) - 1.0) < 0.01

    def test_orthogonal_vectors(self):
        vs = VectorStore()
        assert abs(vs._cosine_similarity([1, 0], [0, 1])) < 0.01

    def test_empty_vector(self):
        vs = VectorStore()
        assert vs._cosine_similarity([], [1, 2]) == 0.0

    def test_opposite_vectors(self):
        vs = VectorStore()
        assert vs._cosine_similarity([1, 0], [-1, 0]) < -0.9


@pytest.mark.asyncio
class TestUpsertDocument:
    @patch("app.services.rag.vector_store._ensure_connection", return_value=False)
    async def test_upsert_new_doc(self, mock_conn):
        vs = VectorStore()
        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = None
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)
        db.add = MagicMock()
        db.flush = AsyncMock()

        doc = await vs.upsert_document(
            db=db,
            user_id=1,
            collection_name="test_col",
            document_key="doc:1",
            content="hello world",
            embedding=[0.1, 0.2, 0.3],
            metadata={"key": "value"},
        )

        assert doc is not None
        db.add.assert_called_once()
        db.flush.assert_awaited_once()

    @patch("app.services.rag.vector_store._ensure_connection", return_value=False)
    async def test_upsert_existing_doc(self, mock_conn):
        vs = VectorStore()
        existing_doc = MagicMock()
        existing_doc.content = "old"
        existing_doc.embedding_json = "[]"
        existing_doc.metadata_json = "{}"
        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = existing_doc
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)
        db.flush = AsyncMock()

        doc = await vs.upsert_document(
            db=db,
            user_id=1,
            collection_name="test_col",
            document_key="doc:1",
            content="new content",
            embedding=[0.5, 0.6],
        )

        assert doc.content == "new content"
        db.flush.assert_awaited_once()


@pytest.mark.asyncio
class TestQuerySQL:
    @patch("app.services.rag.vector_store._ensure_connection", return_value=False)
    async def test_query_returns_sorted_results(self, mock_conn):
        vs = VectorStore()

        doc1 = MagicMock()
        doc1.collection_name = "c1"
        doc1.document_key = "k1"
        doc1.content = "apple"
        doc1.embedding_json = json.dumps([1, 0, 0])
        doc1.metadata_json = "{}"

        doc2 = MagicMock()
        doc2.collection_name = "c1"
        doc2.document_key = "k2"
        doc2.content = "banana"
        doc2.embedding_json = json.dumps([0.5, 0.5, 0])
        doc2.metadata_json = json.dumps({"fresh": True})

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [doc1, doc2]
        fake_result = MagicMock()
        fake_result.scalars.return_value = scalars_mock

        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        results = await vs.query(
            db=db,
            user_id=1,
            collections=["c1"],
            query_embedding=[1, 0, 0],
            top_k=5,
        )

        assert len(results) == 2
        assert results[0]["score"] >= results[1]["score"]
        assert results[0]["document_key"] == "k1"

    @patch("app.services.rag.vector_store._ensure_connection", return_value=False)
    async def test_query_empty(self, mock_conn):
        vs = VectorStore()

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        fake_result = MagicMock()
        fake_result.scalars.return_value = scalars_mock
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        results = await vs.query(
            db=db,
            user_id=1,
            collections=["c1"],
            query_embedding=[1, 0],
            top_k=5,
        )
        assert results == []

    @patch("app.services.rag.vector_store._ensure_connection", return_value=False)
    async def test_query_top_k_limit(self, mock_conn):
        vs = VectorStore()

        docs = []
        for i in range(10):
            d = MagicMock()
            d.collection_name = "c1"
            d.document_key = f"k{i}"
            d.content = f"doc {i}"
            d.embedding_json = json.dumps([i * 0.1, 1 - i * 0.1])
            d.metadata_json = "{}"
            docs.append(d)

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = docs
        fake_result = MagicMock()
        fake_result.scalars.return_value = scalars_mock
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)

        results = await vs.query(
            db=db, user_id=1, collections=["c1"],
            query_embedding=[0.5, 0.5], top_k=3,
        )
        assert len(results) <= 3


@pytest.mark.asyncio
class TestDeleteMissingDocuments:
    @patch("app.services.rag.vector_store._ensure_connection", return_value=False)
    async def test_deletes_unneeded_docs(self, mock_conn):
        vs = VectorStore()

        doc_keep = MagicMock()
        doc_keep.document_key = "keep_me"
        doc_delete = MagicMock()
        doc_delete.document_key = "delete_me"

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [doc_keep, doc_delete]
        fake_result = MagicMock()
        fake_result.scalars.return_value = scalars_mock
        db = AsyncMock()
        db.execute = AsyncMock(return_value=fake_result)
        db.delete = AsyncMock()

        await vs.delete_missing_documents(
            db=db, user_id=1, collection_name="test",
            keep_keys=["keep_me"],
        )

        db.delete.assert_awaited_once_with(doc_delete)
