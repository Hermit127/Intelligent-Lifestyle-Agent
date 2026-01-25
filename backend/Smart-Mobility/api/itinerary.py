"""
行程表API路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
import os

from db import get_db
from services.ali_ai_service import AliAIService, AliAIConfig
from services.itinerary import ItineraryService

router = APIRouter(prefix="/api/itinerary", tags=["itinerary"])

# 初始化AI服务（复用search.py中的逻辑）
_ai_service = None

def get_ai_service():
    """获取AI服务实例"""
    global _ai_service
    
    if _ai_service is None:
        api_key = os.getenv("ALIYUN_API_KEY")
        if not api_key:
            return None
        
        config = AliAIConfig(
            api_key=api_key,
            model=os.getenv("ALIYUN_AI_MODEL", "qwen-turbo")
        )
        _ai_service = AliAIService(config)
    
    return _ai_service

@router.post("/generate")
async def generate_itinerary(
    query: str,
    user_id: Optional[int] = None,
    context: Optional[Dict[str, Any]] = None,
    db: Session = Depends(get_db),
    ai_service: Optional[AliAIService] = Depends(get_ai_service)
):
    """
    生成行程表接口
    
    Args:
        query: 用户查询（如"帮我规划一个3天的北京行程"）
        user_id: 用户ID
        context: 上下文信息（如起始日期、偏好等）
        
    Returns:
        生成的行程表
    """
    try:
        if not ai_service:
            raise HTTPException(status_code=503, detail="AI服务不可用")
        
        itinerary_service = ItineraryService(db, ai_service)
        result = await itinerary_service.generate_itinerary(query, user_id, context)
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成行程表失败: {str(e)}")

@router.post("/save")
async def save_itinerary(
    user_id: int,
    itinerary_data: Dict[str, Any],
    db: Session = Depends(get_db)
):
    """
    保存行程表接口
    
    Args:
        user_id: 用户ID
        itinerary_data: 行程数据（通常由generate接口返回）
        
    Returns:
        保存结果
    """
    try:
        itinerary_service = ItineraryService(db, None)
        result = itinerary_service.save_itinerary(user_id, itinerary_data)
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"保存行程表失败: {str(e)}")

@router.get("/{user_id}")
async def get_itinerary(
    user_id: int,
    db: Session = Depends(get_db)
):
    """
    获取用户的行程表
    
    Args:
        user_id: 用户ID
        
    Returns:
        用户的行程表
    """
    try:
        itinerary_service = ItineraryService(db, None)
        itineraries = itinerary_service.get_user_itinerary(user_id)
        
        return {
            "success": True,
            "user_id": user_id,
            "data": itineraries,
            "count": len(itineraries)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取行程表失败: {str(e)}")

@router.delete("/{user_id}")
async def delete_itinerary(
    user_id: int,
    db: Session = Depends(get_db)
):
    """
    删除用户的行程表
    
    Args:
        user_id: 用户ID
        
    Returns:
        删除结果
    """
    try:
        itinerary_service = ItineraryService(db, None)
        result = itinerary_service.delete_user_itinerary(user_id)
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除行程表失败: {str(e)}")