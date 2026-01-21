import os


class Settings:
    """
    通过环境变量配置（.env 由 python-dotenv 加载）
    """

    FLASK_HOST: str = os.getenv("FLASK_HOST", "0.0.0.0")
    FLASK_PORT: int = int(os.getenv("FLASK_PORT", "8001"))
    FLASK_DEBUG: bool = os.getenv("FLASK_DEBUG", "true").lower() in ("1", "true", "yes", "y")

    # STT Provider: "azure" | "dummy"
    STT_PROVIDER: str = os.getenv("STT_PROVIDER", "dummy").lower()

    # Azure Speech (REST)
    AZURE_SPEECH_KEY: str | None = os.getenv("AZURE_SPEECH_KEY")
    AZURE_SPEECH_REGION: str | None = os.getenv("AZURE_SPEECH_REGION")  # e.g. "eastasia"
    AZURE_SPEECH_LANGUAGE: str = os.getenv("AZURE_SPEECH_LANGUAGE", "zh-CN")


settings = Settings()

