"""
今日卡路里逻辑，供健康 API 与语音助手复用。
"""
import json
from datetime import date, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calorie_tracking import DailyCalorieRecord, MealRecord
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
        record = await _create_daily_record(user_id, db, today=today)
    return _serialize_daily_record(record)


async def record_meal_for_user(
    *,
    user_id: int,
    db: AsyncSession,
    meal_payload: dict,
) -> dict:
    meal_time = _parse_meal_time(meal_payload.get("meal_time"))
    record_date = meal_time.date()
    result = await db.execute(
        select(DailyCalorieRecord)
        .where(DailyCalorieRecord.user_id == user_id)
        .where(DailyCalorieRecord.date == record_date)
    )
    daily_record = result.scalar_one_or_none()
    if not daily_record:
        daily_record = await _create_daily_record(user_id, db, today=record_date)

    nutrient_totals = _sum_dish_nutrients(meal_payload.get("dishes") or [])
    nutrition_precision = meal_payload.get("nutrition_precision") or "estimated"
    meal_record = MealRecord(
        user_id=user_id,
        calorie_record_id=daily_record.id,
        meal_type=meal_payload.get("meal_type"),
        meal_time=meal_time,
        dishes_json=json.dumps(meal_payload.get("dishes") or [], ensure_ascii=False),
        total_calories=int(round(nutrient_totals["calories_kcal"])),
        protein_g=nutrient_totals["protein_g"],
        carbs_g=nutrient_totals["carbs_g"],
        fat_g=nutrient_totals["fat_g"],
        fiber_g=nutrient_totals["fiber_g"],
        sodium_mg=nutrient_totals["sodium_mg"],
        sugar_g=nutrient_totals["sugar_g"],
        nutrition_precision=nutrition_precision,
        nutrition_source=meal_payload.get("nutrition_source") or "manual",
        source_analysis_id=meal_payload.get("source_analysis_id"),
        budget=meal_payload.get("budget"),
        actual_cost=meal_payload.get("actual_cost"),
        notes=meal_payload.get("notes"),
        created_at=datetime.now(),
    )
    db.add(meal_record)

    daily_record.consumed_calories += int(round(nutrient_totals["calories_kcal"]))
    daily_record.consumed_protein_g += nutrient_totals["protein_g"]
    daily_record.consumed_carbs_g += nutrient_totals["carbs_g"]
    daily_record.consumed_fat_g += nutrient_totals["fat_g"]
    daily_record.consumed_fiber_g += nutrient_totals["fiber_g"]
    daily_record.consumed_sodium_mg += nutrient_totals["sodium_mg"]
    daily_record.consumed_sugar_g += nutrient_totals["sugar_g"]
    if nutrition_precision == "exact":
        daily_record.exact_calories_total += int(round(nutrient_totals["calories_kcal"]))
        daily_record.exact_entry_count += 1
    else:
        daily_record.estimated_calories_total += int(round(nutrient_totals["calories_kcal"]))
        daily_record.estimated_entry_count += 1
    if daily_record.target_calories is not None:
        daily_record.remaining_calories = daily_record.target_calories - daily_record.consumed_calories

    await db.commit()
    await db.refresh(daily_record)
    await db.refresh(meal_record)
    return {
        "meal_record": {
            "id": meal_record.id,
            "user_id": meal_record.user_id,
            "meal_type": meal_record.meal_type,
            "meal_time": meal_record.meal_time.isoformat(),
            "dishes": json.loads(meal_record.dishes_json) if meal_record.dishes_json else [],
            "total_calories": meal_record.total_calories,
            "protein_g": meal_record.protein_g,
            "carbs_g": meal_record.carbs_g,
            "fat_g": meal_record.fat_g,
            "fiber_g": meal_record.fiber_g,
            "sodium_mg": meal_record.sodium_mg,
            "sugar_g": meal_record.sugar_g,
            "nutrition_precision": meal_record.nutrition_precision,
            "nutrition_source": meal_record.nutrition_source,
            "budget": meal_record.budget,
            "actual_cost": meal_record.actual_cost,
            "notes": meal_record.notes,
            "created_at": meal_record.created_at,
        },
        "daily_record": _serialize_daily_record(daily_record),
    }


async def _create_daily_record(user_id: int, db: AsyncSession, *, today: date) -> DailyCalorieRecord:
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
        consumed_protein_g=0,
        consumed_carbs_g=0,
        consumed_fat_g=0,
        consumed_fiber_g=0,
        consumed_sodium_mg=0,
        consumed_sugar_g=0,
        estimated_calories_total=0,
        exact_calories_total=0,
        estimated_entry_count=0,
        exact_entry_count=0,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


def _serialize_daily_record(record: DailyCalorieRecord) -> dict:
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
        "consumed_fiber_g": record.consumed_fiber_g or 0,
        "consumed_sodium_mg": record.consumed_sodium_mg or 0,
        "consumed_sugar_g": record.consumed_sugar_g or 0,
        "estimated_calories_total": record.estimated_calories_total or 0,
        "exact_calories_total": record.exact_calories_total or 0,
        "estimated_entry_count": record.estimated_entry_count or 0,
        "exact_entry_count": record.exact_entry_count or 0,
    }


def _parse_meal_time(value: str | None) -> datetime:
    if not value:
        return datetime.now()
    return datetime.fromisoformat(value)


def _sum_dish_nutrients(dishes: list[dict]) -> dict:
    totals = {
        "calories_kcal": 0.0,
        "protein_g": 0.0,
        "carbs_g": 0.0,
        "fat_g": 0.0,
        "fiber_g": 0.0,
        "sodium_mg": 0.0,
        "sugar_g": 0.0,
    }
    for dish in dishes:
        quantity = float(dish.get("quantity") or 1)
        totals["calories_kcal"] += float(dish.get("calories_kcal") or 0) * quantity
        totals["protein_g"] += float(dish.get("protein_g") or 0) * quantity
        totals["carbs_g"] += float(dish.get("carbs_g") or 0) * quantity
        totals["fat_g"] += float(dish.get("fat_g") or 0) * quantity
        totals["fiber_g"] += float(dish.get("fiber_g") or 0) * quantity
        totals["sodium_mg"] += float(dish.get("sodium_mg") or 0) * quantity
        totals["sugar_g"] += float(dish.get("sugar_g") or 0) * quantity
    return totals
