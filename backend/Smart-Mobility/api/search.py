"""
搜索API路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
import os

from db import get_db
from services.ali_ai_service import AliAIService, AliAIConfig
from services.search import SearchService
from models import Search_Input

router = APIRouter(prefix="/api/search", tags=["search"])

# 初始化AI服务
_ai_service = None

def get_ai_service():
    """获取AI服务实例"""
    global _ai_service
    
    if _ai_service is None:
        # 从环境变量读取配置
        api_key = os.getenv("ALIYUN_API_KEY")
        if not api_key:
            # 如果没有配置API Key，返回None（搜索功能仍可用，但无AI分析）
            return None
        
        config = AliAIConfig(
            api_key=api_key,
            model=os.getenv("ALIYUN_AI_MODEL", "qwen-turbo")
        )
        _ai_service = AliAIService(config)
    
    return _ai_service

@router.post("/smart")
async def smart_search(
    query: str,
    user_id: Optional[int] = None,
    context: Optional[Dict[str, Any]] = None,
    db: Session = Depends(get_db),
    ai_service: Optional[AliAIService] = Depends(get_ai_service)
):
    """
    智能搜索接口
    
    Args:
        query: 搜索查询
        user_id: 用户ID（可选）
        context: 上下文信息（可选）
        
    Returns:
        搜索结果
    """
    try:
        search_service = SearchService(db, ai_service)
        result = await search_service.smart_search(query, user_id, context)
        
        return {
            "success": True,
            "data": result,
            "query": query
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索失败: {str(e)}")

@router.get("/history")
async def get_history(
    user_id: Optional[int] = Query(None, description="用户ID"),
    limit: int = Query(20, description="返回数量", ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    获取搜索历史
    
    Args:
        user_id: 用户ID（可选）
        limit: 返回数量限制
        
    Returns:
        搜索历史列表
    """
    search_service = SearchService(db, None)
    history = search_service.get_search_history(user_id, limit)
    
    return {
        "success": True,
        "data": history,
        "count": len(history)
    }

@router.post("/clear-history")
async def clear_history(
    user_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """
    清除搜索历史
    
    Args:
        user_id: 用户ID（可选，不传则清除所有）
        
    Returns:
        操作结果
    """
    try:
        if user_id:
            deleted = db.query(Search_Input).filter(Search_Input.user_id == user_id).delete()
        else:
            deleted = db.query(Search_Input).delete()
        
        db.commit()
        
        return {
            "success": True,
            "message": f"已删除 {deleted} 条搜索记录",
            "deleted_count": deleted
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"清除失败: {str(e)}")