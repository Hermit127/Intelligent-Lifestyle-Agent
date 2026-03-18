"""Unified recommendation/planning modes."""

from __future__ import annotations

from enum import Enum


class UnifiedMode(str, Enum):
    CONSERVATIVE = "conservative"
    STANDARD = "standard"
    EXPLORATORY = "exploratory"


LEGACY_MODE_ALIASES: dict[str, str] = {
    "recommended": UnifiedMode.CONSERVATIVE.value,
    "balanced": UnifiedMode.STANDARD.value,
    "normal": UnifiedMode.STANDARD.value,
    "standard": UnifiedMode.STANDARD.value,
    "explorer": UnifiedMode.EXPLORATORY.value,
}


def normalize_mode(
    mode: str | UnifiedMode | None,
    default: UnifiedMode = UnifiedMode.STANDARD,
) -> UnifiedMode:
    """Normalize legacy mode aliases to the unified enum."""
    if mode is None:
        return default

    raw = mode.value if isinstance(mode, UnifiedMode) else str(mode).strip().lower()
    if not raw:
        return default

    normalized = LEGACY_MODE_ALIASES.get(raw, raw)
    try:
        return UnifiedMode(normalized)
    except ValueError as exc:
        allowed = ", ".join(item.value for item in UnifiedMode)
        raise ValueError(f"Unsupported mode '{mode}'. Allowed values: {allowed}") from exc
