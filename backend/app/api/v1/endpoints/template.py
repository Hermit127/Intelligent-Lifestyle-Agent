"""
模板管理 API
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from pydantic import BaseModel
from datetime import datetime, timezone

from app.db.session import get_db
from app.models.template import PlanTemplate
from app.models.travel import TravelPlan
from app.core.security import get_current_user_id
from app.services.travel.travel_service import TravelService
import json

router = APIRouter()


class SaveTemplateRequest(BaseModel):
    """保存模板请求"""
    template_name: str
    plan_id: int


class TemplateResponse(BaseModel):
    """模板响应"""
    id: int
    template_name: str
    template_type: str
    parameters: dict
    decision_tags: List[str]
    plan_summary: str
    use_count: int
    last_used_at: datetime | None
    created_at: datetime


@router.post("/save")
async def save_template(
    request: SaveTemplateRequest,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """保存方案为模板"""
    # 查询原始方案
    result = await db.execute(
        select(TravelPlan)
        .where(TravelPlan.id == request.plan_id, TravelPlan.user_id == user_id)
    )
    plan = result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="规划不存在"
        )
    
    # 提取参数
    parameters = {
        "destination": plan.destination,
        "user_input": plan.user_input,
    }
    
    # 创建模板
    try:
        template = PlanTemplate(
            user_id=user_id,
            template_name=request.template_name,
            template_type="travel",
            parameters=parameters,
            decision_tags=[],  # 后续可从plan中提取
            plan_summary=plan.title,
            use_count=0,
        )
        
        db.add(template)
        await db.commit()
        await db.refresh(template)
        
        return {
            "success": True,
            "template_id": template.id,
            "message": "模板已保存"
        }
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"保存模板失败: {str(e)}"
        )


@router.get("/list", response_model=List[TemplateResponse])
async def get_templates(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取我的模板列表"""
    result = await db.execute(
        select(PlanTemplate)
        .where(PlanTemplate.user_id == user_id)
        .order_by(desc(PlanTemplate.created_at))
    )
    templates = result.scalars().all()
    
    return [
        TemplateResponse(
            id=t.id,
            template_name=t.template_name,
            template_type=t.template_type,
            parameters=t.parameters if isinstance(t.parameters, dict) else {},
            decision_tags=t.decision_tags if isinstance(t.decision_tags, list) else [],
            plan_summary=t.plan_summary or "",
            use_count=t.use_count or 0,
            last_used_at=t.last_used_at,
            created_at=t.created_at,
        )
        for t in templates
    ]


@router.post("/{template_id}/apply")
async def apply_template(
    template_id: int,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """应用模板快速生成方案"""
    # 查询模板
    result = await db.execute(
        select(PlanTemplate)
        .where(PlanTemplate.id == template_id, PlanTemplate.user_id == user_id)
    )
    template = result.scalar_one_or_none()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="模板不存在"
        )
    
    # 使用模板参数重新生成
    travel_service = TravelService()
    try:
        params = template.parameters if isinstance(template.parameters, dict) else {}
        plan_result = await travel_service.generate_plan(
            text_input=params.get("user_input"),
            destination=params.get("destination"),
            learning_mode=False  # 模板应用不使用学习模式
        )
        
        # 更新使用统计
        template.use_count = (template.use_count or 0) + 1
        template.last_used_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await db.commit()
        
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"应用模板失败: {str(e)}"
        )
    
    return {
        "success": True,
        "plan_result": plan_result,
        "message": "模板已应用"
    }


@router.delete("/{template_id}")
async def delete_template(
    template_id: int,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """删除模板"""
    result = await db.execute(
        select(PlanTemplate)
        .where(PlanTemplate.id == template_id, PlanTemplate.user_id == user_id)
    )
    template = result.scalar_one_or_none()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="模板不存在"
        )
    
    try:
        await db.delete(template)
        await db.commit()
        return {"success": True, "message": "模板已删除"}
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除模板失败: {str(e)}"
        )
