"""Unified multimodal task orchestrator with ReAct autonomous loop."""

from __future__ import annotations

import json
import logging
from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.modes import UnifiedMode, normalize_mode
from app.core.react.agent_loop import ReActAgentLoop
from app.core.react.state import AgentLoopState
from app.core.tools.definitions import register_all_tools
from app.core.tools.executor import ToolExecutor
from app.core.tools.registry import ToolRegistry
from app.schemas.common.planning import PlanningPayload
from app.schemas.multimodal import UserIntentPacket
from app.services.dining.dining_service import DiningService
from app.services.health.calories import get_today_calories_for_user
from app.services.multimodal.input_normalizer import InputNormalizer
from app.services.travel.constraints import TravelConstraintBuilder
from app.services.travel.travel_service import TravelService
from app.services.user.ai_client import DeepSeekClient
from app.services.user.signin_logic import do_daily_signin
from app.services.user.user_context_service import UserContextService

logger = logging.getLogger(__name__)


ROUTE_MAP = {
    "analyze_menu": "/dining",
    "create_travel_plan": "/travel",
    "navigate_dining": "/dining",
    "navigate_travel": "/travel",
    "navigate_health": "/user/health",
    "navigate_user": "/user",
    "navigate_calculator": "/dining/calculator",
    "navigate_home": "/home",
    "user_signin": "/home",
    "get_today_calories": "/user/health",
}

MESSAGE_MAP = {
    "analyze_menu": "已完成菜单分析",
    "create_travel_plan": "已生成旅游规划",
    "navigate_dining": "正在打开智能餐饮",
    "navigate_travel": "正在打开智能出行",
    "navigate_health": "正在打开健康档案",
    "navigate_user": "正在打开用户中心",
    "navigate_calculator": "正在打开卡路里计算器",
    "navigate_home": "正在返回首页",
    "user_signin": "签到成功",
    "get_today_calories": "已为您查询今日卡路里",
}


def _build_global_registry() -> ToolRegistry:
    registry = ToolRegistry()
    register_all_tools(registry)
    return registry


_global_registry = _build_global_registry()


