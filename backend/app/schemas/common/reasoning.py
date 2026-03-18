"""Unified reasoning/explanation protocol schema."""

from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from app.constants.modes import UnifiedMode


class ReasoningFactor(BaseModel):
    """A normalized reasoning factor entry."""

    key: str
    detail: str


class ReasoningLayer(BaseModel):
    """One pedagogical layer in learning mode."""

    title: str
    summary: Optional[str] = None
    items: List[ReasoningFactor] = Field(default_factory=list)


class ReasoningPayload(BaseModel):
    """Shared reasoning payload for learning and normal modes."""

    protocol_version: str = "v1"
    mode: UnifiedMode
    granularity: str = "compact"
    summary: Optional[str] = None
    decision_tags: List[str] = Field(default_factory=list)
    key_factors: List[ReasoningFactor] = Field(default_factory=list)
    steps: List[str] = Field(default_factory=list)
    alternatives: List[str] = Field(default_factory=list)
    layers: Dict[str, ReasoningLayer] = Field(default_factory=dict)
