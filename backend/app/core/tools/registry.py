"""In-memory registry for tool definitions."""

from __future__ import annotations

from typing import Dict, List

from app.core.tools.base import ToolDefinition


class ToolRegistry:
    """Holds tool definitions and allows test overrides."""

    def __init__(self) -> None:
        self._definitions: Dict[str, ToolDefinition] = {}

    def register(self, definition: ToolDefinition) -> ToolDefinition:
        self._definitions[definition.name] = definition
        return definition

    def get(self, name: str) -> ToolDefinition:
        if name not in self._definitions:
            raise KeyError(f"Tool '{name}' is not registered")
        return self._definitions[name]

    def has(self, name: str) -> bool:
        return name in self._definitions

    def list_all(self) -> List[str]:
        return list(self._definitions.keys())
