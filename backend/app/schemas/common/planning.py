"""Unified planning/result protocol schema."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.constants.modes import UnifiedMode
from app.schemas.common.evidence import EvidenceItem


class PlanningItem(BaseModel):
    """A single renderable planning item."""

    id: Optional[str] = None
    item_type: str
    title: str
    summary: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    payload: Dict[str, Any] = Field(default_factory=dict)


class PlanningSection(BaseModel):
    """A named planning section shared across domains."""

    key: str
    title: str
    summary: Optional[str] = None
    items: List[PlanningItem] = Field(default_factory=list)


class PlanningMetric(BaseModel):
    """Compact metric card for generic UI rendering."""

    key: str
    label: str
    value: Any
    unit: Optional[str] = None


class PlanningNotice(BaseModel):
    """Common warning/info message."""

    level: str = "info"
    title: str
    message: str
    code: Optional[str] = None


class ValidationCheck(BaseModel):
    """Explicit validation source/result for a plan."""

    key: str
    label: str
    status: str
    source: str
    detail: str
    related_items: List[str] = Field(default_factory=list)


class PlanningPayload(BaseModel):
    """Domain-agnostic planning payload."""

    protocol_version: str = "v1"
    domain: str
    mode: UnifiedMode
    headline: Optional[str] = None
    summary: Optional[str] = None
    sections: List[PlanningSection] = Field(default_factory=list)
    metrics: List[PlanningMetric] = Field(default_factory=list)
    notices: List[PlanningNotice] = Field(default_factory=list)
    evidence: List[EvidenceItem] = Field(default_factory=list)
    validation_checks: List[ValidationCheck] = Field(default_factory=list)
    failed_checks: List[str] = Field(default_factory=list)
    adjustment_actions: List[str] = Field(default_factory=list)
    needs_replan: bool = False
    extras: Dict[str, Any] = Field(default_factory=dict)