class TaskOrchestrator:
    """One orchestration layer for text, voice, and image entrypoints.

    Supports two execution paths:
    - **Pipeline mode** (default): deterministic service calls with ReAct tracing
    - **Autonomous mode**: LLM decides which tools to call via the ReAct loop
    """

    def __init__(self) -> None:
        self.normalizer = InputNormalizer()
        self.registry = _global_registry
        self.executor = ToolExecutor(self.registry, logger)
        self.react_loop = ReActAgentLoop(
            registry=self.registry,
            executor=self.executor,
            logger=logger,
        )

    async def execute(
        self,
        *,
        user_id: int,
        db: AsyncSession,
        payload: Dict[str, Any],
        primary_modality: str,
        domain_hint: Optional[str] = None,
        learning_mode: bool = False,
        mode: str | UnifiedMode | None = None,
        autonomous: bool = False,
    ) -> Dict[str, Any]:
        packet = await self.normalizer.normalize(
            user_id=user_id,
            payload=payload,
            primary_modality=primary_modality,
            domain_hint=domain_hint,
            mode=mode,
        )
        if packet.primary_modality == "voice" and not packet.domain_hint:
            try:
                ds = DeepSeekClient()
                packet.intent = await self.identify_intent_llm(packet, ds)
            except Exception:
                packet.intent = self._identify_intent(packet)
        else:
            packet.intent = self._identify_intent(packet)

        if autonomous and packet.intent in ("create_travel_plan", "analyze_menu"):
            return await self._execute_autonomous(
                packet=packet, db=db, learning_mode=learning_mode
            )

        if packet.intent == "create_travel_plan":
            data = await self._execute_travel(
                packet=packet, db=db, learning_mode=learning_mode,
            )
            return self._response(packet.intent, data=data, packet=packet)

        if packet.intent == "analyze_menu":
            data = await self._execute_dining(
                packet=packet, db=db, learning_mode=learning_mode,
            )
            return self._response(packet.intent, data=data, packet=packet)

        if packet.intent == "user_signin":
            data = await do_daily_signin(user_id, db)
            return self._response(
                packet.intent,
                data=data,
                packet=packet,
                message=f"签到成功，获得 {data.get('tokens_gained', 0)} Tokens，连续 {data.get('streak', 0)} 天",
            )

        if packet.intent == "get_today_calories":
            data = await get_today_calories_for_user(user_id, db)
            return self._response(packet.intent, data=data, packet=packet)

        return self._response(packet.intent or "navigate_home", data=None, packet=packet)

    # ------------------------------------------------------------------
    # Autonomous ReAct execution
    # ------------------------------------------------------------------
    async def _execute_autonomous(
        self,
        *,
        packet: UserIntentPacket,
        db: AsyncSession,
        learning_mode: bool,
    ) -> Dict[str, Any]:
        user_ctx = await UserContextService.build_travel_context(
            packet.user_id, db, query_text=packet.semantic_text,
        )
        extra_context = user_ctx.get("prompt_snippet", "")

        system_prompt = (
            "You are an intelligent lifestyle assistant. You have access to tools "
            "for weather lookup, restaurant search, attraction search, route planning, "
            "user preference lookup, dish analysis, calorie lookup, and image recognition. "
            "Use these tools to gather all necessary information, then produce a "
            "comprehensive plan or recommendation. Think step by step.\n"
            "When you have gathered enough data, return your final answer as a JSON "
            'object with key "result" containing the structured output.'
        )

        state = AgentLoopState(
            packet=packet,
            task_name=packet.intent or "general",
            evidence=list(packet.evidence),
        )

        ds_client = await DeepSeekClient.from_user_config(packet.user_id, db)
        await self.react_loop.run(
            state,
            llm_client=ds_client,
            system_prompt=system_prompt,
            extra_context=extra_context,
        )

        result: Dict[str, Any] = {
            "success": True,
            "intent": packet.intent,
            "route": ROUTE_MAP.get(packet.intent, "/home"),
            "route_params": {},
            "data": {
                "autonomous_answer": state.final_answer,
                "react_trace": [e.model_dump() for e in state.trace],
            },
            "message": MESSAGE_MAP.get(packet.intent, "处理完成"),
            "packet": packet.model_dump(mode="json"),
            "is_learning_mode": learning_mode,
        }
        return result

    # ------------------------------------------------------------------
    # Pipeline execution (existing deterministic paths)
    # ------------------------------------------------------------------
    async def _execute_dining(
        self,
        *,
        packet: UserIntentPacket,
        db: AsyncSession,
        learning_mode: bool,
    ) -> Dict[str, Any]:
        if packet.structured_payload.get("user_context_override"):
            user_ctx = dict(packet.structured_payload.get("user_context_override") or {})
        else:
            user_ctx = await UserContextService.build_dining_context(
                packet.user_id, db, query_text=packet.semantic_text,
            )
        profile = dict(user_ctx.get("profile") or {})
        self._apply_dining_constraints(packet=packet, user_ctx=user_ctx, profile=profile)
        profile["allergies"] = self._coerce_json_like(
            packet.structured_payload.get("user_allergies"),
            default=profile.get("allergies") or [],
        )
        profile["dietary_preferences"] = self._coerce_json_like(
            packet.structured_payload.get("dietary_preferences"),
            default=profile.get("dietary_preferences") or [],
        )
        user_ctx["profile"] = profile
        if packet.structured_payload.get("skip_user_config_query"):
            ds_client = DeepSeekClient()
        else:
            ds_client = await DeepSeekClient.from_user_config(packet.user_id, db)
        svc = DiningService(deepseek_client=ds_client)
        state = AgentLoopState(packet=packet, task_name="dining_analysis", evidence=list(packet.evidence))
        daily_status = self._build_dining_daily_status(packet.structured_payload)

        self.react_loop.record(
            state,
            thought="需要先把图片或文本整理成可分析的菜单语义。",
            action="menu_recognition",
            observation=(packet.semantic_text or "未提取到菜单文本")[:200],
        )

        result = await svc.recognize_and_analyze(
            image_base64=packet.structured_payload.get("image_base64"),
            user_allergies=self._dump_json(profile.get("allergies")),
            user_tags=packet.structured_payload.get("user_tags"),
            dietary_preferences=self._dump_json(profile.get("dietary_preferences")),
            forbidden_items=packet.structured_payload.get("forbidden_items") or profile.get("forbidden_foods"),
            learning_mode=learning_mode,
            daily_status=daily_status,
            mode=packet.mode.value,
            meal_budget=packet.structured_payload.get("meal_budget"),
            target_calories=packet.structured_payload.get("target_calories"),
            user_context_snippet=user_ctx.get("prompt_snippet"),
            user_context=user_ctx,
            recognized_menu_text=packet.semantic_text,
            source_evidence=state.evidence,
            weather_context=packet.structured_payload.get("weather_context"),
        )

        planning = PlanningPayload.model_validate(result["planning"])
        self.react_loop.record(
            state,
            thought="需要根据营养和过敏信息观察候选菜品。",
            action="nutrition_allergy_analysis",
            observation=(
                f"识别 {len(result.get('dishes', []))} 道菜，"
                f"命中过敏告警 {len(result.get('warnings', []))} 条"
            ),
        )
        self.react_loop.record(
            state,
            thought="需要筛出推荐并检查是否需要剔除风险项。",
            action="recommendation_filter",
            observation=(
                f"推荐 {len(result.get('recommendations', []))} 道菜，"
                f"失败校验 {', '.join(planning.failed_checks) or '无'}"
            ),
        )

        if planning.needs_replan and packet.mode != UnifiedMode.CONSERVATIVE:
            revised_mode = UnifiedMode.CONSERVATIVE
            self.react_loop.record(
                state,
                thought="当前推荐仍有风险，需要更保守地重排结果。",
                action="replan_recommendations",
                observation="切换到 conservative 模式重新生成推荐",
                revised_decision="use_conservative_mode",
            )
            packet.mode = revised_mode
            result = await svc.recognize_and_analyze(
                image_base64=packet.structured_payload.get("image_base64"),
                user_allergies=self._dump_json(profile.get("allergies")),
                user_tags=packet.structured_payload.get("user_tags"),
                dietary_preferences=self._dump_json(profile.get("dietary_preferences")),
                forbidden_items=packet.structured_payload.get("forbidden_items") or profile.get("forbidden_foods"),
                learning_mode=learning_mode,
                daily_status=daily_status,
                mode=packet.mode.value,
                meal_budget=packet.structured_payload.get("meal_budget"),
                target_calories=packet.structured_payload.get("target_calories"),
                user_context_snippet=user_ctx.get("prompt_snippet"),
                user_context=user_ctx,
                recognized_menu_text=packet.semantic_text,
                source_evidence=state.evidence,
                weather_context=packet.structured_payload.get("weather_context"),
            )
            planning = PlanningPayload.model_validate(result["planning"])

        self.react_loop.record(
            state,
            thought="需要生成最终解释并明确证据来源。",
            action="explanation_generation",
            observation=result.get("recommendation_reason") or "已生成推荐解释",
        )
        return self._attach_orchestration(result, packet=packet, state=state)

    async def _execute_travel(
        self,
        *,
        packet: UserIntentPacket,
        db: AsyncSession,
        learning_mode: bool,
    ) -> Dict[str, Any]:
        user_ctx = await UserContextService.build_travel_context(
            packet.user_id, db, query_text=packet.semantic_text,
        )
        self._apply_travel_constraints(packet=packet, user_ctx=user_ctx)
        constraint_set = TravelConstraintBuilder.build(
            voice_input=packet.structured_payload.get("voice_input"),
            text_input=packet.semantic_text or packet.structured_payload.get("text_input"),
            destination=packet.structured_payload.get("destination"),
            start_date=self._parse_date(packet.structured_payload.get("start_date")),
            end_date=self._parse_date(packet.structured_payload.get("end_date")),
            days=self._parse_int(packet.structured_payload.get("days")),
            preferences=packet.structured_payload.get("preferences"),
            structured_constraints=packet.structured_payload.get("constraint_set"),
            user_context=user_ctx,
        )
        packet.structured_payload["constraint_set"] = constraint_set.model_dump(mode="json")
        ds_client = await DeepSeekClient.from_user_config(packet.user_id, db)
        svc = TravelService(deepseek_client=ds_client)
        state = AgentLoopState(packet=packet, task_name="travel_planning", evidence=list(packet.evidence))

        result = await svc.generate_plan(
            voice_input=packet.structured_payload.get("voice_input"),
            text_input=packet.semantic_text or packet.structured_payload.get("text_input"),
            destination=packet.structured_payload.get("destination"),
            start_date=self._parse_date(packet.structured_payload.get("start_date")),
            end_date=self._parse_date(packet.structured_payload.get("end_date")),
            days=self._parse_int(packet.structured_payload.get("days")),
            preferences=packet.structured_payload.get("preferences"),
            learning_mode=learning_mode,
            plan_type=packet.structured_payload.get("plan_type") or "auto",
            mode=packet.mode.value,
            user_context_snippet=user_ctx.get("prompt_snippet"),
            user_context=user_ctx,
            source_evidence=state.evidence,
            constraint_set=packet.structured_payload.get("constraint_set"),
        )
        planning = PlanningPayload.model_validate(result["planning"])
        weather_check = self._find_check(planning, "weather_conflict")
        route_check = self._find_check(planning, "route_timeout")

        self.react_loop.record(
            state,
            thought="需要先理解天气条件对行程的影响。",
            action="weather_context_lookup",
            observation=weather_check.detail if weather_check else "无天气校验结果",
        )
        self.react_loop.record(
            state,
            thought="需要观察路线和景点排序是否合理。",
            action="route_assessment",
            observation=route_check.detail if route_check else "无路线校验结果",
        )
        self.react_loop.record(
            state,
            thought="需要根据校验结果判断是否必须重排。",
            action="validation_review",
            observation=f"失败校验：{', '.join(planning.failed_checks) or '无'}",
        )

        if planning.needs_replan:
            revised_payload = dict(packet.structured_payload)
            revised_decision = "keep_current_plan"
            if weather_check and weather_check.status == "failed":
                revised_payload["plan_type"] = "rainy"
                revised_decision = "switch_to_rainy_plan"
            elif route_check and route_check.status == "failed" and packet.mode != UnifiedMode.CONSERVATIVE:
                packet.mode = UnifiedMode.CONSERVATIVE
                revised_decision = "switch_to_conservative_mode"

            self.react_loop.record(
                state,
                thought="当前行程存在冲突，需要再次推理并补充调用。",
                action="travel_replan",
                observation=f"准备按 {revised_decision} 重新规划",
                revised_decision=revised_decision,
            )
            result = await svc.generate_plan(
                voice_input=revised_payload.get("voice_input"),
                text_input=packet.semantic_text or revised_payload.get("text_input"),
                destination=revised_payload.get("destination"),
                start_date=self._parse_date(revised_payload.get("start_date")),
                end_date=self._parse_date(revised_payload.get("end_date")),
                days=self._parse_int(revised_payload.get("days")),
                preferences=revised_payload.get("preferences"),
                learning_mode=learning_mode,
                plan_type=revised_payload.get("plan_type") or "auto",
                mode=packet.mode.value,
                user_context_snippet=user_ctx.get("prompt_snippet"),
                user_context=user_ctx,
                source_evidence=state.evidence,
                constraint_set=packet.structured_payload.get("constraint_set"),
            )

        return self._attach_orchestration(result, packet=packet, state=state)

    # ------------------------------------------------------------------
    # Intent identification: LLM-driven with keyword fallback
    # ------------------------------------------------------------------
    def _identify_intent(self, packet: UserIntentPacket) -> str:
        if packet.domain_hint == "dining" or packet.primary_modality == "image":
            return "analyze_menu"
        if packet.domain_hint == "travel" or packet.entities.get("domain_hint") == "travel":
            return "create_travel_plan"
        return self._keyword_intent(packet)

    async def identify_intent_llm(
        self,
        packet: UserIntentPacket,
        llm_client: DeepSeekClient,
    ) -> str:
        """Use LLM to classify user intent. Falls back to keywords on failure."""
        text = (packet.semantic_text or "").strip()
        if not text:
            return "navigate_home"

        if packet.domain_hint == "dining" or packet.primary_modality == "image":
            return "analyze_menu"
        if packet.domain_hint == "travel" or packet.entities.get("domain_hint") == "travel":
            return "create_travel_plan"

        valid_intents = list(ROUTE_MAP.keys())
        prompt = (
            "You are an intent classifier for a lifestyle assistant app.\n"
            f"Valid intents: {json.dumps(valid_intents)}\n\n"
            f"User text: \"{text}\"\n"
            f"Modality: {packet.primary_modality}\n\n"
            "Return ONLY the intent string, nothing else."
        )
        try:
            response = await llm_client.chat_completion(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=50,
            )
            intent = response.strip().strip('"').strip("'")
            if intent in ROUTE_MAP:
                return intent
        except Exception as exc:
            logger.warning("LLM intent classification failed, using keyword fallback: %s", exc)

        return self._keyword_intent(packet)

    @staticmethod
    def _keyword_intent(packet: UserIntentPacket) -> str:
        text = (packet.semantic_text or "").lower()
        if not text:
            return "navigate_home"
        if "签到" in text or "打卡" in text:
            return "user_signin"
        if "卡路里" in text or "今日摄入" in text or "今天吃了多少" in text:
            return "get_today_calories"
        if any(kw in text for kw in ["规划", "旅行", "旅游", "行程", "出行"]):
            return "create_travel_plan"
        if any(kw in text for kw in ["菜单", "吃饭", "点餐", "餐饮", "菜品"]):
            return "analyze_menu"
        if "健康" in text:
            return "navigate_health"
        if "用户中心" in text or "个人中心" in text or text == "我的":
            return "navigate_user"
        if "计算器" in text or "算热量" in text:
            return "navigate_calculator"
        if "餐饮" in text:
            return "navigate_dining"
        if "出行" in text or "旅游" in text:
            return "navigate_travel"
        return "navigate_home"

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _response(
        self,
        intent: str,
        *,
        data: Optional[Dict[str, Any]],
        packet: UserIntentPacket,
        message: Optional[str] = None,
    ) -> Dict[str, Any]:
        return {
            "success": True,
            "intent": intent,
            "route": ROUTE_MAP.get(intent, "/home"),
            "route_params": {},
            "data": data,
            "message": message or MESSAGE_MAP.get(intent, "处理完成"),
            "packet": packet,
        }

    def _attach_orchestration(
        self,
        result: Dict[str, Any],
        *,
        packet: UserIntentPacket,
        state: AgentLoopState,
    ) -> Dict[str, Any]:
        planning = PlanningPayload.model_validate(result["planning"])
        planning.extras["react_trace"] = [entry.model_dump() for entry in state.trace]
        planning.extras["intent_packet"] = packet.model_dump(mode="json")
        result["planning"] = planning
        result["react_trace"] = [entry.model_dump() for entry in state.trace]
        result["packet"] = packet.model_dump(mode="json")
        return result

    def _find_check(self, planning: PlanningPayload, key: str):
        for item in planning.validation_checks:
            if item.key == key:
                return item
        return None

    def _build_dining_daily_status(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if payload.get("daily_status") or payload.get("mood") or payload.get("energy_level"):
            return {
                "status_list": payload.get("daily_status") or [],
                "mood": payload.get("mood"),
                "energy_level": payload.get("energy_level"),
            }
        return None

    def _dump_json(self, value: Any) -> Optional[str]:
        if value is None:
            return None
        return json.dumps(value, ensure_ascii=False)

    def _parse_date(self, value: Any) -> Optional[date]:
        if not value:
            return None
        if isinstance(value, date):
            return value
        try:
            return date.fromisoformat(str(value))
        except ValueError:
            return None

    def _parse_int(self, value: Any) -> Optional[int]:
        if value is None or value == "":
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _coerce_json_like(self, value: Any, *, default: Any):
        if value is None:
            return default
        if isinstance(value, (list, dict)):
            return value
        if isinstance(value, str):
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return default
        return default

    def _apply_dining_constraints(
        self,
        *,
        packet: UserIntentPacket,
        user_ctx: Dict[str, Any],
        profile: Dict[str, Any],
    ) -> None:
        constraints = user_ctx.get("resolved_constraints") or []
        allergies = list(profile.get("allergies") or [])
        preferences = list(profile.get("dietary_preferences") or [])
        forbidden_items = list(packet.structured_payload.get("forbidden_items") or profile.get("forbidden_foods") or [])
        for item in constraints:
            if item.get("namespace") == "allergy" and item.get("value") is True and item.get("key") not in allergies:
                allergies.append(item.get("key"))
            if item.get("namespace") == "dietary_preference":
                value = str(item.get("value"))
                if value not in preferences:
                    preferences.append(value)
            if item.get("namespace") == "daily_preference":
                value = str(item.get("value"))
                if value not in preferences:
                    preferences.append(value)
            if item.get("namespace") in {"forbidden_food", "food_avoidance", "dietary_forbidden"}:
                value = str(item.get("value") or item.get("key"))
                if value and value not in forbidden_items:
                    forbidden_items.append(value)
        profile["allergies"] = allergies
        profile["dietary_preferences"] = preferences
        profile["forbidden_foods"] = forbidden_items
        packet.structured_payload["forbidden_items"] = forbidden_items or None

    def _apply_travel_constraints(
        self,
        *,
        packet: UserIntentPacket,
        user_ctx: Dict[str, Any],
    ) -> None:
        constraints = user_ctx.get("resolved_constraints") or []
        preferences = list(packet.structured_payload.get("preferences") or [])
        for item in constraints:
            namespace = item.get("namespace")
            key = item.get("key")
            value = str(item.get("value"))
            if namespace == "travel_preference" and value not in preferences:
                preferences.append(value)
            if namespace == "budget_preference" and "low" in value.lower():
                if "经济实惠" not in preferences:
                    preferences.append("经济实惠")
            if namespace == "trip_constraint" and ("walk" in key.lower() or "路" in key):
                if "少走路" not in preferences:
                    preferences.append("少走路")
            if namespace == "daily_preference" and ("rain" in value.lower() or "下雨" in value):
                packet.structured_payload["plan_type"] = "rainy"
        packet.structured_payload["preferences"] = preferences or None
