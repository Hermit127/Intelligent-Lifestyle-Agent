"""Evidence chain schema for multimodal orchestration."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class EvidenceItem(BaseModel):
    """One traceable piece of evidence used by the system."""

    id: Optional[str] = None
    source_type: str
    source_name: str
    modality: str
    content: str
    conclusion: Optional[str] = None
    related_items: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
