"""Voice entrypoint backed by the unified orchestrator."""

from __future__ import annotations

from typing import Any, Dict

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.orchestrator.task_orchestrator import TaskOrchestrator


async def process(
    user_id: int,
    text: str,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Normalize voice text and let the orchestrator handle routing/execution."""
    text = (text or "").strip()
    if not text:
        return {
            "success": False,
            "intent": "unknown",
            "route": "/home",
            "route_params": {},
            "data": None,
            "message": "请说出您的需求",
        }

    orchestrator = TaskOrchestrator()
    result = await orchestrator.execute(
        user_id=user_id,
        db=db,
        payload={"text": text, "transcript": text},
        primary_modality="voice",
        learning_mode=False,
    )
    return {
        "success": result.get("success", True),
        "intent": result.get("intent", "navigate_home"),
        "route": result.get("route", "/home"),
        "route_params": result.get("route_params", {}),
        "data": result.get("data"),
        "message": result.get("message", "处理完成"),
    }
