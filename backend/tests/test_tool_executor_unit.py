"""Unit tests for ToolExecutor and ReAct agent loop."""

import asyncio
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from pydantic import BaseModel

from app.core.tools.base import ToolDefinition, ToolExecutionResult
from app.core.tools.registry import ToolRegistry
from app.core.tools.executor import ToolExecutor
from app.core.react.agent_loop import ReActAgentLoop
from app.core.react.state import AgentLoopState, ReActTraceEntry
from app.constants.modes import UnifiedMode
from app.schemas.multimodal import UserIntentPacket


class EchoInput(BaseModel):
    message: str


class EchoOutput(BaseModel):
    reply: str


async def echo_handler(inp: EchoInput) -> dict:
    return {"reply": f"echo: {inp.message}"}


async def failing_handler(inp: EchoInput) -> dict:
    raise RuntimeError("tool crashed")


async def fallback_handler(error: Exception, inp: EchoInput) -> dict:
    return {"reply": f"fallback after: {error}"}


def sync_handler(inp: EchoInput) -> dict:
    return {"reply": f"sync: {inp.message}"}


# ── ToolExecutor ───────────────────────────────────────────────────────

class TestToolExecutor:
    def _registry_with_echo(self, **kwargs) -> ToolRegistry:
        reg = ToolRegistry()
        defn = ToolDefinition(
            name="echo",
            input_model=EchoInput,
            output_model=None,
            handler=echo_handler,
            **kwargs,
        )
        reg.register(defn)
        return reg

    @pytest.mark.asyncio
    async def test_execute_returns_output(self):
        reg = self._registry_with_echo()
        executor = ToolExecutor(reg)
        result = await executor.execute("echo", {"message": "hello"})
        assert result == {"reply": "echo: hello"}

    @pytest.mark.asyncio
    async def test_run_returns_result_object(self):
        reg = self._registry_with_echo()
        executor = ToolExecutor(reg)
        result = await executor.run("echo", {"message": "hi"})
        assert isinstance(result, ToolExecutionResult)
        assert result.name == "echo"
        assert result.output["reply"] == "echo: hi"
        assert result.attempts == 1
        assert result.degraded is False
        assert result.duration_ms >= 0

    @pytest.mark.asyncio
    async def test_run_with_output_model_validation(self):
        reg = ToolRegistry()
        defn = ToolDefinition(
            name="echo",
            input_model=EchoInput,
            output_model=EchoOutput,
            handler=echo_handler,
        )
        reg.register(defn)
        executor = ToolExecutor(reg)
        result = await executor.run("echo", {"message": "test"})
        assert isinstance(result.output, EchoOutput)
        assert result.output.reply == "echo: test"

    @pytest.mark.asyncio
    async def test_run_with_retry_on_failure(self):
        reg = ToolRegistry()
        defn = ToolDefinition(
            name="fail_tool",
            input_model=EchoInput,
            output_model=None,
            handler=failing_handler,
            max_retries=2,
        )
        reg.register(defn)
        executor = ToolExecutor(reg)
        with pytest.raises(RuntimeError, match="tool crashed"):
            await executor.run("fail_tool", {"message": "x"})

    @pytest.mark.asyncio
    async def test_run_with_fallback(self):
        reg = ToolRegistry()
        defn = ToolDefinition(
            name="fail_tool",
            input_model=EchoInput,
            output_model=None,
            handler=failing_handler,
            fallback_handler=fallback_handler,
            max_retries=0,
        )
        reg.register(defn)
        executor = ToolExecutor(reg)
        result = await executor.run("fail_tool", {"message": "x"})
        assert result.degraded is True
        assert "fallback after" in result.output["reply"]

    @pytest.mark.asyncio
    async def test_sync_handler_wrapped(self):
        reg = ToolRegistry()
        defn = ToolDefinition(
            name="sync_echo",
            input_model=EchoInput,
            output_model=None,
            handler=sync_handler,
        )
        reg.register(defn)
        executor = ToolExecutor(reg)
        result = await executor.execute("sync_echo", {"message": "world"})
        assert result["reply"] == "sync: world"

    @pytest.mark.asyncio
    async def test_unknown_tool_raises(self):
        reg = ToolRegistry()
        executor = ToolExecutor(reg)
        with pytest.raises(KeyError):
            await executor.run("nonexistent", {"message": "x"})


