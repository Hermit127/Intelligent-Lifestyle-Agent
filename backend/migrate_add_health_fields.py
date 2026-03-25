"""
数据库迁移脚本：添加健康档案字段到 users 表
"""
import asyncio
import asyncpg
from app.core.config import settings


async def migrate():
    """执行迁移"""
    # 从 DATABASE_URL 中解析连接信息
    db_url = settings.DATABASE_URL.replace("postgresql://", "")
    
    # 连接到数据库
    conn = await asyncpg.connect(settings.DATABASE_URL.replace("postgresql://", "postgresql://"))
    
    try:
        print("开始数据库迁移...")
        print("=" * 60)
        
        # 检查列是否已存在
        columns_to_add = [
            ("height_cm", "INTEGER"),
            ("weight_kg", "INTEGER"),
            ("gender", "VARCHAR(10)"),
            ("birth_date", "DATE"),
            ("activity_level", "VARCHAR(20)"),
            ("target_calories", "INTEGER"),
            ("health_goals", "TEXT"),
            ("medical_restrictions", "TEXT"),
            ("forbidden_foods", "TEXT"),
            ("preferred_mode", "VARCHAR(20) DEFAULT 'standard'"),
        ]
        
        for column_name, column_type in columns_to_add:
            # 检查列是否存在
            check_query = """
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = 'users' AND column_name = $1
            """
            result = await conn.fetch(check_query, column_name)
            
            if result:
                print(f"✓ 字段 '{column_name}' 已存在，跳过")
            else:
                # 添加列
                alter_query = f"ALTER TABLE users ADD COLUMN {column_name} {column_type}"
                await conn.execute(alter_query)
                print(f"✅ 成功添加字段: {column_name} ({column_type})")
        
        print("=" * 60)
        print("✅ 数据库迁移完成！")
        
    except Exception as e:
        print(f"❌ 迁移失败: {e}")
        raise
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(migrate())
