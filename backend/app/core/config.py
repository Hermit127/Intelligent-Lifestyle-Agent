"""
应用配置模块
"""
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings

# 优先从 backend/.env 加载，避免从项目根启动时读错 .env
# override=False：不覆盖已存在的环境变量（Docker 等注入的 DATABASE_URL 等优先）
try:
    from dotenv import load_dotenv
    _env = Path(__file__).resolve().parents[2] / ".env"
    if _env.exists():
        load_dotenv(dotenv_path=_env, override=False)
except Exception:
    pass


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
    
    # AI 服务配置（硬编码方式）
    QWEN_API_KEY: str = "sk-88cccff6b0854e51961af6e02bb354d3"
    QWEN_API_BASE: str = "https://dashscope.aliyuncs.com/api/v1"
    
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_API_BASE: str = "https://api.deepseek.com/v1"

    # 豆包（火山方舟 Ark）主力模型配置
    PRIMARY_LLM_PROVIDER: str = "doubao"
    DOUBAO_API_KEY: str = "7636664a-017e-43de-9e1f-4821fc604f78"
    DOUBAO_API_BASE: str = "https://ark.cn-beijing.volces.com/api/v3"
    DOUBAO_MODEL: str = "doubao-seed-2-0-lite-260215"
    EMBEDDING_API_KEY: Optional[str] = None
    EMBEDDING_API_BASE: Optional[str] = None
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSION: int = 256
    RAG_TOP_K: int = 5

    # Generation pipeline (GIER)
    ENABLE_GIER_PIPELINE: bool = True
    ENABLE_GIER_TRAVEL_GIER: bool = True
    ENABLE_GIER_DINING_GIER: bool = True
    ENABLE_GIER_LEARNING_GIER: bool = True
    GIER_USE_LLM_ASSIST: bool = False
    GIER_MAX_REVISION_ROUNDS: int = 1
    GIER_MIN_PASS_THRESHOLD: float = 75.0
    GIER_FAIL_OPEN: bool = True
    
    # Milvus Lite 向量数据库（进程内运行，通过本地 .db 文件存储）
    MILVUS_LITE_DB_PATH: str = "./data/milvus_lite.db"
    MILVUS_COLLECTION_PREFIX: str = "lifestyle"

    # ReAct 自主循环
    REACT_MAX_STEPS: int = 8
    REACT_LLM_MODEL: str = "doubao-seed-2-0-lite-260215"

    # 地图API（硬编码方式）
    AMAP_API_KEY: str = "476f2a1254a75e35740c3551683deddb"
    
    # 讯飞语音听写（Tools 语音转文字）
    XF_APP_ID: Optional[str] = None
    XF_API_KEY: Optional[str] = None
    XF_API_SECRET: Optional[str] = None
    
    # Token 计费配置
    TOKEN_MENU_RECOGNITION: int = 10
    TOKEN_TRAVEL_PLANNING: int = 50
    TOKEN_DAILY_SIGNIN: int = 50
    TOKEN_NEW_USER_GIFT: int = 500

    # ===== 可观测性 / 性能分析 =====
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"  # "json" | "text"
    SLOW_QUERY_THRESHOLD_MS: int = 500

    # ===== Dev / Agile Testing（绕过数据库） =====
    # 仅建议在本地开发环境使用：让部分接口不访问数据库，改用内存状态。
    DEV_BYPASS_DB: bool = False  # 关闭开发模式,连接数据库
    DEV_TOKEN_BALANCE: int = 10000  # 增加token余额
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
