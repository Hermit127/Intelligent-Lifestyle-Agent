"""LLM-driven ReAct agent loop with autonomous tool selection."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.core.react.state import AgentLoopState, ReActTraceEntry
from app.core.tools.executor import ToolExecutor
from app.core.tools.registry import ToolRegistry


class ReActAgentLoop:
    """Autonomous Reasoning-Action-Observation loop powered by LLM tool calling.

    The LLM decides which tool to invoke at each step.  The executor runs
    the chosen tool, and the observation is fed back for the next reasoning
    round.  The loop terminates when the LLM emits a final answer or the
    step budget is exhausted.
    """

    def __init__(
        self,
        registry: ToolRegistry | None = None,
        executor: ToolExecutor | None = None,
        logger: logging.Logger | None = None,
        max_steps: int | None = None,
    ) -> None:
        self.logger = logger or logging.getLogger(__name__)
        self.registry = registry or ToolRegistry()
        self.executor = executor or ToolExecutor(self.registry, self.logger)
        self.max_steps = max_steps or settings.REACT_MAX_STEPS

    # ------------------------------------------------------------------
    # Backward-compatible manual recording (used by orchestrator)
    # ------------------------------------------------------------------
    def record(
        self,
        state: AgentLoopState,
        *,
        thought: str,
        action: str,
        observation: str,
        revised_decision: Optional[str] = None,
    ) -> None:
        step = len(state.trace) + 1
        entry = ReActTraceEntry(
            step=step,
            thought=thought,
            action=action,
            observation=observation,
            revised_decision=revised_decision,
        )
        state.trace.append(entry)
        self.logger.info("react step=%d thought=%s action=%s", step, thought, action)

    # ------------------------------------------------------------------
    # Autonomous LLM-driven loop
    # ------------------------------------------------------------------
    async def run(
        self,
        state: AgentLoopState,
        *,
        llm_client: Any,
        system_prompt: str | None = None,
        extra_context: str = "",
    ) -> AgentLoopState:
        """Run the full ReAct loop until the LLM finishes or budget runs out."""

        tools_schema = self._build_tools_schema()
        messages = self._build_initial_messages(state, system_prompt, extra_context)

        for _ in range(self.max_steps):
            if state.finished:
                break

            if tools_schema:
                response = await llm_client.chat_completion_with_tools(
                    messages=messages,
                    tools=tools_schema,
                    tool_choice="auto",
                    temperature=0.2,
                    max_tokens=2000,
                )
            else:
                text = await llm_client.chat_completion(
                    messages=messages,
                    temperature=0.2,
                    max_tokens=2000,
                )
                response = {"role": "assistant", "content": text}

            tool_calls = response.get("tool_calls")
            content = response.get("content")

            if not tool_calls:
                state.final_answer = content or ""
                state.finished = True
                self.record(
                    state,
                    thought="LLM decided to return final answer.",
                    action="finish",
                    observation=state.final_answer[:500],
                )
                break

            messages.append(response)

            for tc in tool_calls:
                fn = tc.get("function", {})
                tool_name = fn.get("name", "")
                raw_args = fn.get("arguments", "{}")
                try:
                    tool_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                except json.JSONDecodeError:
                    tool_args = {}

                thought = content or f"Need to call {tool_name}"
                observation: str

                if self.registry.has(tool_name):
                    try:
                        result = await self.executor.run(tool_name, tool_args)
                        obs_raw = result.output
                        if isinstance(obs_raw, dict):
                            observation = json.dumps(obs_raw, ensure_ascii=False, default=str)[:3000]
                        else:
                            observation = str(obs_raw)[:3000]
                    except Exception as exc:
                        observation = f"Tool error: {exc}"
                        self.logger.warning("tool %s failed: %s", tool_name, exc)
                else:
                    observation = f"Tool '{tool_name}' not registered."
                    self.logger.warning("LLM requested unknown tool: %s", tool_name)

                self.record(
                    state,
                    thought=thought,
                    action=tool_name,
                    observation=observation,
                )

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.get("id", ""),
                    "content": observation,
                })

        if not state.finished:
            state.finished = True
            state.final_answer = self._summarize_from_trace(state)

        return state

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _build_tools_schema(self) -> List[Dict[str, Any]]:
        schemas: List[Dict[str, Any]] = []
        for name, defn in self.registry._definitions.items():
            try:
                json_schema = defn.input_model.model_json_schema()
            except Exception:
                json_schema = {"type": "object", "properties": {}}

            json_schema.pop("title", None)
            schemas.append({
                "type": "function",
                "function": {
                    "name": name,
                    "description": json_schema.pop("description", name),
                    "parameters": json_schema,
                },
            })
        return schemas

    def _build_initial_messages(
        self,
        state: AgentLoopState,
        system_prompt: str | None,
        extra_context: str,
    ) -> List[Dict[str, str]]:
        sys = system_prompt or (
            "You are an intelligent lifestyle assistant that plans travel itineraries "
            "and recommends healthy dining options. Use the provided tools to gather "
            "real-time information (weather, restaurants, routes, user preferences) "
            "before producing your final answer. Think step by step. "
            "When you have enough information, respond with your final answer directly "
            "(without calling any tool)."
        )

        user_text = state.packet.semantic_text or ""
        task = state.task_name
        mode = state.packet.mode.value if state.packet.mode else "standard"
        entities = json.dumps(state.packet.entities, ensure_ascii=False, default=str)

        user_msg = (
            f"Task: {task}\n"
            f"User input: {user_text}\n"
            f"Mode: {mode}\n"
            f"Entities: {entities}\n"
        )
        if extra_context:
            user_msg += f"\nAdditional context:\n{extra_context}\n"

        return [
            {"role": "system", "content": sys},
            {"role": "user", "content": user_msg},
        ]

    @staticmethod
    def _summarize_from_trace(state: AgentLoopState) -> str:
        parts = []
        for entry in state.trace[-5:]:
            parts.append(f"[{entry.action}] {entry.observation[:200]}")
        return "\n".join(parts) or "No observations collected."
