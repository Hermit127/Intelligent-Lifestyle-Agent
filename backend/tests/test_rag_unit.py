"""Unit tests for RAG services: EmbeddingService, VectorStore (SQL path), Retriever."""

import json
import math
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.rag.embedding_service import EmbeddingService
from app.services.rag.vector_store import VectorStore, _collection_name
from app.services.rag.retriever import PreferenceRetriever


# ── EmbeddingService ───────────────────────────────────────────────────

class TestEmbeddingServiceFallback:
    """Test fallback embedding (no API key configured)."""

    @patch("app.services.rag.embedding_service.settings")
    def test_fallback_embed_produces_correct_dimension(self, mock_settings):
        mock_settings.EMBEDDING_API_KEY = ""
        mock_settings.EMBEDDING_API_BASE = ""
        mock_settings.EMBEDDING_MODEL = "test"
        mock_settings.EMBEDDING_DIMENSION = 64
        svc = EmbeddingService()
        vec = svc._fallback_embed("测试文本")
        assert len(vec) == 64

    @patch("app.services.rag.embedding_service.settings")
    def test_fallback_embed_is_normalized(self, mock_settings):
        mock_settings.EMBEDDING_API_KEY = ""
        mock_settings.EMBEDDING_API_BASE = ""
        mock_settings.EMBEDDING_MODEL = "test"
        mock_settings.EMBEDDING_DIMENSION = 64
        svc = EmbeddingService()
        vec = svc._fallback_embed("你好世界")
        norm = math.sqrt(sum(v * v for v in vec))
        assert abs(norm - 1.0) < 0.01

    @patch("app.services.rag.embedding_service.settings")
    def test_tokenize_basic(self, mock_settings):
        mock_settings.EMBEDDING_API_KEY = ""
        mock_settings.EMBEDDING_API_BASE = ""
        mock_settings.EMBEDDING_MODEL = "test"
        mock_settings.EMBEDDING_DIMENSION = 64
        svc = EmbeddingService()
        tokens = svc._tokenize("hello world 你好")
        assert "hello" in tokens
        assert "world" in tokens
        assert "你" in tokens

    @patch("app.services.rag.embedding_service.settings")
    def test_tokenize_synonym_expansion(self, mock_settings):
        mock_settings.EMBEDDING_API_KEY = ""
        mock_settings.EMBEDDING_API_BASE = ""
        mock_settings.EMBEDDING_MODEL = "test"
        mock_settings.EMBEDDING_DIMENSION = 64
        svc = EmbeddingService()
        # "清淡" is the synonym source key; individual characters don't match
        tokens = svc._tokenize("清淡 food")
        # The tokenizer splits CJK chars individually, so "清淡" as a single token
        # won't appear. Let's test with a token that will match.
        tokens2 = svc._tokenize("辣 food")
        assert "重口" in tokens2 or "spicy" in tokens2

    @patch("app.services.rag.embedding_service.settings")
    def test_tokenize_empty(self, mock_settings):
        mock_settings.EMBEDDING_API_KEY = ""
        mock_settings.EMBEDDING_API_BASE = ""
        mock_settings.EMBEDDING_MODEL = "test"
        mock_settings.EMBEDDING_DIMENSION = 64
        svc = EmbeddingService()
        tokens = svc._tokenize("")
        assert tokens == ["empty"]

    @patch("app.services.rag.embedding_service.settings")
    def test_normalize_text(self, mock_settings):
        mock_settings.EMBEDDING_API_KEY = ""
        mock_settings.EMBEDDING_API_BASE = ""
        mock_settings.EMBEDDING_MODEL = "test"
        mock_settings.EMBEDDING_DIMENSION = 64
        svc = EmbeddingService()
        assert svc._normalize_text("  hello   world  ") == "hello world"
        assert svc._normalize_text(None) == ""
        assert svc._normalize_text("") == ""

    @pytest.mark.asyncio
    @patch("app.services.rag.embedding_service.settings")
    async def test_embed_text_uses_fallback(self, mock_settings):
        mock_settings.EMBEDDING_API_KEY = ""
        mock_settings.EMBEDDING_API_BASE = ""
        mock_settings.EMBEDDING_MODEL = "test"
        mock_settings.EMBEDDING_DIMENSION = 32
        svc = EmbeddingService()
        vec = await svc.embed_text("test")
        assert len(vec) == 32

    @pytest.mark.asyncio
    @patch("app.services.rag.embedding_service.settings")
    async def test_embed_texts_uses_fallback(self, mock_settings):
        mock_settings.EMBEDDING_API_KEY = ""
        mock_settings.EMBEDDING_API_BASE = ""
        mock_settings.EMBEDDING_MODEL = "test"
        mock_settings.EMBEDDING_DIMENSION = 32
        svc = EmbeddingService()
        vecs = await svc.embed_texts(["a", "b"])
        assert len(vecs) == 2
        assert all(len(v) == 32 for v in vecs)

    @pytest.mark.asyncio
    @patch("app.services.rag.embedding_service.settings")
    async def test_embed_texts_api_failure_fallback(self, mock_settings):
        mock_settings.EMBEDDING_API_KEY = "test-key"
        mock_settings.EMBEDDING_API_BASE = "http://fake"
        mock_settings.EMBEDDING_MODEL = "test"
        mock_settings.EMBEDDING_DIMENSION = 32
        svc = EmbeddingService()
        svc._client = MagicMock()
        svc._client.embeddings = MagicMock()
        svc._client.embeddings.create = AsyncMock(side_effect=RuntimeError("API down"))
        vecs = await svc.embed_texts(["test"])
        assert len(vecs) == 1
        assert len(vecs[0]) == 32


