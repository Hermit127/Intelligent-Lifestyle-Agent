"""
应用配置模块
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """应用配置"""
    
    # 应用基础配置
    APP_NAME: str = "Intelligent Lifestyle Agent"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # 数据库配置
    DATABASE_URL: str = "postgresql://lifestyle_user:lifestyle_pass@localhost:5432/lifestyle_agent"
    
    # JWT 配置
    SECRET_KEY: str = "your-super-secret-key-change-this"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7天
    
    # Redis 配置
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # AI 服务配置
    QWEN_API_KEY: Optional[str] = None
    QWEN_API_BASE: str = "https://dashscope.aliyuncs.com/api/v1"
    
    DEEPSEEK_API_KEY: Optional[str] = None
    DEEPSEEK_API_BASE: str = "https://api.deepseek.com/v1"
    
    TAVILY_API_KEY: Optional[str] = None
    
    # 地图与天气API
    AMAP_API_KEY: Optional[str] = None
    WEATHER_API_KEY: Optional[str] = None
    
    # Token 计费配置
    TOKEN_MENU_RECOGNITION: int = 10
    TOKEN_TRAVEL_PLANNING: int = 50
    TOKEN_DAILY_SIGNIN: int = 50
    TOKEN_NEW_USER_GIFT: int = 500
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
