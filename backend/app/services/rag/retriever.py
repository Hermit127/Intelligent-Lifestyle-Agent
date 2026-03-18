"""Retrieve structured preferences and history with scores."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.dining import MenuAnalysis
from app.models.preference_memory import PreferenceFact, PreferenceUpdateLog
from app.models.travel import TravelPlan
from app.services.user.preference_merge_service import PreferenceMergeService
from app.services.rag.embedding_service import EmbeddingService
from app.services.rag.vector_store import VectorStore


class PreferenceRetriever:
    """Semantic retrieval over preference facts and user history."""

    def __init__(self) -> None:
        self.embedding_service = EmbeddingService()
        self.vector_store = VectorStore()

    async def retrieve(
        self,
        *,
        user_id: int,
        db: AsyncSession,
        query_text: str,
        domain: str,
        top_k: Optional[int] = None,
    ) -> Dict[str, Any]:
        top_k = top_k or settings.RAG_TOP_K
        await self._sync_preference_facts(user_id=user_id, db=db)
        await self._sync_travel_history(user_id=user_id, db=db)
        await self._sync_dining_history(user_id=user_id, db=db)
        await self._sync_feedback(user_id=user_id, db=db)

        query_embedding = await self.embedding_service.embed_text(query_text or domain)
        collections = [
            "preference_facts",
            "travel_history",
            "dining_history",
            "feedback",
        ]
        hits = await self.vector_store.query(
            db=db,
            user_id=user_id,
            collections=collections,
            query_embedding=query_embedding,
            top_k=top_k,
        )
        preference_hits = [item for item in hits if item["collection"] == "preference_facts"]
        history_hits = [item for item in hits if item["collection"] in {"travel_history", "dining_history"}]
        feedback_hits = [item for item in hits if item["collection"] == "feedback"]
        active_facts = await self._get_active_facts(user_id=user_id, db=db)
        resolved_constraints = self.resolve_constraints(active_facts, domain=domain)

        return {
            "preference_hits": preference_hits[:top_k],
            "history_hits": history_hits[:top_k],
            "feedback_hits": feedback_hits[:top_k],
            "resolved_constraints": resolved_constraints,
        }

    async def _sync_preference_facts(self, *, user_id: int, db: AsyncSession) -> None:
        facts = await self._get_active_facts(user_id=user_id, db=db)
        keep_keys = []
        for fact in facts:
            keep_keys.append(f"fact:{fact.id}")
            embedding = await self.embedding_service.embed_text(fact.summary_text or fact.normalized_value)
            await self.vector_store.upsert_document(
                db=db,
                user_id=user_id,
                collection_name="preference_facts",
                document_key=f"fact:{fact.id}",
                content=fact.summary_text or fact.normalized_value,
                embedding=embedding,
                metadata={
                    "namespace": fact.namespace,
                    "key": fact.key,
                    "priority": fact.priority,
                    "is_hard_constraint": fact.is_hard_constraint,
                    "value": self._safe_json_load(fact.value_json),
                },
            )
        await self.vector_store.delete_missing_documents(
            db=db,
            user_id=user_id,
            collection_name="preference_facts",
            keep_keys=keep_keys,
        )

    async def _sync_travel_history(self, *, user_id: int, db: AsyncSession) -> None:
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=30)
        result = await db.execute(
            select(TravelPlan)
            .where(TravelPlan.user_id == user_id, TravelPlan.created_at >= cutoff)
            .order_by(desc(TravelPlan.created_at))
            .limit(20)
        )
        keep_keys = []
        for plan in result.scalars().all():
            content = f"{plan.destination} {plan.title} {plan.user_input or ''}"
            embedding = await self.embedding_service.embed_text(content)
            keep_keys.append(f"travel:{plan.id}")
            await self.vector_store.upsert_document(
                db=db,
                user_id=user_id,
                collection_name="travel_history",
                document_key=f"travel:{plan.id}",
                content=content,
                embedding=embedding,
                metadata={
                    "destination": plan.destination,
                    "title": plan.title,
                    "created_at": str(plan.created_at),
                },
            )
        await self.vector_store.delete_missing_documents(
            db=db,
            user_id=user_id,
            collection_name="travel_history",
            keep_keys=keep_keys,
        )

    async def _sync_dining_history(self, *, user_id: int, db: AsyncSession) -> None:
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=30)
        result = await db.execute(
            select(MenuAnalysis)
            .where(MenuAnalysis.user_id == user_id, MenuAnalysis.created_at >= cutoff)
            .order_by(desc(MenuAnalysis.created_at))
            .limit(20)
        )
        keep_keys = []
        for record in result.scalars().all():
            dishes = self._safe_json_load(record.dishes) or []
            names = [item.get("name", "") for item in dishes if isinstance(item, dict)]
            content = " ".join(names[:10]) or "menu analysis"
            embedding = await self.embedding_service.embed_text(content)
            keep_keys.append(f"dining:{record.id}")
            await self.vector_store.upsert_document(
                db=db,
                user_id=user_id,
                collection_name="dining_history",
                document_key=f"dining:{record.id}",
                content=content,
                embedding=embedding,
                metadata={"created_at": str(record.created_at)},
            )
        await self.vector_store.delete_missing_documents(
            db=db,
            user_id=user_id,
            collection_name="dining_history",
            keep_keys=keep_keys,
        )

    async def _sync_feedback(self, *, user_id: int, db: AsyncSession) -> None:
        result = await db.execute(
            select(PreferenceUpdateLog)
            .where(PreferenceUpdateLog.user_id == user_id)
            .order_by(desc(PreferenceUpdateLog.created_at))
            .limit(30)
        )
        keep_keys = []
        for log in result.scalars().all():
            content = f"{log.namespace} {log.key} {log.reason} {log.new_value or ''}"
            embedding = await self.embedding_service.embed_text(content)
            keep_keys.append(f"feedback:{log.id}")
            await self.vector_store.upsert_document(
                db=db,
                user_id=user_id,
                collection_name="feedback",
                document_key=f"feedback:{log.id}",
                content=content,
                embedding=embedding,
                metadata={
                    "merge_action": log.merge_action,
                    "conflict_detected": log.conflict_detected,
                },
            )
        await self.vector_store.delete_missing_documents(
            db=db,
            user_id=user_id,
            collection_name="feedback",
            keep_keys=keep_keys,
        )

    async def _get_active_facts(self, *, user_id: int, db: AsyncSession) -> List[PreferenceFact]:
        await PreferenceMergeService().bootstrap_from_legacy_profile(user_id=user_id, db=db)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        result = await db.execute(
            select(PreferenceFact)
            .where(
                PreferenceFact.user_id == user_id,
                PreferenceFact.is_active.is_(True),
            )
            .order_by(desc(PreferenceFact.updated_at))
        )
        facts = result.scalars().all()
        return [
            fact
            for fact in facts
            if fact.effective_until is None or fact.effective_until >= now
        ]

    def resolve_constraints(self, facts: List[PreferenceFact], *, domain: str) -> List[Dict[str, Any]]:
        ranked = sorted(
            facts,
            key=lambda fact: (
                int(bool(fact.is_hard_constraint)),
                fact.priority,
                self._source_priority(fact.source_type),
                int(bool(fact.effective_until)),
                fact.updated_at.timestamp() if fact.updated_at else 0,
            ),
            reverse=True,
        )
        selected: List[Dict[str, Any]] = []
        exclusive_seen = set()
        for fact in ranked:
            exclusive_key = None if fact.allow_multiple else f"{fact.namespace}:{fact.key}"
            if exclusive_key and exclusive_key in exclusive_seen:
                continue
            if exclusive_key:
                exclusive_seen.add(exclusive_key)
            selected.append(
                {
                    "id": fact.id,
                    "namespace": fact.namespace,
                    "key": fact.key,
                    "value": self._safe_json_load(fact.value_json),
                    "priority": fact.priority,
                    "source_type": fact.source_type,
                    "is_hard_constraint": fact.is_hard_constraint,
                    "effective_until": fact.effective_until,
                    "summary_text": fact.summary_text,
                    "domain": domain,
                }
            )
        return selected

    def _source_priority(self, source_type: str) -> int:
        mapping = {
            "medical_record": 100,
            "explicit_user": 90,
            "recent_user": 85,
            "behavior": 60,
            "feedback": 70,
            "model_inference": 40,
        }
        return mapping.get(source_type or "", 50)

    def _safe_json_load(self, raw: Any) -> Any:
        if raw is None:
            return None
        if isinstance(raw, (list, dict, bool, int, float)):
            return raw
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return raw