# ── ReActAgentLoop ─────────────────────────────────────────────────────

def _make_packet(**kwargs) -> UserIntentPacket:
    defaults = dict(
        user_id=1,
        primary_modality="text",
        modalities=["text"],
        raw_input={},
        semantic_text="test input",
        domain_hint=None,
        mode=UnifiedMode.STANDARD,
        structured_payload={},
        entities={},
        evidence=[],
    )
    defaults.update(kwargs)
    return UserIntentPacket(**defaults)


class TestReActAgentLoopRecord:
    def test_record_appends_trace(self):
        loop = ReActAgentLoop()
        state = AgentLoopState(
            packet=_make_packet(),
            task_name="test",
            evidence=[],
        )
        loop.record(state, thought="T1", action="A1", observation="O1")
        assert len(state.trace) == 1
        assert state.trace[0].step == 1
        assert state.trace[0].thought == "T1"

    def test_record_with_revised_decision(self):
        loop = ReActAgentLoop()
        state = AgentLoopState(
            packet=_make_packet(),
            task_name="test",
            evidence=[],
        )
        loop.record(
            state,
            thought="T",
            action="A",
            observation="O",
            revised_decision="switch_mode",
        )
        assert state.trace[0].revised_decision == "switch_mode"


class TestReActAgentLoopRun:
    @pytest.mark.asyncio
    async def test_run_final_answer_no_tools(self):
        loop = ReActAgentLoop(max_steps=3)
        state = AgentLoopState(
            packet=_make_packet(),
            task_name="test",
            evidence=[],
        )
        mock_llm = AsyncMock()
        mock_llm.chat_completion = AsyncMock(return_value="This is the final answer.")

        result = await loop.run(state, llm_client=mock_llm)
        assert result.finished is True
        assert result.final_answer == "This is the final answer."

    @pytest.mark.asyncio
    async def test_run_with_tool_calls(self):
        reg = ToolRegistry()
        defn = ToolDefinition(
            name="echo",
            input_model=EchoInput,
            output_model=None,
            handler=echo_handler,
        )
        reg.register(defn)
        executor = ToolExecutor(reg)
        loop = ReActAgentLoop(registry=reg, executor=executor, max_steps=3)
        state = AgentLoopState(
            packet=_make_packet(),
            task_name="test",
            evidence=[],
        )

        call_count = 0

        async def mock_chat_with_tools(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return {
                    "role": "assistant",
                    "content": "Let me echo something",
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "function": {
                                "name": "echo",
                                "arguments": '{"message": "hello"}',
                            },
                        }
                    ],
                }
            return {
                "role": "assistant",
                "content": "Final answer after tool call",
            }

        mock_llm = AsyncMock()
        mock_llm.chat_completion_with_tools = AsyncMock(side_effect=mock_chat_with_tools)

        result = await loop.run(state, llm_client=mock_llm)
        assert result.finished is True
        assert len(result.trace) >= 2

    @pytest.mark.asyncio
    async def test_run_budget_exhausted(self):
        reg = ToolRegistry()
        defn = ToolDefinition(
            name="echo",
            input_model=EchoInput,
            output_model=None,
            handler=echo_handler,
        )
        reg.register(defn)
        executor = ToolExecutor(reg)
        loop = ReActAgentLoop(registry=reg, executor=executor, max_steps=1)
        state = AgentLoopState(
            packet=_make_packet(),
            task_name="test",
            evidence=[],
        )

        async def always_call_tools(**kwargs):
            return {
                "role": "assistant",
                "content": "thinking",
                "tool_calls": [
                    {
                        "id": "call_x",
                        "function": {
                            "name": "unknown_tool",
                            "arguments": "{}",
                        },
                    }
                ],
            }

        mock_llm = AsyncMock()
        mock_llm.chat_completion_with_tools = AsyncMock(side_effect=always_call_tools)

        result = await loop.run(state, llm_client=mock_llm)
        assert result.finished is True
        assert result.final_answer != ""

    @pytest.mark.asyncio
    async def test_run_tool_error_handled(self):
        reg = ToolRegistry()
        defn = ToolDefinition(
            name="fail_tool",
            input_model=EchoInput,
            output_model=None,
            handler=failing_handler,
        )
        reg.register(defn)
        executor = ToolExecutor(reg)
        loop = ReActAgentLoop(registry=reg, executor=executor, max_steps=2)
        state = AgentLoopState(
            packet=_make_packet(),
            task_name="test",
            evidence=[],
        )

        call_count = 0

        async def mock_chat(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return {
                    "role": "assistant",
                    "content": "try failing",
                    "tool_calls": [
                        {
                            "id": "c1",
                            "function": {
                                "name": "fail_tool",
                                "arguments": '{"message": "x"}',
                            },
                        }
                    ],
                }
            return {"role": "assistant", "content": "Done after error"}

        mock_llm = AsyncMock()
        mock_llm.chat_completion_with_tools = AsyncMock(side_effect=mock_chat)

        result = await loop.run(state, llm_client=mock_llm)
        assert result.finished is True
        error_entries = [e for e in result.trace if "error" in e.observation.lower()]
        assert len(error_entries) >= 1


class TestBuildToolsSchema:
    def test_schema_generation(self):
        reg = ToolRegistry()
        defn = ToolDefinition(
            name="echo",
            input_model=EchoInput,
            output_model=None,
            handler=echo_handler,
        )
        reg.register(defn)
        loop = ReActAgentLoop(registry=reg)
        schemas = loop._build_tools_schema()
        assert len(schemas) == 1
        assert schemas[0]["type"] == "function"
        assert schemas[0]["function"]["name"] == "echo"

    def test_empty_registry(self):
        loop = ReActAgentLoop()
        schemas = loop._build_tools_schema()
        assert schemas == []


class TestBuildInitialMessages:
    def test_custom_system_prompt(self):
        loop = ReActAgentLoop()
        state = AgentLoopState(
            packet=_make_packet(semantic_text="plan a trip"),
            task_name="travel",
            evidence=[],
        )
        messages = loop._build_initial_messages(state, "Custom system", "extra info")
        assert messages[0]["content"] == "Custom system"
        assert "extra info" in messages[1]["content"]

    def test_default_system_prompt(self):
        loop = ReActAgentLoop()
        state = AgentLoopState(
            packet=_make_packet(),
            task_name="test",
            evidence=[],
        )
        messages = loop._build_initial_messages(state, None, "")
        assert "intelligent lifestyle assistant" in messages[0]["content"]


class TestSummarizeFromTrace:
    def test_summarize_empty(self):
        state = AgentLoopState(
            packet=_make_packet(),
            task_name="test",
            evidence=[],
        )
        result = ReActAgentLoop._summarize_from_trace(state)
        assert result == "No observations collected."

    def test_summarize_with_entries(self):
        state = AgentLoopState(
            packet=_make_packet(),
            task_name="test",
            evidence=[],
        )
        state.trace = [
            ReActTraceEntry(step=1, thought="T", action="weather_lookup", observation="sunny"),
            ReActTraceEntry(step=2, thought="T", action="finish", observation="done"),
        ]
        result = ReActAgentLoop._summarize_from_trace(state)
        assert "weather_lookup" in result
        assert "sunny" in result
