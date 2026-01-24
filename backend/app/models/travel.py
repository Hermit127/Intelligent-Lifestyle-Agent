"""
旅游规划相关模型
"""
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, Date, ForeignKey
from sqlalchemy.orm import relationship
from app.db.base import Base


class TravelPlan(Base):
    """旅游规划记录表"""
    __tablename__ = "travel_plans"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    
    # 规划信息
    title = Column(String(200), nullable=False)
    destination = Column(String(100), nullable=False)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    
    # 用户原始输入
    user_input = Column(Text, nullable=True)  # 用户的语音/文字输入
    
    # AI 生成的行程
    itinerary = Column(Text, nullable=False)  # JSON 格式存储详细行程
    
    # 附加信息
    weather_info = Column(Text, nullable=True)  # JSON 格式存储天气信息
    route_info = Column(Text, nullable=True)  # JSON 格式存储路线信息
    ticket_links = Column(Text, nullable=True)  # JSON 格式存储票务链接
    
    # Token 消耗
    tokens_used = Column(Integer, default=50)
    
    # 是否保存到本地
    is_saved_locally = Column(Integer, default=0)  # 0: 未保存, 1: 已保存
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    
    # 关系
    user = relationship("User", back_populates="travel_plans")
