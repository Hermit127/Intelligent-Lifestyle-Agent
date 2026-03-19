"""Milvus-backed vector store with SQL fallback."""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.rag_document import RagVectorDocument

logger = logging.getLogger(__name__)

_milvus_available = False
try:
    from pymilvus import (
        Collection,
        CollectionSchema,
        DataType,
        FieldSchema,
        MilvusException,
        connections,
        utility,
    )
    _milvus_available = True
except ImportError:
    pass


def _collection_name(user_id: int, collection: str) -> str:
    prefix = settings.MILVUS_COLLECTION_PREFIX
    safe = collection.replace("-", "_")
    return f"{prefix}_u{user_id}_{safe}"


def _ensure_connection() -> bool:
    """Connect to Milvus Lite via local file URI.

    Milvus Lite runs in-process and stores data in a single .db file,
    eliminating the need for external etcd / MinIO / Milvus Standalone
    containers.  When ``pymilvus`` or ``milvus-lite`` is not installed
    the function returns ``False`` and callers fall back to SQL.
    """
    if not _milvus_available:
        return False
    try:
        if not connections.has_connection("default"):
            db_path = settings.MILVUS_LITE_DB_PATH
            connections.connect(alias="default", uri=db_path)
        connections.get_connection_addr("default")
        return True
    except Exception as exc:
        logger.warning("Milvus Lite connection failed, falling back to SQL: %s", exc)
        return False


def _ensure_collection(name: str, dim: int) -> "Collection":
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
        "index_type": "IVF_FLAT",
        "metric_type": "COSINE",
        "params": {"nlist": 128},
    })
    col.load()
    return col


class VectorStore:
    """Store and query embeddings via Milvus, with SQL fallback."""

    async def upsert_document(
        self,
        *,
        db: AsyncSession,
        user_id: int,
        collection_name: str,
        document_key: str,
        content: str,
        embedding: List[float],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> RagVectorDocument:
        meta_str = json.dumps(metadata or {}, ensure_ascii=False, default=str)

        if _ensure_connection():
            try:
                col_name = _collection_name(user_id, collection_name)
                col = _ensure_collection(col_name, len(embedding))
                col.delete(f'pk == "{document_key}"')
                col.insert([
                    [document_key],
                    [embedding],
                    [content[:8000]],
                    [meta_str[:4000]],
                ])
                col.flush()
            except Exception as exc:
                logger.warning("Milvus upsert failed, falling back to SQL: %s", exc)

        result = await db.execute(
            select(RagVectorDocument).where(
                RagVectorDocument.user_id == user_id,
                RagVectorDocument.collection_name == collection_name,
                RagVectorDocument.document_key == document_key,
            )
        )
        doc = result.scalar_one_or_none()
        if doc is None:
            doc = RagVectorDocument(
                user_id=user_id,
                collection_name=collection_name,
                document_key=document_key,
                content=content,
                embedding_json=json.dumps(embedding),
                metadata_json=meta_str,
            )
            db.add(doc)
        else:
            doc.content = content
            doc.embedding_json = json.dumps(embedding)
            doc.metadata_json = meta_str
            doc.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await db.flush()
        return doc

    async def query(
        self,
        *,
        db: AsyncSession,
        user_id: int,
        collections: List[str],
        query_embedding: List[float],
        top_k: int,
    ) -> List[Dict[str, Any]]:
        if _ensure_connection():
            try:
                return self._query_milvus(
                    user_id=user_id,
                    collections=collections,
                    query_embedding=query_embedding,
                    top_k=top_k,
                )
            except Exception as exc:
                logger.warning("Milvus query failed, falling back to SQL: %s", exc)

        return await self._query_sql(
            db=db,
            user_id=user_id,
            collections=collections,
            query_embedding=query_embedding,
            top_k=top_k,
        )

    def _query_milvus(
        self,
        *,
        user_id: int,
        collections: List[str],
        query_embedding: List[float],
        top_k: int,
    ) -> List[Dict[str, Any]]:
        all_hits: List[Dict[str, Any]] = []
        for coll in collections:
            col_name = _collection_name(user_id, coll)
            if not utility.has_collection(col_name):
                continue
            col = Collection(col_name)
            col.load()
            results = col.search(
                data=[query_embedding],
                anns_field="embedding",
                param={"metric_type": "COSINE", "params": {"nprobe": 16}},
                limit=top_k,
                output_fields=["content", "metadata_json"],
            )
            for hits in results:
                for hit in hits:
                    entity = hit.entity
                    meta = {}
                    try:
                        raw_meta = entity.get("metadata_json") if hasattr(entity, "get") else getattr(entity, "metadata_json", "{}")
                        meta = json.loads(raw_meta or "{}")
                    except (json.JSONDecodeError, TypeError):
                        pass
                    raw_content = entity.get("content") if hasattr(entity, "get") else getattr(entity, "content", "")
                    all_hits.append({
                        "collection": coll,
                        "document_key": hit.id,
                        "content": raw_content or "",
                        "score": float(hit.score),
                        "source": coll,
                        "metadata": meta,
                    })
        all_hits.sort(key=lambda x: x["score"], reverse=True)
        return all_hits[:top_k]

    async def _query_sql(
        self,
        *,
        db: AsyncSession,
        user_id: int,
        collections: List[str],
        query_embedding: List[float],
        top_k: int,
    ) -> List[Dict[str, Any]]:
        result = await db.execute(
            select(RagVectorDocument).where(
                RagVectorDocument.user_id == user_id,
                RagVectorDocument.collection_name.in_(collections),
            )
        )
        docs = result.scalars().all()
        scored = []
        for doc in docs:
            embedding = json.loads(doc.embedding_json or "[]")
            score = self._cosine_similarity(query_embedding, embedding)
            scored.append({
                "collection": doc.collection_name,
                "document_key": doc.document_key,
                "content": doc.content,
                "score": score,
                "source": doc.collection_name,
                "metadata": json.loads(doc.metadata_json or "{}"),
            })
        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:top_k]

    async def delete_missing_documents(
        self,
        *,
        db: AsyncSession,
        user_id: int,
        collection_name: str,
        keep_keys: List[str],
    ) -> None:
        if _ensure_connection():
            try:
                col_name = _collection_name(user_id, collection_name)
                if utility.has_collection(col_name):
                    col = Collection(col_name)
                    col.load()
                    all_res = col.query(expr="pk != ''", output_fields=["pk"])
                    to_delete = [
                        r["pk"] for r in all_res if r["pk"] not in keep_keys
                    ]
                    if to_delete:
                        ids_expr = ", ".join(f'"{k}"' for k in to_delete)
                        col.delete(f"pk in [{ids_expr}]")
                        col.flush()
            except Exception as exc:
                logger.warning("Milvus delete failed: %s", exc)

        result = await db.execute(
            select(RagVectorDocument).where(
                RagVectorDocument.user_id == user_id,
                RagVectorDocument.collection_name == collection_name,
            )
        )
        for doc in result.scalars().all():
            if doc.document_key not in keep_keys:
                await db.delete(doc)

    @staticmethod
    def _cosine_similarity(left: List[float], right: List[float]) -> float:
        if not left or not right:
            return 0.0
        total = sum(a * b for a, b in zip(left, right))
        left_norm = math.sqrt(sum(a * a for a in left)) or 1.0
        right_norm = math.sqrt(sum(b * b for b in right)) or 1.0
        return total / (left_norm * right_norm)
