"""
ReAct agent loop tests.
Covers: run() with mocked LLM, record(), _build_tools_schema,
        _build_initial_messages, _summarize_from_trace.
"""
import json
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import BaseModel

from app.core.react.agent_loop import ReActAgentLoop
from app.core.react.state import AgentLoopState, ReActTraceEntry
from app.core.tools.base import ToolDefinition, ToolExecutionResult
from app.core.tools.registry import ToolRegistry
from app.schemas.multimodal import UserIntentPacket
from app.constants.modes import UnifiedMode


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
class _DummyInput(BaseModel):
    """Dummy input for testing."""
    query: str = "test"


def _make_state(**overrides) -> AgentLoopState:
    packet = UserIntentPacket(
        user_id=1,
        primary_modality="text",
        semantic_text="plan a trip to Suzhou",
        entities={"destination": "Suzhou"},
        mode=UnifiedMode.STANDARD,
    )
    defaults = dict(
        task_name="travel_plan",
        packet=packet,
    )
    defaults.update(overrides)
    return AgentLoopState(**defaults)


def _make_registry_with_tool(tool_name: str = "get_weather"):
    registry = ToolRegistry()
    defn = ToolDefinition(
        name=tool_name,
        input_model=_DummyInput,
        output_model=None,
        handler=AsyncMock(return_value={"temp": 25}),
    )
    registry.register(defn)
    return registry


# ---------------------------------------------------------------------------
# record()
# ---------------------------------------------------------------------------
class TestRecord:
    def test_appends_trace(self):
        loop = ReActAgentLoop()
        state = _make_state()
        loop.record(state, thought="think", action="do", observation="see")
        assert len(state.trace) == 1
        assert state.trace[0].step == 1
        assert state.trace[0].thought == "think"

    def test_increments_step(self):
        loop = ReActAgentLoop()
        state = _make_state()
        loop.record(state, thought="t1", action="a1", observation="o1")
        loop.record(state, thought="t2", action="a2", observation="o2")
        assert state.trace[1].step == 2


# ---------------------------------------------------------------------------
# _build_tools_schema
# ---------------------------------------------------------------------------
class TestBuildToolsSchema:
    def test_with_tool(self):
        registry = _make_registry_with_tool()
        loop = ReActAgentLoop(registry=registry)
        schemas = loop._build_tools_schema()
        assert len(schemas) == 1
        assert schemas[0]["type"] == "function"
        assert schemas[0]["function"]["name"] == "get_weather"

    def test_empty_registry(self):
        loop = ReActAgentLoop(registry=ToolRegistry())
        assert loop._build_tools_schema() == []


# ---------------------------------------------------------------------------
# _build_initial_messages
# ---------------------------------------------------------------------------
class TestBuildInitialMessages:
    def test_default_system_prompt(self):
        loop = ReActAgentLoop()
        state = _make_state()
        msgs = loop._build_initial_messages(state, None, "")
        assert msgs[0]["role"] == "system"
        assert "lifestyle assistant" in msgs[0]["content"]
        assert msgs[1]["role"] == "user"
        assert "Suzhou" in msgs[1]["content"]

    def test_custom_system_prompt(self):
        loop = ReActAgentLoop()
        state = _make_state()
        msgs = loop._build_initial_messages(state, "Custom prompt", "")
        assert msgs[0]["content"] == "Custom prompt"

    def test_extra_context(self):
        loop = ReActAgentLoop()
        state = _make_state()
        msgs = loop._build_initial_messages(state, None, "weather is rainy")
        assert "weather is rainy" in msgs[1]["content"]


# ---------------------------------------------------------------------------
# _summarize_from_trace
# ---------------------------------------------------------------------------
class TestSummarizeFromTrace:
    def test_empty_trace(self):
        state = _make_state()
        result = ReActAgentLoop._summarize_from_trace(state)
        assert result == "No observations collected."

    def test_with_entries(self):
        state = _make_state()
        state.trace.append(
            ReActTraceEntry(step=1, thought="t", action="act", observation="obs1")
        )
        state.trace.append(
            ReActTraceEntry(step=2, thought="t", action="fin", observation="obs2")
        )
        result = ReActAgentLoop._summarize_from_trace(state)
        assert "[act]" in result
        assert "[fin]" in result


# ---------------------------------------------------------------------------
# run() -- LLM returns final answer directly
# ---------------------------------------------------------------------------
class TestRunFinalAnswer:
    @pytest.mark.asyncio
    async def test_no_tool_calls(self):
        llm = AsyncMock()
        llm.chat_completion_with_tools = AsyncMock(
            return_value={"role": "assistant", "content": "Here is your plan."}
        )
        loop = ReActAgentLoop(registry=_make_registry_with_tool(), max_steps=5)
        state = _make_state()
        result = await loop.run(state, llm_client=llm)
        assert result.finished
        assert result.final_answer == "Here is your plan."

    @pytest.mark.asyncio
    async def test_empty_registry_uses_chat_completion(self):
        llm = AsyncMock()
        llm.chat_completion = AsyncMock(return_value="Direct answer")
        loop = ReActAgentLoop(registry=ToolRegistry(), max_steps=3)
        state = _make_state()
        result = await loop.run(state, llm_client=llm)
        assert result.finished
        assert result.final_answer == "Direct answer"


# ---------------------------------------------------------------------------
# run() -- tool calls
# ---------------------------------------------------------------------------
class TestRunWithToolCalls:
    @pytest.mark.asyncio
    async def test_calls_tool_then_finishes(self):
        call_count = 0

        async def side_effect(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return {
                    "role": "assistant",
                    "content": "Let me check weather",
                    "tool_calls": [
                        {
                            "id": "tc1",
                            "function": {
                                "name": "get_weather",
                                "arguments": '{"query": "Suzhou"}',
                            },
                        }
                    ],
                }
            return {"role": "assistant", "content": "Final plan based on weather."}

        llm = AsyncMock()
        llm.chat_completion_with_tools = AsyncMock(side_effect=side_effect)

        loop = ReActAgentLoop(registry=_make_registry_with_tool(), max_steps=5)
        state = _make_state()
        result = await loop.run(state, llm_client=llm)

        assert result.finished
        assert "weather" in result.final_answer.lower() or len(result.trace) >= 1

    @pytest.mark.asyncio
    async def test_unknown_tool(self):
        llm = AsyncMock()
        llm.chat_completion_with_tools = AsyncMock(
            side_effect=[
                {
                    "role": "assistant",
                    "content": "Calling unknown",
                    "tool_calls": [
                        {
                            "id": "tc1",
                            "function": {
                                "name": "nonexistent_tool",
                                "arguments": "{}",
                            },
                        }
                    ],
                },
                {"role": "assistant", "content": "Ok, done."},
            ]
        )

        loop = ReActAgentLoop(registry=_make_registry_with_tool(), max_steps=5)
        state = _make_state()
        result = await loop.run(state, llm_client=llm)

        found = any("not registered" in t.observation for t in result.trace)
        assert found

    @pytest.mark.asyncio
    async def test_max_steps_reached(self):
        llm = AsyncMock()
        llm.chat_completion_with_tools = AsyncMock(
            return_value={
                "role": "assistant",
                "content": "thinking",
                "tool_calls": [
                    {
                        "id": "tc",
                        "function": {"name": "get_weather", "arguments": "{}"},
                    }
                ],
            }
        )

        loop = ReActAgentLoop(registry=_make_registry_with_tool(), max_steps=2)
        state = _make_state()
        result = await loop.run(state, llm_client=llm)
        assert result.finished
        assert len(result.trace) == 2
