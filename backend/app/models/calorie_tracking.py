"""
卡路里追踪模型
"""
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Date, Float
from sqlalchemy.orm import relationship
from app.db.base import Base


class DailyCalorieRecord(Base):
    """每日卡路里记录表"""
    __tablename__ = "daily_calorie_records"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    
    date = Column(Date, nullable=False, index=True)  # 记录日期
    
    # 卡路里数据
    bmr = Column(Integer, nullable=True)  # 基础代谢率
    tdee = Column(Integer, nullable=True)  # 总日消耗（包括活动）
    target_calories = Column(Integer, nullable=True)  # 当日目标卡路里
    consumed_calories = Column(Integer, default=0, nullable=False)  # 已摄入卡路里
    remaining_calories = Column(Integer, nullable=True)  # 剩余可摄入
    
    # 营养素追踪
    consumed_protein_g = Column(Float, default=0, nullable=False)
    consumed_carbs_g = Column(Float, default=0, nullable=False)
    consumed_fat_g = Column(Float, default=0, nullable=False)
    consumed_fiber_g = Column(Float, default=0, nullable=False)
    consumed_sodium_mg = Column(Float, default=0, nullable=False)
    consumed_sugar_g = Column(Float, default=0, nullable=False)
    estimated_calories_total = Column(Integer, default=0, nullable=False)
    exact_calories_total = Column(Integer, default=0, nullable=False)
    estimated_entry_count = Column(Integer, default=0, nullable=False)
    exact_entry_count = Column(Integer, default=0, nullable=False)
    
    created_at = Column(
        DateTime, 
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
    
    # 关系
    user = relationship("User", back_populates="calorie_records")


class MealRecord(Base):
    """用餐记录表"""
    __tablename__ = "meal_records"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    calorie_record_id = Column(Integer, ForeignKey("daily_calorie_records.id"), nullable=True)
    
    meal_type = Column(String(20), nullable=False)  # breakfast/lunch/dinner/snack
    meal_time = Column(DateTime, nullable=False)
    
    # 菜品信息
    dishes_json = Column(Text, nullable=True)  # JSON格式存储菜品列表
    total_calories = Column(Integer, nullable=True)
    protein_g = Column(Float, default=0, nullable=False)
    carbs_g = Column(Float, default=0, nullable=False)
    fat_g = Column(Float, default=0, nullable=False)
    fiber_g = Column(Float, default=0, nullable=False)
    sodium_mg = Column(Float, default=0, nullable=False)
    sugar_g = Column(Float, default=0, nullable=False)
    nutrition_precision = Column(String(20), default="estimated", nullable=False)
    nutrition_source = Column(String(50), default="menu_analysis", nullable=False)
    source_analysis_id = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)
    
    # 预算
    budget = Column(Integer, nullable=True)  # 本餐预算（元）
    actual_cost = Column(Integer, nullable=True)  # 实际花费
    
    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
