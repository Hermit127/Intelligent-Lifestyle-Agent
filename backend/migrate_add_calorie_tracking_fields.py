"""
数据库迁移脚本：补齐 daily_calorie_records 的营养追踪字段
"""
import asyncio

import asyncpg

from app.core.config import settings


async def migrate() -> None:
    conn = await asyncpg.connect(settings.DATABASE_URL)
    try:
        print("开始补齐 daily_calorie_records 字段...")
        print("=" * 60)

        columns_to_add = [
            ("consumed_fiber_g", "DOUBLE PRECISION NOT NULL DEFAULT 0"),
            ("consumed_sodium_mg", "DOUBLE PRECISION NOT NULL DEFAULT 0"),
            ("consumed_sugar_g", "DOUBLE PRECISION NOT NULL DEFAULT 0"),
            ("estimated_calories_total", "INTEGER NOT NULL DEFAULT 0"),
            ("exact_calories_total", "INTEGER NOT NULL DEFAULT 0"),
            ("estimated_entry_count", "INTEGER NOT NULL DEFAULT 0"),
            ("exact_entry_count", "INTEGER NOT NULL DEFAULT 0"),
        ]

        for column_name, column_type in columns_to_add:
            result = await conn.fetch(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_name = 'daily_calorie_records'
                  AND column_name = $1
                """,
                column_name,
            )

            if result:
                print(f"✓ 字段 '{column_name}' 已存在，跳过")
                continue

            await conn.execute(
                f"ALTER TABLE daily_calorie_records ADD COLUMN {column_name} {column_type}"
            )
            print(f"✅ 成功添加字段: {column_name} ({column_type})")

        print("=" * 60)
        print("✅ 迁移完成")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(migrate())
