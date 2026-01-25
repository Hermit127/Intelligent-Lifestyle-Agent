"""
健康档案和卡路里追踪 API
"""
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.models.user import User
from app.models.calorie_tracking import DailyCalorieRecord
from app.schemas.user import (
    HealthProfileUpdate,
    HealthProfileResponse,
    CalorieCalculatorRequest,
    CalorieCalculatorResponse,
    DailyCalorieResponse,
    CalorieTrackingUpdate,
)
from app.core.security import get_current_user_id
from app.services.calorie_calculator import CalorieCalculator
from app.core.config import settings

router = APIRouter()


@router.get("/profile", response_model=HealthProfileResponse)
async def get_health_profile(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取健康档案"""
    if settings.DEV_BYPASS_DB:
        return HealthProfileResponse()
    
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 计算BMI和代谢率
    age = None
    bmi = None
    bmr = None
    tdee = None
    
    if user.birth_date:
        age = CalorieCalculator.calculate_age(user.birth_date)
    
    if user.weight_kg and user.height_cm:
        bmi = CalorieCalculator.calculate_bmi(user.weight_kg, user.height_cm)
        
        if user.gender and age:
            bmr = CalorieCalculator.calculate_bmr(
                user.weight_kg,
                user.height_cm,
                age,
                user.gender
            )
            
            if user.activity_level:
                tdee = CalorieCalculator.calculate_tdee(bmr, user.activity_level)
    
    return HealthProfileResponse(
        height_cm=user.height_cm,
        weight_kg=user.weight_kg,
        gender=user.gender,
        birth_date=str(user.birth_date) if user.birth_date else None,
        age=age,
        activity_level=user.activity_level,
        target_calories=user.target_calories,
        bmi=bmi,
        bmr=bmr,
        tdee=tdee,
    )


@router.put("/profile", response_model=HealthProfileResponse)
async def update_health_profile(
    profile: HealthProfileUpdate,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """更新健康档案"""
    if settings.DEV_BYPASS_DB:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="开发模式不支持此操作"
        )
    
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 更新字段
    if profile.height_cm is not None:
        user.height_cm = profile.height_cm
    if profile.weight_kg is not None:
        user.weight_kg = profile.weight_kg
    if profile.gender is not None:
        user.gender = profile.gender
    if profile.birth_date is not None:
        try:
            user.birth_date = datetime.strptime(profile.birth_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="日期格式错误，应为：YYYY-MM-DD"
            )
    if profile.activity_level is not None:
        user.activity_level = profile.activity_level
    if profile.target_calories is not None:
        user.target_calories = profile.target_calories
    
    await db.commit()
    await db.refresh(user)
    
    # 返回更新后的档案
    return await get_health_profile(user_id, db)


@router.post("/calculator", response_model=CalorieCalculatorResponse)
async def calculate_calories(
    request: CalorieCalculatorRequest,
):
    """卡路里计算器"""
    result = CalorieCalculator.get_full_profile(
        weight_kg=request.weight_kg,
        height_cm=request.height_cm,
        gender=request.gender,
        age=request.age,
        activity_level=request.activity_level,
    )
    
    return CalorieCalculatorResponse(**result)


@router.get("/calories/today", response_model=DailyCalorieResponse)
async def get_today_calories(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取今日卡路里追踪"""
    if settings.DEV_BYPASS_DB:
        return DailyCalorieResponse(date=str(date.today()))
    
    today = date.today()
    
    # 查询今日记录
    result = await db.execute(
        select(DailyCalorieRecord)
        .where(DailyCalorieRecord.user_id == user_id)
        .where(DailyCalorieRecord.date == today)
    )
    record = result.scalar_one_or_none()
    
    if not record:
        # 如果没有记录，创建一个新的
        # 获取用户信息计算TDEE
        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        bmr = None
        tdee = None
        target = user.target_calories
        
        if user.weight_kg and user.height_cm and user.gender and user.birth_date:
            age = CalorieCalculator.calculate_age(user.birth_date)
            bmr = CalorieCalculator.calculate_bmr(
                user.weight_kg,
                user.height_cm,
                age,
                user.gender
            )
            
            if user.activity_level:
                tdee = CalorieCalculator.calculate_tdee(bmr, user.activity_level)
                if not target:
                    target = tdee
        
        record = DailyCalorieRecord(
            user_id=user_id,
            date=today,
            bmr=bmr,
            tdee=tdee,
            target_calories=target,
            consumed_calories=0,
            remaining_calories=target if target else None,
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
    
    return DailyCalorieResponse(
        date=str(record.date),
        bmr=record.bmr,
        tdee=record.tdee,
        target_calories=record.target_calories,
        consumed_calories=record.consumed_calories,
        remaining_calories=record.remaining_calories,
        consumed_protein_g=record.consumed_protein_g,
        consumed_carbs_g=record.consumed_carbs_g,
        consumed_fat_g=record.consumed_fat_g,
    )


@router.post("/calories/track", response_model=DailyCalorieResponse)
async def track_calories(
    tracking: CalorieTrackingUpdate,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """追踪卡路里摄入"""
    if settings.DEV_BYPASS_DB:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="开发模式不支持此操作"
        )
    
    today = date.today()
    
    # 获取今日记录
    result = await db.execute(
        select(DailyCalorieRecord)
        .where(DailyCalorieRecord.user_id == user_id)
        .where(DailyCalorieRecord.date == today)
    )
    record = result.scalar_one_or_none()
    
    if not record:
        # 先调用get_today_calories创建记录
        await get_today_calories(user_id, db)
        result = await db.execute(
            select(DailyCalorieRecord)
            .where(DailyCalorieRecord.user_id == user_id)
            .where(DailyCalorieRecord.date == today)
        )
        record = result.scalar_one_or_none()
    
    # 更新消耗量
    record.consumed_calories += tracking.consumed_calories
    if tracking.protein_g:
        record.consumed_protein_g += tracking.protein_g
    if tracking.carbs_g:
        record.consumed_carbs_g += tracking.carbs_g
    if tracking.fat_g:
        record.consumed_fat_g += tracking.fat_g
    
    # 更新剩余量
    if record.target_calories:
        record.remaining_calories = record.target_calories - record.consumed_calories
    
    await db.commit()
    await db.refresh(record)
    
    return DailyCalorieResponse(
        date=str(record.date),
        bmr=record.bmr,
        tdee=record.tdee,
        target_calories=record.target_calories,
        consumed_calories=record.consumed_calories,
        remaining_calories=record.remaining_calories,
        consumed_protein_g=record.consumed_protein_g,
        consumed_carbs_g=record.consumed_carbs_g,
        consumed_fat_g=record.consumed_fat_g,
    )
