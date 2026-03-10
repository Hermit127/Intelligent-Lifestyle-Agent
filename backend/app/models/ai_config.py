"""
用户自定义 AI 模型配置
"""
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from app.db.base import Base


class UserAIConfig(Base):
    """用户 AI 模型配置表"""
    __tablename__ = "user_ai_configs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)

    # 模型提供商标识: deepseek / qwen / zhipu / moonshot / baichuan
    provider = Column(String(50), nullable=False)
    model_name = Column(String(100), nullable=False)  # 具体模型名称
    api_key = Column(String(255), nullable=False)  # 用户自己的 API Key
    api_base = Column(String(255), nullable=False)  # API 基础地址

    is_active = Column(Boolean, default=True)  # 是否启用（每用户只能有一个 active）

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
                        onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    # 关系
    user = relationship("User", backref="ai_configs")
