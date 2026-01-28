from __future__ import annotations

import os
from pathlib import Path


class XfSettings:
    """
    讯飞语音听写相关配置，来自环境变量。

    必填：
      - XF_APP_ID
      - XF_API_KEY（对应控制台的 API Key）
      - XF_API_SECRET（对应控制台的 API Secret）

    可选：
      - XF_ENGINE_TYPE: 引擎类型，默认 sms16k
      - XF_AUE: 音频编码，默认 raw（16k 采样 PCM）
    """

    app_id: str
    api_key: str
    api_secret: str
    engine_type: str
    aue: str

    def __init__(self) -> None:
        # 尝试从 .env 文件加载环境变量
        self._load_env_if_needed()
        
        app_id = os.getenv("XF_APP_ID")
        api_key = os.getenv("XF_API_KEY")
        api_secret = os.getenv("XF_API_SECRET")
        
        if not app_id or not api_key or not api_secret:
            # 打印调试信息
            print("当前环境变量:")
            for key, value in os.environ.items():
                if "XF" in key.upper():
                    print(f"  {key}: {'*' * len(value)}")
            
            raise RuntimeError("XF_APP_ID, XF_API_KEY 和 XF_API_SECRET 环境变量未配置，无法使用讯飞 STT")

        self.app_id = app_id
        self.api_key = api_key
        self.api_secret = api_secret
        self.engine_type = os.getenv("XF_ENGINE_TYPE", "sms16k")
        self.aue = os.getenv("XF_AUE", "raw")
        
        print(f"讯飞配置已加载: app_id={self.app_id[:8]}..., api_key={self.api_key[:8]}...")

    def _load_env_if_needed(self) -> None:
        """如果需要，从 .env 文件加载环境变量"""
        # 检查环境变量是否已设置
        if os.getenv("XF_APP_ID") and os.getenv("XF_API_KEY") and os.getenv("XF_API_SECRET"):
            return  # 环境变量已设置，无需加载 .env
        
        try:
            from dotenv import load_dotenv
            
            # 尝试从多个位置加载 .env 文件
            possible_paths = [
                # 当前目录
                Path(__file__).parent / ".env",
                # 父目录 (Tools目录)
                Path(__file__).parent.parent / ".env",
                # 项目根目录 (backend目录)
                Path(__file__).parent.parent.parent / ".env",
                # 项目根目录的父目录 (Intelligent-Lifestyle-Agent目录)
                Path(__file__).parent.parent.parent.parent / ".env",
            ]
            
            for env_path in possible_paths:
                if env_path.exists():
                    print(f"从 {env_path} 加载环境变量")
                    load_dotenv(dotenv_path=env_path, override=True)
                    return
            
            print("警告: 未找到 .env 文件")
            
        except ImportError:
            print("提示: 安装 python-dotenv 以自动加载 .env 文件")
            print("运行: pip install python-dotenv")


xf_settings = XfSettings()