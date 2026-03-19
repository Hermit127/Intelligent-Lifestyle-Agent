"""
Vector store Milvus path unit tests using mocks (no real Milvus needed).
Covers: _ensure_connection, upsert_document Milvus path,
        _query_milvus, delete_missing_documents Milvus path,
        _cosine_similarity.
"""
import json
import math
from unittest.mock import MagicMock, patch, PropertyMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.services.rag.vector_store import VectorStore, _collection_name


# ---------------------------------------------------------------------------
# _collection_name
# ---------------------------------------------------------------------------
class TestCollectionName:
    def test_basic(self):
        with patch("app.services.rag.vector_store.settings") as s:
            s.MILVUS_COLLECTION_PREFIX = "ila"
            name = _collection_name(42, "preference-facts")
        assert name == "ila_u42_preference_facts"


# ---------------------------------------------------------------------------
# _cosine_similarity
# ---------------------------------------------------------------------------
class TestCosineSimilarity:
    def test_identical_vectors(self):
        v = [1.0, 0.0, 0.0]
        assert abs(VectorStore._cosine_similarity(v, v) - 1.0) < 1e-6

    def test_orthogonal_vectors(self):
        a = [1.0, 0.0]
        b = [0.0, 1.0]
        assert abs(VectorStore._cosine_similarity(a, b)) < 1e-6

    def test_empty_vector(self):
        assert VectorStore._cosine_similarity([], [1.0]) == 0.0

    def test_negative_cosine(self):
        a = [1.0, 0.0]
        b = [-1.0, 0.0]
        assert VectorStore._cosine_similarity(a, b) < 0


# ---------------------------------------------------------------------------
# _ensure_connection
# ---------------------------------------------------------------------------
class TestEnsureConnection:
    def test_pymilvus_not_available(self):
        with patch("app.services.rag.vector_store._milvus_available", False):
            from app.services.rag.vector_store import _ensure_connection
            assert _ensure_connection() is False

    def test_connection_success(self):
        with patch("app.services.rag.vector_store._milvus_available", True), \
             patch("app.services.rag.vector_store.connections") as mock_conn:
            mock_conn.has_connection.return_value = True
            mock_conn.get_connection_addr.return_value = {"uri": "./data/test.db"}
            from app.services.rag.vector_store import _ensure_connection
            assert _ensure_connection() is True

    def test_new_connection_via_uri(self):
        with patch("app.services.rag.vector_store._milvus_available", True), \
             patch("app.services.rag.vector_store.connections") as mock_conn, \
             patch("app.services.rag.vector_store.settings") as mock_settings:
            mock_conn.has_connection.return_value = False
            mock_conn.get_connection_addr.return_value = {"uri": "./data/test.db"}
            mock_settings.MILVUS_LITE_DB_PATH = "./data/test.db"
            from app.services.rag.vector_store import _ensure_connection
            assert _ensure_connection() is True
            mock_conn.connect.assert_called_once_with(
                alias="default", uri="./data/test.db"
            )

    def test_connection_failure(self):
        with patch("app.services.rag.vector_store._milvus_available", True), \
             patch("app.services.rag.vector_store.connections") as mock_conn:
            mock_conn.has_connection.return_value = False
            mock_conn.connect.side_effect = Exception("refused")
            from app.services.rag.vector_store import _ensure_connection
            assert _ensure_connection() is False


# ---------------------------------------------------------------------------
# upsert_document -- Milvus path
# ---------------------------------------------------------------------------
class TestUpsertMilvusPath:
    @pytest.mark.asyncio
    async def test_milvus_upsert_called(self, test_user: User, test_db: AsyncSession):
        mock_col = MagicMock()
        mock_col.flush = MagicMock()
        mock_col.delete = MagicMock()
        mock_col.insert = MagicMock()

        with patch(
            "app.services.rag.vector_store._ensure_connection", return_value=True
        ), patch(
            "app.services.rag.vector_store._ensure_collection", return_value=mock_col
        ):
            store = VectorStore()
            doc = await store.upsert_document(
                db=test_db,
                user_id=test_user.id,
                collection_name="prefs",
                document_key="k1",
                content="test content",
                embedding=[0.1, 0.2, 0.3],
                metadata={"ns": "allergy"},
            )

        mock_col.delete.assert_called_once()
        mock_col.insert.assert_called_once()
        mock_col.flush.assert_called_once()
        assert doc.content == "test content"

    @pytest.mark.asyncio
    async def test_milvus_upsert_fallback_on_error(self, test_user: User, test_db: AsyncSession):
        mock_col = MagicMock()
        mock_col.delete.side_effect = Exception("milvus error")

        with patch(
            "app.services.rag.vector_store._ensure_connection", return_value=True
        ), patch(
            "app.services.rag.vector_store._ensure_collection", return_value=mock_col
        ):
            store = VectorStore()
            doc = await store.upsert_document(
                db=test_db,
                user_id=test_user.id,
                collection_name="prefs",
                document_key="k2",
                content="fallback",
                embedding=[0.1, 0.2],
            )

        assert doc.content == "fallback"


# ---------------------------------------------------------------------------
# query -- Milvus path
# ---------------------------------------------------------------------------
class TestQueryMilvusPath:
    @pytest.mark.asyncio
    async def test_milvus_query(self, test_db: AsyncSession):
        mock_entity = MagicMock()
        mock_entity.get = MagicMock(side_effect=lambda k: {
            "content": "result text",
            "metadata_json": '{"key": "val"}',
        }.get(k, ""))

        mock_hit = MagicMock()
        mock_hit.entity = mock_entity
        mock_hit.id = "doc1"
        mock_hit.score = 0.95

        mock_col = MagicMock()
        mock_col.search.return_value = [[mock_hit]]
        mock_col.load = MagicMock()

        with patch(
            "app.services.rag.vector_store._ensure_connection", return_value=True
        ), patch(
            "app.services.rag.vector_store.utility"
        ) as mock_util, patch(
            "app.services.rag.vector_store.Collection", return_value=mock_col
        ):
            mock_util.has_collection.return_value = True

            store = VectorStore()
            results = store._query_milvus(
                user_id=1,
                collections=["prefs"],
                query_embedding=[0.1, 0.2],
                top_k=5,
            )

        assert len(results) == 1
        assert results[0]["document_key"] == "doc1"
        assert results[0]["score"] == 0.95
        assert results[0]["metadata"] == {"key": "val"}


# ---------------------------------------------------------------------------
# delete_missing_documents -- Milvus path
# ---------------------------------------------------------------------------
class TestDeleteMilvusPath:
    @pytest.mark.asyncio
    async def test_deletes_extra_keys(self, test_db: AsyncSession):
        mock_col = MagicMock()
        mock_col.query.return_value = [
            {"pk": "keep1"},
            {"pk": "delete_me"},
        ]
        mock_col.delete = MagicMock()
        mock_col.flush = MagicMock()
        mock_col.load = MagicMock()

        with patch(
            "app.services.rag.vector_store._ensure_connection", return_value=True
        ), patch(
            "app.services.rag.vector_store.utility"
        ) as mock_util, patch(
            "app.services.rag.vector_store.Collection", return_value=mock_col
        ):
            mock_util.has_collection.return_value = True

            store = VectorStore()
            await store.delete_missing_documents(
                db=test_db,
                user_id=1,
                collection_name="prefs",
                keep_keys=["keep1"],
            )

        mock_col.delete.assert_called_once()
        call_expr = mock_col.delete.call_args[0][0]
        assert "delete_me" in call_expr
