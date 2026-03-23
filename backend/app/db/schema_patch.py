"""轻量级数据库补丁：用于为历史库补齐关键缺失列。"""
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


USER_COLUMNS_PATCHES = [
    ("allergies", "TEXT"),
    ("dietary_preferences", "TEXT"),
    ("health_goals", "TEXT"),
    ("medical_restrictions", "TEXT"),
    ("forbidden_foods", "TEXT"),
    ("height_cm", "INTEGER"),
    ("weight_kg", "INTEGER"),
    ("gender", "VARCHAR(10)"),
    ("birth_date", "DATE"),
    ("activity_level", "VARCHAR(20)"),
    ("target_calories", "INTEGER"),
    ("preferred_mode", "VARCHAR(20)"),
    ("last_signin_date", "TIMESTAMP"),
    ("signin_streak", "INTEGER DEFAULT 0"),
]

DAILY_CALORIE_COLUMNS_PATCHES = [
    ("consumed_fiber_g", "DOUBLE PRECISION DEFAULT 0"),
    ("consumed_sodium_mg", "DOUBLE PRECISION DEFAULT 0"),
    ("consumed_sugar_g", "DOUBLE PRECISION DEFAULT 0"),
    ("estimated_calories_total", "INTEGER DEFAULT 0"),
    ("exact_calories_total", "INTEGER DEFAULT 0"),
    ("estimated_entry_count", "INTEGER DEFAULT 0"),
    ("exact_entry_count", "INTEGER DEFAULT 0"),
]


async def patch_legacy_user_columns(engine: AsyncEngine) -> None:
    """为旧版 users 表补齐列（幂等）。"""
    async with engine.begin() as conn:
        table_exists = await conn.scalar(text("SELECT to_regclass('public.users')"))
        if not table_exists:
            return

        for column_name, column_type in USER_COLUMNS_PATCHES:
            await conn.execute(
                text(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {column_name} {column_type}")
            )


async def patch_legacy_calorie_columns(engine: AsyncEngine) -> None:
    """为旧版 daily_calorie_records 表补齐列（幂等）。"""
    async with engine.begin() as conn:
        table_exists = await conn.scalar(text("SELECT to_regclass('public.daily_calorie_records')"))
        if not table_exists:
            return

        for column_name, column_type in DAILY_CALORIE_COLUMNS_PATCHES:
            await conn.execute(
                text(
                    f"ALTER TABLE daily_calorie_records ADD COLUMN IF NOT EXISTS {column_name} {column_type}"
                )
            )
