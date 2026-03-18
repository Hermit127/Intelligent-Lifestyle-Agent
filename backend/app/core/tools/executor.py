"""Unified tool execution with timeout, retry, fallback, and logging."""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
from typing import Any

from app.core.tools.base import ToolDefinition, ToolExecutionResult
from app.core.tools.registry import ToolRegistry


class ToolExecutor:
    """Executes registered tools with validation and observability."""

    def __init__(self, registry: ToolRegistry, logger: logging.Logger | None = None) -> None:
        self.registry = registry
        self.logger = logger or logging.getLogger(__name__)

    async def execute(self, name: str, payload: dict[str, Any] | Any) -> Any:
        result = await self.run(name, payload)
        return result.output

    async def run(self, name: str, payload: dict[str, Any] | Any) -> ToolExecutionResult:
        definition = self.registry.get(name)
        tool_input = definition.input_model.model_validate(payload)
        started_at = time.monotonic()
        last_error: Exception | None = None

        for attempt in range(1, definition.max_retries + 2):
            try:
                output = await asyncio.wait_for(
                    self._call(definition.handler, tool_input),
                    timeout=definition.timeout_seconds,
                )
                validated_output = self._validate_output(definition, output)
                duration_ms = int((time.monotonic() - started_at) * 1000)
                self.logger.info(
                    "tool.success name=%s attempt=%s duration_ms=%s",
                    name,
                    attempt,
                    duration_ms,
                )
                return ToolExecutionResult(
                    name=name,
                    output=validated_output,
                    attempts=attempt,
                    duration_ms=duration_ms,
                )
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                self.logger.warning(
                    "tool.failure name=%s attempt=%s error=%s",
                    name,
                    attempt,
                    exc,
                )
                if attempt > definition.max_retries:
                    break

        if definition.fallback_handler is None or last_error is None:
            raise last_error or RuntimeError(f"Tool '{name}' failed without an error")

        fallback_output = await self._call(definition.fallback_handler, last_error, tool_input)
        validated_fallback = self._validate_output(definition, fallback_output)
        duration_ms = int((time.monotonic() - started_at) * 1000)
        self.logger.warning(
            "tool.degraded name=%s duration_ms=%s error=%s",
            name,
            duration_ms,
            last_error,
        )
        return ToolExecutionResult(
            name=name,
            output=validated_fallback,
            attempts=definition.max_retries + 1,
            duration_ms=duration_ms,
            degraded=True,
        )

    async def _call(self, fn, *args):
        value = fn(*args)
        if inspect.isawaitable(value):
            return await value
        return value

    def _validate_output(self, definition: ToolDefinition, output: Any) -> Any:
        if definition.output_model is None:
            return output
        return definition.output_model.model_validate(output)
