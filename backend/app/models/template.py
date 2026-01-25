# backend/app/models/template.py
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from app.db.base import Base
from datetime import datetime, timezone


class PlanTemplate(Base):
    """方案模板表"""
    __tablename__ = "plan_templates"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # 模板信息
    template_name = Column(String(100))  # "周末亲子苏州游"
    template_type = Column(String(20))   # "travel" or "dining"
    
    # 存储的参数
    parameters = Column(JSON)  # {"destination": "苏州", "preferences": ["亲子游"]}
    decision_tags = Column(JSON)  # ["family_friendly", "low_intensity"]
    
    # 原始规划结果（简化版）
    plan_summary = Column(Text)
    
    # 使用统计
    use_count = Column(Integer, default=0)
    last_used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))