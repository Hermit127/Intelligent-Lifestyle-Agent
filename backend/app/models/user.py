"""
用户模型
"""
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, ForeignKey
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
