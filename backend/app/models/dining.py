"""
餐饮相关模型
"""
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, Float, ForeignKey
from sqlalchemy.orm import relationship
from app.db.base import Base


class MenuAnalysis(Base):
    """菜单分析记录表"""
    __tablename__ = "menu_analyses"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    
    # 图片信息
    image_url = Column(String(500), nullable=True)  # 菜单图片URL或路径
    
    # OCR 识别结果
    recognized_text = Column(Text, nullable=True)  # 原始识别文本
    dishes = Column(Text, nullable=False)  # JSON 格式存储菜品列表
    
    # 分析结果
    recommendations = Column(Text, nullable=True)  # JSON 格式存储推荐菜品
    allergy_warnings = Column(Text, nullable=True)  # JSON 格式存储过敏警告
    nutrition_info = Column(Text, nullable=True)  # JSON 格式存储营养信息
    
    # Token 消耗
    tokens_used = Column(Integer, default=10)
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    
    # 关系
    user = relationship("User", back_populates="menu_analyses")


class Dish(Base):
    """菜品数据库（可选：用于缓存常见菜品信息）"""
    __tablename__ = "dishes"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, index=True, nullable=False)
    
    # 基础信息
    category = Column(String(50), nullable=True)  # 分类：主食、肉类、蔬菜等
    ingredients = Column(Text, nullable=True)  # JSON 格式存储食材列表
    allergens = Column(Text, nullable=True)  # JSON 格式存储过敏原
    
    # 营养信息
    calories_per_100g = Column(Float, nullable=True)  # 每100克热量
    protein = Column(Float, nullable=True)
    fat = Column(Float, nullable=True)
    carbohydrate = Column(Float, nullable=True)
    
    # 标签
    tags = Column(Text, nullable=True)  # JSON 格式：低糖、低脂、高蛋白等
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
