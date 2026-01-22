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
    # IMPORTANT: 不要在代码里硬编码真实密钥，请通过 .env / 环境变量配置。
    QWEN_API_KEY: Optional[str] = "sk-326918771505490b95636fb3975bfc0b"
    QWEN_API_BASE: str = "https://dashscope.aliyuncs.com/api/v1"
    
    # IMPORTANT: 不要在代码里硬编码真实密钥，请通过 .env / 环境变量配置。
    DEEPSEEK_API_KEY: Optional[str] = "sk-91a9b5248d3b4f5aa4656b01169d0999"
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

    # ===== Dev / Agile Testing（绕过数据库） =====
    # 仅建议在本地开发环境使用：让部分接口不访问数据库，改用内存状态。
    DEV_BYPASS_DB: bool = False
    DEV_TOKEN_BALANCE: int = 500
    # JSON 字符串：例如 ["花生","牛奶"]
    DEV_USER_ALLERGIES_JSON: str = "[]"
    # JSON 字符串：例如 ["少油","少盐","控糖"]
    DEV_USER_DIETARY_PREFERENCES_JSON: str = "[]"
    
    class Config:
        # 兼容从项目根目录或 backend/ 目录启动 uvicorn：自动向上寻找 .env
        env_file = (
            ".env",
            "../.env",
            "../../.env",
            "../../../.env",
        )
        case_sensitive = True


settings = Settings()
