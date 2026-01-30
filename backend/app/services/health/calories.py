"""
今日卡路里逻辑，供健康 API 与语音助手复用。
"""
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calorie_tracking import DailyCalorieRecord
from app.models.user import User
from app.services.calorie_calculator import CalorieCalculator


async def get_today_calories_for_user(user_id: int, db: AsyncSession) -> dict:
    """
    获取或创建今日卡路里记录，返回可直接构造 DailyCalorieResponse 的字典。
    """
    today = date.today()
    result = await db.execute(
        select(DailyCalorieRecord)
        .where(DailyCalorieRecord.user_id == user_id)
        .where(DailyCalorieRecord.date == today)
    )
    record = result.scalar_one_or_none()
    if not record:
        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在",
            )
        bmr = tdee = None
        target = user.target_calories
        if user.weight_kg and user.height_cm and user.gender and user.birth_date:
            age = CalorieCalculator.calculate_age(user.birth_date)
            bmr = CalorieCalculator.calculate_bmr(
                user.weight_kg, user.height_cm, age, user.gender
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
            remaining_calories=target,
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
    return {
        "date": str(record.date),
        "bmr": record.bmr,
        "tdee": record.tdee,
        "target_calories": record.target_calories,
        "consumed_calories": record.consumed_calories,
        "remaining_calories": record.remaining_calories,
        "consumed_protein_g": record.consumed_protein_g or 0,
        "consumed_carbs_g": record.consumed_carbs_g or 0,
        "consumed_fat_g": record.consumed_fat_g or 0,
    }
