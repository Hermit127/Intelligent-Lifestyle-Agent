"""Embedding generation with API-first and local fallback modes."""

from __future__ import annotations

import math
import re
from typing import List

from openai import AsyncOpenAI

from app.core.config import settings


class EmbeddingService:
    """Generate embeddings for retrieval."""

    def __init__(self) -> None:
        self.api_key = settings.EMBEDDING_API_KEY
        self.api_base = settings.EMBEDDING_API_BASE
        self.model = settings.EMBEDDING_MODEL
        self.dimension = settings.EMBEDDING_DIMENSION
        self._client = None
        if self.api_key and self.api_base:
            self._client = AsyncOpenAI(api_key=self.api_key, base_url=self.api_base)

    async def embed_text(self, text: str) -> List[float]:
        return (await self.embed_texts([text]))[0]

    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        clean = [self._normalize_text(text) for text in texts]
        if self._client:
            try:
                response = await self._client.embeddings.create(
                    model=self.model,
                    input=clean,
                )
                return [list(item.embedding) for item in response.data]
            except Exception:
                pass
        return [self._fallback_embed(text) for text in clean]

    def _fallback_embed(self, text: str) -> List[float]:
        vec = [0.0] * self.dimension
        for token in self._tokenize(text):
            idx = hash(token) % self.dimension
            vec[idx] += 1.0
        norm = math.sqrt(sum(value * value for value in vec)) or 1.0
        return [value / norm for value in vec]

    def _tokenize(self, text: str) -> List[str]:
        tokens = re.findall(r"[a-z0-9_]+|[\u4e00-\u9fff]", text.lower())
        expanded: List[str] = []
        synonym_map = {
            "清淡": ["少油", "少盐", "light"],
            "辣": ["重口", "spicy"],
            "预算紧张": ["省钱", "便宜", "经济"],
            "少走路": ["低强度", "轻松", "休闲"],
            "下雨": ["雨天", "室内"],
        }
        for token in tokens:
            expanded.append(token)
            for source, synonyms in synonym_map.items():
                if token == source or token in synonyms:
                    expanded.extend([source, *synonyms])
        return expanded or ["empty"]

    def _normalize_text(self, text: str) -> str:
        return re.sub(r"\s+", " ", (text or "").strip())
