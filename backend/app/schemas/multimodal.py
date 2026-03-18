"""Unified multimodal packet schema."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.constants.modes import UnifiedMode
from app.schemas.common.evidence import EvidenceItem


class UserIntentPacket(BaseModel):
    """Normalized cross-modality input packet."""

    user_id: int
    primary_modality: str
    modalities: List[str] = Field(default_factory=list)
    raw_input: Dict[str, Any] = Field(default_factory=dict)
    semantic_text: Optional[str] = None
    domain_hint: Optional[str] = None
    intent: Optional[str] = None
    mode: UnifiedMode = UnifiedMode.STANDARD
    structured_payload: Dict[str, Any] = Field(default_factory=dict)
    entities: Dict[str, Any] = Field(default_factory=dict)
    evidence: List[EvidenceItem] = Field(default_factory=list)
