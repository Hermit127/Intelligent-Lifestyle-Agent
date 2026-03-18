"""Core tool definition types."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Optional, Type

from pydantic import BaseModel


ToolHandler = Callable[[BaseModel], Awaitable[Any] | Any]
ToolFallbackHandler = Callable[[Exception, BaseModel], Awaitable[Any] | Any]


@dataclass(slots=True)
class ToolDefinition:
    """Registry metadata for one callable tool."""

    name: str
    input_model: Type[BaseModel]
    output_model: Optional[Type[BaseModel]]
    handler: ToolHandler
    timeout_seconds: float = 30.0
    max_retries: int = 0
    fallback_handler: Optional[ToolFallbackHandler] = None


@dataclass(slots=True)
class ToolExecutionResult:
    """Structured execution result for observability and tests."""

    name: str
    output: Any
    attempts: int
    duration_ms: int
    degraded: bool = False
