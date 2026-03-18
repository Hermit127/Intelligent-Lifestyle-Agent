"""
用户模型
"""
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, ForeignKey, Date
from sqlalchemy.orm import relationship
from app.db.base import Base


class User(Base):
    """用户表"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=True)
    hashed_password = Column(String(255), nullable=False)
    
    # Token 余额
    token_balance = Column(Integer, default=500, nullable=False)
    
    # 个人档案
    nickname = Column(String(50), nullable=True)
    avatar_url = Column(String(255), nullable=True)
    
    # 健康档案
    allergies = Column(Text, nullable=True)  # JSON 格式存储过敏源列表
    dietary_preferences = Column(Text, nullable=True)  # JSON 格式存储饮食偏好
    health_goals = Column(Text, nullable=True)  # JSON 格式存储控糖/减脂等目标
    medical_restrictions = Column(Text, nullable=True)  # JSON 格式存储糖尿病/痛风等医学约束
    forbidden_foods = Column(Text, nullable=True)  # JSON 格式存储明确禁食项
    
    # 身体数据（用于卡路里计算）
    height_cm = Column(Integer, nullable=True)  # 身高（厘米）
    weight_kg = Column(Integer, nullable=True)  # 体重（公斤）
    gender = Column(String(10), nullable=True)  # male/female/other
    birth_date = Column(Date, nullable=True)  # 出生日期
    activity_level = Column(String(20), nullable=True)  # sedentary/light/moderate/active/very_active
    target_calories = Column(Integer, nullable=True)  # 目标每日卡路里（如果用户自定义）
    
    # 全局偏好模式: conservative / standard / exploratory
    preferred_mode = Column(String(20), nullable=True, default="standard")

    # 签到相关
    last_signin_date = Column(DateTime, nullable=True)
    signin_streak = Column(Integer, default=0)
    
    # 状态
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    
    # 关系
    token_records = relationship("TokenRecord", back_populates="user")
    menu_analyses = relationship("MenuAnalysis", back_populates="user")
    travel_plans = relationship("TravelPlan", back_populates="user")
    learning_sessions = relationship("LearningSession", back_populates="user")
    preference_memories = relationship("PreferenceMemory", back_populates="user")
    preference_facts = relationship("PreferenceFact", back_populates="user")
    preference_update_logs = relationship("PreferenceUpdateLog", back_populates="user")
    rag_vector_documents = relationship("RagVectorDocument", back_populates="user")
    daily_status_records = relationship("DailyStatusRecord", back_populates="user")
    calorie_records = relationship("DailyCalorieRecord", back_populates="user")


class TokenRecord(Base):
    """Token 消费记录表"""
    __tablename__ = "token_records"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    
    # 交易信息
    amount = Column(Integer, nullable=False)  # 正数为获得，负数为消费
    balance_after = Column(Integer, nullable=False)  # 交易后余额
    transaction_type = Column(String(50), nullable=False)  # signin, menu_recognition, travel_planning, gift
    description = Column(String(255), nullable=True)
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    
    # 关系
    user = relationship("User", back_populates="token_records")


class DailyStatusRecord(Base):
    """每日状态记录表"""
    __tablename__ = "daily_status_records"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    
    date = Column(Date, nullable=False, index=True)  # 记录日期
    status_list = Column(Text, nullable=True)  # 存储状态列表（JSON）
    mood = Column(String(50), nullable=True)
    energy_level = Column(Integer, nullable=True)  # 1-10
    special_needs = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关系
    user = relationship("User", back_populates="daily_status_records")
