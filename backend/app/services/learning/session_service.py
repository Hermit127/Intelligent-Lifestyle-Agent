"""Interactive learning-mode session service."""

from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.modes import UnifiedMode, normalize_mode
from app.models.learning_session import LearningSession
from app.models.user import User
from app.schemas.common.planning import PlanningPayload
from app.schemas.common.reasoning import ReasoningPayload
from app.schemas.learning import LearningDomain, LearningStage
from app.services.generation.gier_pipeline import GIERPipeline
from app.services.dining.dining_service import DiningService
from app.services.travel.travel_service import TravelService
from app.services.user.ai_client import DeepSeekClient
from app.services.user.user_context_service import UserContextService


class LearningSessionService:
    """Stateful teaching loop built on top of planning snapshots."""

    STAGE_ORDER = [
        LearningStage.REQUIREMENT_ANALYSIS,
        LearningStage.RESOURCE_RETRIEVAL,
        LearningStage.DECISION_MAKING,
        LearningStage.VALIDATION,
    ]

    @classmethod
    async def start_session(
        cls,
        *,
        user_id: int,
        db: AsyncSession,
        domain: LearningDomain,
        task_payload: Dict[str, Any],
        mode: str | None,
    ) -> Dict[str, Any]:
        normalized_mode = normalize_mode(mode, default=UnifiedMode.STANDARD)
        result = await cls._run_domain_task(
            user_id=user_id,
            db=db,
            domain=domain,
            task_payload=task_payload,
            mode=normalized_mode,
        )
        planning = PlanningPayload.model_validate(result["planning"])
        reasoning = ReasoningPayload.model_validate(result["reasoning"])
        validation_result = cls._extract_validation_result(planning)

        session = LearningSession(
            user_id=user_id,
            domain=domain.value,
            mode=normalized_mode.value,
            current_stage=LearningStage.REQUIREMENT_ANALYSIS.value,
            task_payload=json.dumps(task_payload, ensure_ascii=False, default=str),
            follow_up_points="[]",
            confirmed_constraints="{}",
            last_validation_result=json.dumps(validation_result, ensure_ascii=False),
            planning_snapshot=json.dumps(planning.model_dump(mode="json"), ensure_ascii=False),
            reasoning_snapshot=json.dumps(reasoning.model_dump(mode="json"), ensure_ascii=False),
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)

        return {
            "session": cls._serialize_session(session),
            "state": cls._build_state(planning, reasoning),
        }

    @classmethod
    async def next_step(
        cls,
        *,
        user_id: int,
        db: AsyncSession,
        session_id: int,
    ) -> Dict[str, Any]:
        session = await cls._get_session(user_id=user_id, db=db, session_id=session_id)
        reasoning = ReasoningPayload.model_validate(json.loads(session.reasoning_snapshot))
        current_stage = LearningStage(session.current_stage)
        layer = reasoning.layers.get(current_stage.value)
        next_stage = cls._next_stage(current_stage)
        session.current_stage = next_stage.value
        await db.commit()
        await db.refresh(session)

        return {
            "session": cls._serialize_session(session),
            "current_layer": current_stage.value,
            "layer_title": layer.title if layer else current_stage.value,
            "layer_summary": layer.summary if layer else None,
            "items": [
                {"key": item.key, "detail": item.detail}
                for item in (layer.items if layer else [])
            ],
        }

    @classmethod
    async def ask_why(
        cls,
        *,
        user_id: int,
        db: AsyncSession,
        session_id: int,
        question: str,
        target_option: Optional[str],
    ) -> Dict[str, Any]:
        session = await cls._get_session(user_id=user_id, db=db, session_id=session_id)
        planning = PlanningPayload.model_validate(json.loads(session.planning_snapshot))
        reasoning = ReasoningPayload.model_validate(json.loads(session.reasoning_snapshot))

        follow_up_points = cls._load_json(session.follow_up_points, [])
        follow_up_points.append(question)
        session.follow_up_points = json.dumps(follow_up_points, ensure_ascii=False)

        answer, cited_layers, suggested_next_stage = cls._build_why_answer(
            question=question,
            target_option=target_option,
            planning=planning,
            reasoning=reasoning,
            domain=LearningDomain(session.domain),
        )
        ds_client = await DeepSeekClient.from_user_config(user_id, db)
        learning_generation = await GIERPipeline.for_scene(
            scene="learning_teaching_text",
            deepseek_client=ds_client,
        ).run(
            domain="learning",
            scene="learning_teaching_text",
            instruction="修订学习模式教学文本，让解释更诚实、有用，并明确哪些点仍需验证或可能与约束冲突。",
            seed_text=answer,
            structured_context={
                "headline": "学习模式解释",
                "summary": answer,
                "question": question,
                "target_option": target_option,
                "cited_layers": cited_layers,
                "failed_checks": planning.failed_checks,
                "needs_confirmation_items": [
                    "用户是否继续追加约束",
                    "外部条件是否发生变化",
                ],
            },
        )
        answer = learning_generation.final_text
        await db.commit()
        await db.refresh(session)

        return {
            "session": cls._serialize_session(session),
            "answer": answer,
            "cited_layers": cited_layers,
            "suggested_next_stage": suggested_next_stage,
            "generation_pipeline": learning_generation.model_dump(mode="json"),
        }

    @classmethod
    async def confirm_constraint(
        cls,
        *,
        user_id: int,
        db: AsyncSession,
        session_id: int,
        constraint_key: str,
        constraint_value: Any,
        note: Optional[str],
    ) -> Dict[str, Any]:
        session = await cls._get_session(user_id=user_id, db=db, session_id=session_id)
        constraints = cls._load_json(session.confirmed_constraints, {})
        constraints[constraint_key] = constraint_value
        session.confirmed_constraints = json.dumps(constraints, ensure_ascii=False, default=str)

        if note:
            follow_up_points = cls._load_json(session.follow_up_points, [])
            follow_up_points.append(note)
            session.follow_up_points = json.dumps(follow_up_points, ensure_ascii=False)

        suggested_action = cls._suggest_constraint_action(constraint_key, constraint_value)
        await db.commit()
        await db.refresh(session)

        return {
            "session": cls._serialize_session(session),
            "confirmed_constraints": constraints,
            "suggested_action": suggested_action,
        }

    @classmethod
    async def replan(
        cls,
        *,
        user_id: int,
        db: AsyncSession,
        session_id: int,
        extra_constraints: Dict[str, Any],
    ) -> Dict[str, Any]:
        session = await cls._get_session(user_id=user_id, db=db, session_id=session_id)
        domain = LearningDomain(session.domain)
        task_payload = cls._load_json(session.task_payload, {})
        confirmed_constraints = cls._load_json(session.confirmed_constraints, {})
        merged_constraints = {**confirmed_constraints, **(extra_constraints or {})}

        task_payload = cls._apply_constraints(
            domain=domain,
            task_payload=task_payload,
            constraints=merged_constraints,
        )
        normalized_mode = normalize_mode(session.mode, default=UnifiedMode.STANDARD)
        result = await cls._run_domain_task(
            user_id=user_id,
            db=db,
            domain=domain,
            task_payload=task_payload,
            mode=normalized_mode,
        )
        planning = PlanningPayload.model_validate(result["planning"])
        reasoning = ReasoningPayload.model_validate(result["reasoning"])
        validation_result = cls._extract_validation_result(planning)

        session.task_payload = json.dumps(task_payload, ensure_ascii=False, default=str)
        session.confirmed_constraints = json.dumps(merged_constraints, ensure_ascii=False, default=str)
        session.current_stage = LearningStage.REQUIREMENT_ANALYSIS.value
        session.last_validation_result = json.dumps(validation_result, ensure_ascii=False)
        session.planning_snapshot = json.dumps(planning.model_dump(mode="json"), ensure_ascii=False)
        session.reasoning_snapshot = json.dumps(reasoning.model_dump(mode="json"), ensure_ascii=False)
        await db.commit()
        await db.refresh(session)

        return {
            "session": cls._serialize_session(session),
            "state": cls._build_state(planning, reasoning),
        }

    @classmethod
    async def _run_domain_task(
        cls,
        *,
        user_id: int,
        db: AsyncSession,
        domain: LearningDomain,
        task_payload: Dict[str, Any],
        mode: UnifiedMode,
    ) -> Dict[str, Any]:
        if domain == LearningDomain.TRAVEL:
            return await cls._run_travel_task(
                user_id=user_id,
                db=db,
                task_payload=task_payload,
                mode=mode,
            )
        if domain == LearningDomain.DINING:
            return await cls._run_dining_task(
                user_id=user_id,
                db=db,
                task_payload=task_payload,
                mode=mode,
            )
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unsupported learning domain")

    @classmethod
    async def _run_travel_task(
        cls,
        *,
        user_id: int,
        db: AsyncSession,
        task_payload: Dict[str, Any],
        mode: UnifiedMode,
    ) -> Dict[str, Any]:
        ds_client = await DeepSeekClient.from_user_config(user_id, db)
        user_ctx = await UserContextService.build_travel_context(
            user_id,
            db,
            query_text=str(task_payload.get("text_input") or task_payload.get("voice_input") or task_payload.get("destination") or ""),
        )
        svc = TravelService(deepseek_client=ds_client)
        return await svc.generate_plan(
            voice_input=task_payload.get("voice_input"),
            text_input=task_payload.get("text_input"),
            destination=task_payload.get("destination"),
            start_date=cls._parse_date(task_payload.get("start_date")),
            end_date=cls._parse_date(task_payload.get("end_date")),
            days=cls._parse_int(task_payload.get("days")),
            preferences=list(task_payload.get("preferences") or []) or None,
            learning_mode=True,
            plan_type=task_payload.get("plan_type") or "auto",
            mode=mode.value,
            user_context_snippet=user_ctx.get("prompt_snippet"),
            user_context=user_ctx,
        )

    @classmethod
    async def _run_dining_task(
        cls,
        *,
        user_id: int,
        db: AsyncSession,
        task_payload: Dict[str, Any],
        mode: UnifiedMode,
    ) -> Dict[str, Any]:
        if not task_payload.get("image_base64"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Dining learning session requires image_base64",
            )

        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

        ds_client = await DeepSeekClient.from_user_config(user_id, db)
        user_ctx = await UserContextService.build_dining_context(
            user_id,
            db,
            query_text=str(task_payload.get("image_base64") or task_payload.get("user_tags") or "dining preferences"),
        )
        svc = DiningService(deepseek_client=ds_client)
        return await svc.recognize_and_analyze(
            image_base64=task_payload["image_base64"],
            user_allergies=user.allergies,
            user_tags=list(task_payload.get("user_tags") or []) or None,
            dietary_preferences=user.dietary_preferences,
            learning_mode=True,
            daily_status=cls._normalize_dining_daily_status(task_payload),
            mode=mode.value,
            meal_budget=cls._parse_int(task_payload.get("meal_budget")),
            target_calories=cls._parse_int(task_payload.get("target_calories")),
            user_context_snippet=user_ctx.get("prompt_snippet"),
            user_context=user_ctx,
        )

    @classmethod
    async def _get_session(
        cls,
        *,
        user_id: int,
        db: AsyncSession,
        session_id: int,
    ) -> LearningSession:
        result = await db.execute(
            select(LearningSession).where(
                LearningSession.id == session_id,
                LearningSession.user_id == user_id,
            )
        )
        session = result.scalar_one_or_none()
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="学习会话不存在")
        return session

    @classmethod
    def _serialize_session(cls, session: LearningSession) -> Dict[str, Any]:
        return {
            "session_id": session.id,
            "domain": session.domain,
            "current_stage": session.current_stage,
            "follow_up_points": cls._load_json(session.follow_up_points, []),
            "confirmed_constraints": cls._load_json(session.confirmed_constraints, {}),
            "last_validation_result": cls._load_json(session.last_validation_result, {}),
            "created_at": session.created_at,
            "updated_at": session.updated_at,
        }

    @classmethod
    def _build_state(
        cls,
        planning: PlanningPayload,
        reasoning: ReasoningPayload,
    ) -> Dict[str, Any]:
        return {
            "planning": planning,
            "reasoning": reasoning,
            "validation_checks": planning.validation_checks,
            "failed_checks": planning.failed_checks,
            "adjustment_actions": planning.adjustment_actions,
        }

    @classmethod
    def _extract_validation_result(cls, planning: PlanningPayload) -> Dict[str, Any]:
        return {
            "validation_checks": [check.model_dump() for check in planning.validation_checks],
            "failed_checks": planning.failed_checks,
            "adjustment_actions": planning.adjustment_actions,
            "needs_replan": planning.needs_replan,
        }

    @classmethod
    def _build_why_answer(
        cls,
        *,
        question: str,
        target_option: Optional[str],
        planning: PlanningPayload,
        reasoning: ReasoningPayload,
        domain: LearningDomain,
    ) -> tuple[str, List[str], Optional[str]]:
        q = (question or "").lower()
        target = (target_option or "").strip()
        cited_layers: List[str] = []

        validation_layer = reasoning.layers.get(LearningStage.VALIDATION.value)
        decision_layer = reasoning.layers.get(LearningStage.DECISION_MAKING.value)
        requirement_layer = reasoning.layers.get(LearningStage.REQUIREMENT_ANALYSIS.value)

        if "下雨" in q:
            cited_layers = [LearningStage.VALIDATION.value, LearningStage.DECISION_MAKING.value]
            weather_check = next((c for c in planning.validation_checks if c.key == "weather_conflict"), None)
            detail = weather_check.detail if weather_check else "当前缺少明确天气冲突数据"
            return (
                f"如果下雨，我会优先参考天气校验结果并调整到室内或雨天友好的方案。{detail}",
                cited_layers,
                LearningStage.VALIDATION.value,
            )

        if "为什么不推荐" in q or target:
            cited_layers = [LearningStage.DECISION_MAKING.value, LearningStage.VALIDATION.value]
            recommended_titles = {
                item.title
                for section in planning.sections
                for item in section.items
                if section.key in {"recommended_dishes", "attractions", "itinerary"}
            }
            if target and target not in recommended_titles:
                return (
                    f"`{target}` 没进入最终结果，通常是因为它在候选筛选时不如当前方案匹配需求，或者触发了更高风险/更低优先级的校验结果。",
                    cited_layers,
                    LearningStage.DECISION_MAKING.value,
                )
            return (
                "当前推荐是按候选生成、模式权重和校验结果共同筛出来的；如果你指定某个候选项，我可以继续解释它在哪一步被降权。",
                cited_layers,
                LearningStage.DECISION_MAKING.value,
            )

        if "走太多路" in q or "太多路" in q:
            cited_layers = [LearningStage.REQUIREMENT_ANALYSIS.value, LearningStage.VALIDATION.value]
            route_check = next((c for c in planning.validation_checks if c.key == "route_timeout"), None)
            route_detail = route_check.detail if route_check else "目前没有完整路线时长数据"
            return (
                f"如果你不想走太多路，我会把它提升为明确约束，并重新压缩跨点移动。{route_detail}",
                cited_layers,
                LearningStage.REQUIREMENT_ANALYSIS.value,
            )

        fallback_bits = []
        if requirement_layer and requirement_layer.summary:
            cited_layers.append(LearningStage.REQUIREMENT_ANALYSIS.value)
            fallback_bits.append(requirement_layer.summary)
        if decision_layer and decision_layer.summary:
            cited_layers.append(LearningStage.DECISION_MAKING.value)
            fallback_bits.append(decision_layer.summary)
        if validation_layer and validation_layer.summary:
            cited_layers.append(LearningStage.VALIDATION.value)
            fallback_bits.append(validation_layer.summary)
        answer = "；".join(fallback_bits) or f"当前{domain.value}学习会话已记录你的问题，可以继续追问更具体的候选或约束。"
        return answer, cited_layers, None

    @classmethod
    def _suggest_constraint_action(cls, constraint_key: str, constraint_value: Any) -> str:
        lower_key = (constraint_key or "").lower()
        lower_value = str(constraint_value).lower()
        if "walk" in lower_key or "路" in constraint_key or "walk" in lower_value:
            return "已记录少走路约束，建议调用 /learning/replan 生成低强度或更紧凑路线"
        if "rain" in lower_key or "雨" in constraint_key or "下雨" in lower_value:
            return "已记录天气敏感约束，建议切换雨天方案后重新规划"
        if "budget" in lower_key or "预算" in constraint_key:
            return "已记录预算约束，建议重新规划以压缩成本"
        return "约束已记录，可继续调用 /learning/replan 让系统基于该约束重新规划"

    @classmethod
    def _apply_constraints(
        cls,
        *,
        domain: LearningDomain,
        task_payload: Dict[str, Any],
        constraints: Dict[str, Any],
    ) -> Dict[str, Any]:
        updated = dict(task_payload)
        if domain == LearningDomain.TRAVEL:
            preferences = list(updated.get("preferences") or [])
            for key, value in constraints.items():
                text = f"{key} {value}".lower()
                if "walk" in text or "走路" in text or "路程" in text:
                    for item in ["低强度", "休闲", "少走路"]:
                        if item not in preferences:
                            preferences.append(item)
                if "rain" in text or "下雨" in text:
                    updated["plan_type"] = "rainy"
            updated["preferences"] = preferences
        elif domain == LearningDomain.DINING:
            for key, value in constraints.items():
                if key in {"meal_budget", "target_calories"}:
                    updated[key] = value
                if "allergy" in key.lower() or "过敏" in key:
                    updated.setdefault("user_tags", [])
                    updated["user_tags"] = list(updated["user_tags"]) + [str(value)]
        return updated

    @classmethod
    def _next_stage(cls, stage: LearningStage) -> LearningStage:
        idx = cls.STAGE_ORDER.index(stage)
        return cls.STAGE_ORDER[(idx + 1) % len(cls.STAGE_ORDER)]

    @staticmethod
    def _load_json(raw: str, default: Any) -> Any:
        try:
            return json.loads(raw) if raw else default
        except (json.JSONDecodeError, TypeError):
            return default

    @staticmethod
    def _parse_date(value: Any) -> Optional[date]:
        if not value:
            return None
        if isinstance(value, date):
            return value
        try:
            return date.fromisoformat(str(value))
        except ValueError:
            return None

    @staticmethod
    def _normalize_dining_daily_status(task_payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if isinstance(task_payload.get("daily_status"), dict):
            return task_payload.get("daily_status")
        if task_payload.get("daily_status") or task_payload.get("mood") or task_payload.get("energy_level"):
            return {
                "status_list": task_payload.get("daily_status") or [],
                "mood": task_payload.get("mood"),
                "energy_level": task_payload.get("energy_level"),
            }
        return None

    @staticmethod
    def _parse_int(value: Any) -> Optional[int]:
        if value is None or value == "":
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
