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
    MealRecordCreate,
    MealRecordResponse,
)
from app.core.security import get_current_user_id
from app.services.calorie_calculator import CalorieCalculator
from app.core.config import settings

router = APIRouter()


def _json_list(raw_value):
    if not raw_value:
        return []
    if isinstance(raw_value, list):
        return raw_value
    import json

    try:
        value = json.loads(raw_value)
        return value if isinstance(value, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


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
        health_goals=_json_list(getattr(user, "health_goals", None)),
        medical_restrictions=_json_list(getattr(user, "medical_restrictions", None)),
        forbidden_foods=_json_list(getattr(user, "forbidden_foods", None)),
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
    if hasattr(user, "health_goals") and profile.health_goals is not None:
        import json
        user.health_goals = json.dumps(profile.health_goals, ensure_ascii=False)
    if hasattr(user, "medical_restrictions") and profile.medical_restrictions is not None:
        import json
        user.medical_restrictions = json.dumps(profile.medical_restrictions, ensure_ascii=False)
    if hasattr(user, "forbidden_foods") and profile.forbidden_foods is not None:
        import json
        user.forbidden_foods = json.dumps(profile.forbidden_foods, ensure_ascii=False)
    
    await db.commit()
    await db.refresh(user)
    
    # 返回更新后的档案
    return await get_health_profile(user_id, db)


@router.post("/calculator", response_model=CalorieCalculatorResponse)
async def calculate_calories(
    request: CalorieCalculatorRequest,
):
    """健康计算器（含营养、睡眠、运动建议）"""
    result = CalorieCalculator.get_full_profile(
        weight_kg=request.weight_kg,
        height_cm=request.height_cm,
        gender=request.gender,
        age=request.age,
        activity_level=request.activity_level,
        goal=request.goal,
        health_goals=request.health_goals,
        medical_conditions=request.medical_conditions,
        dietary_preferences=request.dietary_preferences,
        sleep_hours=request.sleep_hours,
        exercise_days_per_week=request.exercise_days_per_week,
        stress_level=request.stress_level,
    )

    result = await CalorieCalculator.enrich_with_ai_guidance(
        result,
        request.model_dump(mode="json"),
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

    from app.services.health.calories import get_today_calories_for_user

    data = await get_today_calories_for_user(user_id, db)
    return DailyCalorieResponse(**data)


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
        from app.services.health.calories import get_today_calories_for_user

        await get_today_calories_for_user(user_id, db)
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
    if tracking.fiber_g:
        record.consumed_fiber_g += tracking.fiber_g
    if tracking.sodium_mg:
        record.consumed_sodium_mg += tracking.sodium_mg
    if tracking.sugar_g:
        record.consumed_sugar_g += tracking.sugar_g
    if tracking.nutrition_precision == "exact":
        record.exact_calories_total += tracking.consumed_calories
        record.exact_entry_count += 1
    else:
        record.estimated_calories_total += tracking.consumed_calories
        record.estimated_entry_count += 1
    
    # 更新剩余量
    if record.target_calories is not None:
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
        consumed_fiber_g=record.consumed_fiber_g,
        consumed_sodium_mg=record.consumed_sodium_mg,
        consumed_sugar_g=record.consumed_sugar_g,
        estimated_calories_total=record.estimated_calories_total,
        exact_calories_total=record.exact_calories_total,
        estimated_entry_count=record.estimated_entry_count,
        exact_entry_count=record.exact_entry_count,
    )


@router.post("/meals/confirm", response_model=MealRecordResponse)
async def confirm_meal_record(
    meal: MealRecordCreate,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """确认记录一餐，并同步写入 MealRecord 与每日追踪汇总。"""
    if settings.DEV_BYPASS_DB:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="开发模式不支持此操作"
        )

    from app.services.health.meal_logging_service import MealLoggingService

    result = await MealLoggingService().confirm_meal(
        user_id=user_id,
        db=db,
        meal_payload=meal.model_dump(mode="json"),
    )
    return MealRecordResponse(**result["meal_record"])
