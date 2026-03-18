"""State containers for the ReAct agent loop."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.schemas.common.evidence import EvidenceItem
from app.schemas.multimodal import UserIntentPacket


class ReActTraceEntry(BaseModel):
    step: int
    thought: str
    action: str
    action_input: Optional[Dict[str, Any]] = None
    observation: str
    revised_decision: Optional[str] = None


class AgentLoopState(BaseModel):
    packet: UserIntentPacket
    task_name: str
    memory: Dict[str, Any] = Field(default_factory=dict)
    evidence: List[EvidenceItem] = Field(default_factory=list)
    trace: List[ReActTraceEntry] = Field(default_factory=list)
    final_answer: Optional[str] = None
    finished: bool = False
