"""
智能餐饮助手 API
"""
from datetime import date
from typing import List
import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.db.session import get_db
from app.models.user import User, TokenRecord, DailyStatusRecord
from app.models.dining import MenuAnalysis
from app.schemas.dining import MenuRecognitionRequest, MenuRecognitionResponse, MenuAnalysisHistory
from app.core.security import get_current_user_id
from app.services.dining.dining_service import DiningService
from app.core.config import settings
from app.core.dev_bypass import get_dev_user, set_balance
from app.services.user.user_context_service import UserContextService
from app.services.user.ai_client import DeepSeekClient

router = APIRouter()


@router.post("/recognize", response_model=MenuRecognitionResponse)
async def recognize_menu(
    request: MenuRecognitionRequest,
    learning_mode: bool = False,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """
    菜单识别与分析
    - 扣除 10 Tokens
    - 支持学习模式 (learning_mode=true)
    - 支持推荐模式选择 (recommendation_mode: explorer/recommended/balanced)
    - 支持当天状态输入 (daily_status, mood, energy_level)
    - 支持预算和热量管理 (meal_budget, target_calories)
    """
    # ===== Dev bypass: no DB reads/writes =====
    if settings.DEV_BYPASS_DB:
        dev_user = get_dev_user(user_id or 1)

        if dev_user.token_balance < settings.TOKEN_MENU_RECOGNITION:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Token 余额不足，需要 {settings.TOKEN_MENU_RECOGNITION} Tokens。请先去签到获取 Tokens。",
            )

        dining_service = DiningService()
        try:
            # 处理开发模式的每日状态
            daily_status = None
            if request.daily_status or request.mood or request.energy_level:
                daily_status = {
                    "status_list": request.daily_status or [],
                    "mood": request.mood,
                    "energy_level": request.energy_level,
                }
            
            recognition_result = await dining_service.recognize_and_analyze(
                image_base64=request.image_base64,
                user_allergies=dev_user.allergies_json,
                user_tags=request.user_tags,
                dietary_preferences=dev_user.dietary_preferences_json,
                learning_mode=learning_mode,
                daily_status=daily_status,
                recommendation_mode=request.recommendation_mode or "balanced",
                meal_budget=request.meal_budget,
                target_calories=request.target_calories,
            )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"识别失败: {str(e)}",
            )

        new_balance = dev_user.token_balance - settings.TOKEN_MENU_RECOGNITION
        set_balance(dev_user.user_id, new_balance)

        return MenuRecognitionResponse(
            success=True,
            dishes=recognition_result["dishes"],
            recommendations=recognition_result["recommendations"],
            allergy_warnings=recognition_result["warnings"],
            recommendation_reason=recognition_result.get("recommendation_reason"),
            budget_summary=recognition_result.get("budget_summary"),
            calorie_summary=recognition_result.get("calorie_summary"),
            tokens_used=settings.TOKEN_MENU_RECOGNITION,
            remaining_balance=new_balance,
            learning_insights=recognition_result.get("learning_insights"),
            is_learning_mode=recognition_result.get("is_learning_mode", False),
        )

    # ===== Normal path: DB-backed =====
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    # 检查 Token 余额
    if user.token_balance < settings.TOKEN_MENU_RECOGNITION:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Token 余额不足，需要 {settings.TOKEN_MENU_RECOGNITION} Tokens。请先去签到获取 Tokens。",
        )
    
    # 获取或使用用户今日状态
    daily_status = None
    if request.daily_status or request.mood or request.energy_level:
        # 使用请求中的状态
        daily_status = {
            "status_list": request.daily_status or [],
            "mood": request.mood,
            "energy_level": request.energy_level,
        }
    else:
        # 从数据库获取今日状态
        today = date.today()
        status_query = await db.execute(
            select(DailyStatusRecord)
            .where(DailyStatusRecord.user_id == user_id)
            .where(DailyStatusRecord.date == today)
        )
        status_record = status_query.scalars().first()
        
        if status_record:
            daily_status = {
                "status_list": json.loads(status_record.status_list) if status_record.status_list else [],
                "mood": status_record.mood,
                "energy_level": status_record.energy_level,
                "special_needs": status_record.special_needs
            }

    # 构建用户个性化上下文 (RAG)
    user_ctx = await UserContextService.build_dining_context(user_id, db)
    user_context_snippet = user_ctx.get("prompt_snippet", "")

    # 根据用户自定义 AI 配置构建客户端
    ds_client = await DeepSeekClient.from_user_config(user_id, db)

    # 调用 AI 服务进行识别
    dining_service = DiningService(deepseek_client=ds_client)
    try:
        recognition_result = await dining_service.recognize_and_analyze(
            image_base64=request.image_base64,
            user_allergies=user.allergies,
            user_tags=request.user_tags,
            dietary_preferences=user.dietary_preferences,
            learning_mode=learning_mode,
            daily_status=daily_status,
            recommendation_mode=request.recommendation_mode or "balanced",
            meal_budget=request.meal_budget,
            target_calories=request.target_calories,
            user_context_snippet=user_context_snippet,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"识别失败: {str(e)}"
        )
    
    # 扣除 Token 并记录（添加事务保护）
    try:
        user.token_balance -= settings.TOKEN_MENU_RECOGNITION
        
        # 记录消费
        token_record = TokenRecord(
            user_id=user.id,
            amount=-settings.TOKEN_MENU_RECOGNITION,
            balance_after=user.token_balance,
            transaction_type="menu_recognition",
            description="菜单识别"
        )
        db.add(token_record)
        
        # 保存分析记录
        menu_analysis = MenuAnalysis(
            user_id=user.id,
            dishes=recognition_result["dishes_json"],
            recommendations=recognition_result["recommendations_json"],
            allergy_warnings=recognition_result["warnings_json"],
            tokens_used=settings.TOKEN_MENU_RECOGNITION,
        )
        db.add(menu_analysis)
        
        await db.commit()
        
        return MenuRecognitionResponse(
            success=True,
            dishes=recognition_result["dishes"],
            recommendations=recognition_result["recommendations"],
            allergy_warnings=recognition_result["warnings"],
            recommendation_reason=recognition_result.get("recommendation_reason"),
            budget_summary=recognition_result.get("budget_summary"),
            calorie_summary=recognition_result.get("calorie_summary"),
            tokens_used=settings.TOKEN_MENU_RECOGNITION,
            remaining_balance=user.token_balance,
            learning_insights=recognition_result.get("learning_insights"),
            is_learning_mode=recognition_result.get("is_learning_mode", False),
        )
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"保存识别记录失败: {str(e)}"
        )


@router.get("/history", response_model=List[MenuAnalysisHistory])
async def get_analysis_history(
    limit: int = 10,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取菜单分析历史"""
    if settings.DEV_BYPASS_DB:
        return []

    result = await db.execute(
        select(MenuAnalysis)
        .where(MenuAnalysis.user_id == user_id)
        .order_by(desc(MenuAnalysis.created_at))
        .limit(limit)
    )
    analyses = result.scalars().all()
    
    # 转换 JSON 字段
    import json
    history_list = []
    for analysis in analyses:
        history_list.append({
            "id": analysis.id,
            "dishes": json.loads(analysis.dishes) if analysis.dishes else [],
            "recommendations": json.loads(analysis.recommendations) if analysis.recommendations else [],
            "allergy_warnings": json.loads(analysis.allergy_warnings) if analysis.allergy_warnings else [],
            "tokens_used": analysis.tokens_used,
            "created_at": analysis.created_at,
        })
    
    return history_list