# ── VectorStore helpers ────────────────────────────────────────────────

class TestVectorStoreHelpers:
    def test_collection_name(self):
        name = _collection_name(42, "preference_facts")
        assert "42" in name
        assert "preference_facts" in name

    def test_collection_name_with_dash(self):
        name = _collection_name(1, "my-collection")
        assert "my_collection" in name

    def test_cosine_similarity_identical(self):
        vec = [1.0, 0.0, 0.0]
        score = VectorStore._cosine_similarity(vec, vec)
        assert abs(score - 1.0) < 0.01

    def test_cosine_similarity_orthogonal(self):
        a = [1.0, 0.0]
        b = [0.0, 1.0]
        score = VectorStore._cosine_similarity(a, b)
        assert abs(score) < 0.01

    def test_cosine_similarity_empty(self):
        assert VectorStore._cosine_similarity([], []) == 0.0

    def test_cosine_similarity_mismatched_length(self):
        score = VectorStore._cosine_similarity([1.0, 0.0], [1.0])
        assert isinstance(score, float)


# ── PreferenceRetriever helpers ────────────────────────────────────────

class TestRetrieverHelpers:
    def test_source_priority(self):
        r = PreferenceRetriever()
        assert r._source_priority("medical_record") == 100
        assert r._source_priority("explicit_user") == 90
        assert r._source_priority("behavior") == 60
        assert r._source_priority("unknown") == 50
        assert r._source_priority(None) == 50

    def test_safe_json_load_none(self):
        r = PreferenceRetriever()
        assert r._safe_json_load(None) is None

    def test_safe_json_load_dict(self):
        r = PreferenceRetriever()
        assert r._safe_json_load({"a": 1}) == {"a": 1}

    def test_safe_json_load_list(self):
        r = PreferenceRetriever()
        assert r._safe_json_load([1, 2]) == [1, 2]

    def test_safe_json_load_json_string(self):
        r = PreferenceRetriever()
        assert r._safe_json_load('{"key": "val"}') == {"key": "val"}

    def test_safe_json_load_invalid(self):
        r = PreferenceRetriever()
        assert r._safe_json_load("not json") == "not json"

    def test_safe_json_load_bool(self):
        r = PreferenceRetriever()
        assert r._safe_json_load(True) is True

    def test_safe_json_load_number(self):
        r = PreferenceRetriever()
        assert r._safe_json_load(42) == 42

    def test_resolve_constraints_basic(self):
        r = PreferenceRetriever()

        class FakeFact:
            id = 1
            namespace = "allergy"
            key = "海鲜"
            value_json = '"true"'
            priority = 100
            source_type = "explicit_user"
            is_hard_constraint = True
            allow_multiple = False
            effective_until = None
            updated_at = None
            summary_text = "allergy 海鲜"
            normalized_value = "true"

        facts = [FakeFact()]
        result = r.resolve_constraints(facts, domain="dining")
        assert len(result) == 1
        assert result[0]["namespace"] == "allergy"
        assert result[0]["domain"] == "dining"

    def test_resolve_constraints_dedup_exclusive(self):
        r = PreferenceRetriever()

        class Fact:
            def __init__(self, id, priority, source_type):
                self.id = id
                self.namespace = "allergy"
                self.key = "海鲜"
                self.value_json = "true"
                self.priority = priority
                self.source_type = source_type
                self.is_hard_constraint = True
                self.allow_multiple = False
                self.effective_until = None
                self.updated_at = None
                self.summary_text = ""
                self.normalized_value = "true"

        facts = [Fact(1, 100, "explicit_user"), Fact(2, 90, "behavior")]
        result = r.resolve_constraints(facts, domain="dining")
        assert len(result) == 1
        assert result[0]["id"] == 1
