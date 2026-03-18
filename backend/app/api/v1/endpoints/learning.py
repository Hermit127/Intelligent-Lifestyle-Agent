"""Learning-mode interactive API."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user_id
from app.db.session import get_db
from app.schemas.learning import (
    LearningAskWhyRequest,
    LearningAskWhyResponse,
    LearningConfirmConstraintRequest,
    LearningConfirmConstraintResponse,
    LearningNextStepResponse,
    LearningReplanRequest,
    LearningReplanResponse,
    LearningSessionActionRequest,
    LearningStartRequest,
    LearningStartResponse,
)
from app.services.learning.session_service import LearningSessionService

router = APIRouter()


@router.post("/start", response_model=LearningStartResponse)
async def start_learning_session(
    request: LearningStartRequest,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await LearningSessionService.start_session(
        user_id=user_id,
        db=db,
        domain=request.domain,
        task_payload=request.task_payload,
        mode=request.mode,
    )
    return LearningStartResponse(**result)


@router.post("/next-step", response_model=LearningNextStepResponse)
async def next_learning_step(
    request: LearningSessionActionRequest,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await LearningSessionService.next_step(
        user_id=user_id,
        db=db,
        session_id=request.session_id,
    )
    return LearningNextStepResponse(**result)


@router.post("/ask-why", response_model=LearningAskWhyResponse)
async def ask_learning_why(
    request: LearningAskWhyRequest,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await LearningSessionService.ask_why(
        user_id=user_id,
        db=db,
        session_id=request.session_id,
        question=request.question,
        target_option=request.target_option,
    )
    return LearningAskWhyResponse(**result)


@router.post("/confirm-constraint", response_model=LearningConfirmConstraintResponse)
async def confirm_learning_constraint(
    request: LearningConfirmConstraintRequest,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await LearningSessionService.confirm_constraint(
        user_id=user_id,
        db=db,
        session_id=request.session_id,
        constraint_key=request.constraint_key,
        constraint_value=request.constraint_value,
        note=request.note,
    )
    return LearningConfirmConstraintResponse(**result)


@router.post("/replan", response_model=LearningReplanResponse)
async def replan_learning_session(
    request: LearningReplanRequest,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await LearningSessionService.replan(
        user_id=user_id,
        db=db,
        session_id=request.session_id,
        extra_constraints=request.extra_constraints,
    )
    return LearningReplanResponse(**result)
