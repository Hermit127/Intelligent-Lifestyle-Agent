"""Structured preference merge with Pass/Update/Append semantics."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.preference_memory import PreferenceFact, PreferenceMemory, PreferenceUpdateLog
from app.models.user import User


class PreferenceMergeService:
    """Merge incoming preference facts into structured memory."""

    async def merge_preferences(
        self,
        *,
        user_id: int,
        db: AsyncSession,
        fact_inputs: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        memory = await self._get_or_create_memory(user_id=user_id, db=db)
        results = []
        for fact_input in fact_inputs:
            result = await self._merge_one(
                user_id=user_id,
                db=db,
                memory=memory,
                fact_input=fact_input,
            )
            results.append(result)
        await self._refresh_legacy_profile(user_id=user_id, db=db)
        return results

    async def list_active_facts(
        self,
        *,
        user_id: int,
        db: AsyncSession,
    ) -> List[PreferenceFact]:
        await self.bootstrap_from_legacy_profile(user_id=user_id, db=db)
        result = await db.execute(
            select(PreferenceFact)
            .where(
                PreferenceFact.user_id == user_id,
                PreferenceFact.is_active.is_(True),
            )
        )
        return result.scalars().all()

    async def bootstrap_from_legacy_profile(
        self,
        *,
        user_id: int,
        db: AsyncSession,
    ) -> None:
        active = await db.execute(
            select(PreferenceFact.id).where(
                PreferenceFact.user_id == user_id,
                PreferenceFact.is_active.is_(True),
            ).limit(1)
        )
        if active.scalar_one_or_none():
            return

        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user is None:
            return

        fact_inputs: List[Dict[str, Any]] = []
        for allergy in self._parse_json_value(user.allergies) or []:
            fact_inputs.append(
                {
                    "namespace": "allergy",
                    "key": allergy,
                    "value": True,
                    "source_type": "explicit_user",
                    "source_domain": "legacy_profile",
                    "priority": 100,
                    "is_hard_constraint": True,
                    "allow_multiple": False,
                }
            )
        for preference in self._parse_json_value(user.dietary_preferences) or []:
            fact_inputs.append(
                {
                    "namespace": "dietary_preference",
                    "key": "favorite_item",
                    "value": preference,
                    "source_type": "explicit_user",
                    "source_domain": "legacy_profile",
                    "priority": 70,
                    "allow_multiple": True,
                }
            )
        if fact_inputs:
            await self.merge_preferences(user_id=user_id, db=db, fact_inputs=fact_inputs)

    async def _merge_one(
        self,
        *,
        user_id: int,
        db: AsyncSession,
        memory: PreferenceMemory,
        fact_input: Dict[str, Any],
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        namespace = fact_input["namespace"]
        key = fact_input["key"]
        value = fact_input["value"]
        normalized_value = self._normalize_value(value)
        source_type = fact_input.get("source_type") or "explicit_user"
        priority = fact_input.get("priority") or self._default_priority(namespace, key, source_type, value)
        is_hard_constraint = (
            fact_input.get("is_hard_constraint")
            if fact_input.get("is_hard_constraint") is not None
            else namespace == "allergy"
        )
        allow_multiple = (
            fact_input.get("allow_multiple")
            if fact_input.get("allow_multiple") is not None
            else self._default_allow_multiple(namespace, key)
        )
        confidence = float(fact_input.get("confidence") or 1.0)
        effective_days = fact_input.get("effective_days")
        effective_until = now + timedelta(days=effective_days) if effective_days else None
        summary_text = self._build_summary_text(namespace=namespace, key=key, value=value, source_type=source_type)

        result = await db.execute(
            select(PreferenceFact)
            .where(
                PreferenceFact.user_id == user_id,
                PreferenceFact.namespace == namespace,
                PreferenceFact.key == key,
                PreferenceFact.is_active.is_(True),
            )
        )
        existing_facts = result.scalars().all()

        same_value = next((fact for fact in existing_facts if fact.normalized_value == normalized_value), None)
        if same_value:
            await self._log_merge(
                db=db,
                memory=memory,
                user_id=user_id,
                fact=same_value,
                namespace=namespace,
                key=key,
                merge_action="Pass",
                conflict_detected=False,
                previous_value=value,
                new_value=value,
                reason="新信息与已有事实一致，跳过写入",
                source_type=source_type,
            )
            return {
                "namespace": namespace,
                "key": key,
                "merge_action": "Pass",
                "conflict_detected": False,
                "previous_value": self._parse_json_value(same_value.value_json),
                "new_value": value,
                "reason": "新信息与已有事实一致，跳过写入",
                "fact_id": same_value.id,
            }

        if allow_multiple:
            fact = PreferenceFact(
                memory_id=memory.id,
                user_id=user_id,
                namespace=namespace,
                key=key,
                value_json=json.dumps(value, ensure_ascii=False, default=str),
                normalized_value=normalized_value,
                value_type=type(value).__name__,
                source_type=source_type,
                source_domain=fact_input.get("source_domain"),
                confidence=confidence,
                priority=priority,
                is_hard_constraint=bool(is_hard_constraint),
                allow_multiple=True,
                effective_from=now,
                effective_until=effective_until,
                is_active=True,
                summary_text=summary_text,
            )
            db.add(fact)
            await db.flush()
            await self._log_merge(
                db=db,
                memory=memory,
                user_id=user_id,
                fact=fact,
                namespace=namespace,
                key=key,
                merge_action="Append",
                conflict_detected=bool(existing_facts),
                previous_value=self._parse_json_value(existing_facts[0].value_json) if existing_facts else None,
                new_value=value,
                reason="该偏好可与现有事实共存，追加为新事实",
                source_type=source_type,
            )
            return {
                "namespace": namespace,
                "key": key,
                "merge_action": "Append",
                "conflict_detected": bool(existing_facts),
                "previous_value": self._parse_json_value(existing_facts[0].value_json) if existing_facts else None,
                "new_value": value,
                "reason": "该偏好可与现有事实共存，追加为新事实",
                "fact_id": fact.id,
            }

        current = existing_facts[0] if existing_facts else None
        if current and self._should_update(current=current, new_priority=priority, new_confidence=confidence, new_source=source_type):
            current.is_active = False
            fact = PreferenceFact(
                memory_id=memory.id,
                user_id=user_id,
                namespace=namespace,
                key=key,
                value_json=json.dumps(value, ensure_ascii=False, default=str),
                normalized_value=normalized_value,
                value_type=type(value).__name__,
                source_type=source_type,
                source_domain=fact_input.get("source_domain"),
                confidence=confidence,
                priority=priority,
                is_hard_constraint=bool(is_hard_constraint),
                allow_multiple=False,
                effective_from=now,
                effective_until=effective_until,
                is_active=True,
                summary_text=summary_text,
            )
            db.add(fact)
            await db.flush()
            await self._log_merge(
                db=db,
                memory=memory,
                user_id=user_id,
                fact=fact,
                namespace=namespace,
                key=key,
                merge_action="Update",
                conflict_detected=True,
                previous_value=self._parse_json_value(current.value_json),
                new_value=value,
                reason="同一事实被更高优先级或更高可信度信息更新",
                source_type=source_type,
            )
            return {
                "namespace": namespace,
                "key": key,
                "merge_action": "Update",
                "conflict_detected": True,
                "previous_value": self._parse_json_value(current.value_json),
                "new_value": value,
                "reason": "同一事实被更高优先级或更高可信度信息更新",
                "fact_id": fact.id,
            }

        if current:
            await self._log_merge(
                db=db,
                memory=memory,
                user_id=user_id,
                fact=current,
                namespace=namespace,
                key=key,
                merge_action="Pass",
                conflict_detected=True,
                previous_value=self._parse_json_value(current.value_json),
                new_value=value,
                reason="检测到冲突，但现有事实优先级更高，保留旧值",
                source_type=source_type,
            )
            return {
                "namespace": namespace,
                "key": key,
                "merge_action": "Pass",
                "conflict_detected": True,
                "previous_value": self._parse_json_value(current.value_json),
                "new_value": value,
                "reason": "检测到冲突，但现有事实优先级更高，保留旧值",
                "fact_id": current.id,
            }

        fact = PreferenceFact(
            memory_id=memory.id,
            user_id=user_id,
            namespace=namespace,
            key=key,
            value_json=json.dumps(value, ensure_ascii=False, default=str),
            normalized_value=normalized_value,
            value_type=type(value).__name__,
            source_type=source_type,
            source_domain=fact_input.get("source_domain"),
            confidence=confidence,
            priority=priority,
            is_hard_constraint=bool(is_hard_constraint),
            allow_multiple=allow_multiple,
            effective_from=now,
            effective_until=effective_until,
            is_active=True,
            summary_text=summary_text,
        )
        db.add(fact)
        await db.flush()
        await self._log_merge(
            db=db,
            memory=memory,
            user_id=user_id,
            fact=fact,
            namespace=namespace,
            key=key,
            merge_action="Append" if allow_multiple else "Update",
            conflict_detected=False,
            previous_value=None,
            new_value=value,
            reason="首次写入新的偏好事实",
            source_type=source_type,
        )
        return {
            "namespace": namespace,
            "key": key,
            "merge_action": "Append" if allow_multiple else "Update",
            "conflict_detected": False,
            "previous_value": None,
            "new_value": value,
            "reason": "首次写入新的偏好事实",
            "fact_id": fact.id,
        }

    async def _get_or_create_memory(self, *, user_id: int, db: AsyncSession) -> PreferenceMemory:
        result = await db.execute(select(PreferenceMemory).where(PreferenceMemory.user_id == user_id).limit(1))
        memory = result.scalar_one_or_none()
        if memory:
            return memory
        memory = PreferenceMemory(user_id=user_id, name="default")
        db.add(memory)
        await db.flush()
        return memory

    async def _refresh_legacy_profile(self, *, user_id: int, db: AsyncSession) -> None:
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user is None:
            return
        facts = await self.list_active_facts(user_id=user_id, db=db)
        allergies = sorted(
            [
                fact.key
                for fact in facts
                if fact.namespace == "allergy" and self._parse_json_value(fact.value_json) is True
            ]
        )
        dietary_preferences = sorted(
            [
                self._parse_json_value(fact.value_json)
                for fact in facts
                if fact.namespace == "dietary_preference"
            ]
        )
        user.allergies = json.dumps(allergies, ensure_ascii=False)
        user.dietary_preferences = json.dumps(dietary_preferences, ensure_ascii=False)

    async def _log_merge(
        self,
        *,
        db: AsyncSession,
        memory: PreferenceMemory,
        user_id: int,
        fact: PreferenceFact,
        namespace: str,
        key: str,
        merge_action: str,
        conflict_detected: bool,
        previous_value: Any,
        new_value: Any,
        reason: str,
        source_type: str,
    ) -> None:
        log = PreferenceUpdateLog(
            memory_id=memory.id,
            user_id=user_id,
            fact_id=fact.id if fact else None,
            namespace=namespace,
            key=key,
            merge_action=merge_action,
            conflict_detected=conflict_detected,
            previous_value=json.dumps(previous_value, ensure_ascii=False, default=str) if previous_value is not None else None,
            new_value=json.dumps(new_value, ensure_ascii=False, default=str) if new_value is not None else None,
            reason=reason,
            source_type=source_type,
        )
        db.add(log)

    def _should_update(
        self,
        *,
        current: PreferenceFact,
        new_priority: int,
        new_confidence: float,
        new_source: str,
    ) -> bool:
        current_source_rank = self._source_priority(current.source_type)
        new_source_rank = self._source_priority(new_source)
        return (
            new_priority > current.priority
            or new_confidence > current.confidence
            or new_source_rank > current_source_rank
        )

    def _default_priority(self, namespace: str, key: str, source_type: str, value: Any) -> int:
        base = 50
        if namespace == "allergy":
            base = 100
        elif namespace in {"daily_preference", "trip_constraint"}:
            base = 85
        elif namespace in {"travel_preference", "budget_preference"}:
            base = 70
        if source_type in {"explicit_user", "recent_user"}:
            base += 10
        if isinstance(value, bool) and value:
            base += 5
        return base

    def _default_allow_multiple(self, namespace: str, key: str) -> bool:
        if namespace == "allergy":
            return False
        if key in {"travel_intensity", "budget_level", "spice_level"}:
            return False
        return True

    def _source_priority(self, source_type: str) -> int:
        mapping = {
            "medical_record": 100,
            "explicit_user": 90,
            "recent_user": 85,
            "feedback": 75,
            "behavior": 60,
            "model_inference": 40,
        }
        return mapping.get(source_type or "", 50)

    def _normalize_value(self, value: Any) -> str:
        if isinstance(value, str):
            return value.strip().lower()
        return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)

    def _build_summary_text(self, *, namespace: str, key: str, value: Any, source_type: str) -> str:
        return f"{namespace} {key}={value} source={source_type}"

    def _parse_json_value(self, raw: Any) -> Any:
        if raw is None:
            return None
        if isinstance(raw, (dict, list, bool, int, float)):
            return raw
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return raw
