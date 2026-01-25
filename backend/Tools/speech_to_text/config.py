from __future__ import annotations

import os


class XfSettings:
    """
    讯飞语音听写相关配置，来自环境变量。

    必填：
      - XF_APP_ID
      - XF_API_KEY

    可选：
      - XF_ENGINE_TYPE: 引擎类型，默认 sms16k
      - XF_AUE: 音频编码，默认 raw（16k 采样 PCM）
    """

    app_id: str
    api_key: str
    engine_type: str
    aue: str

    def __init__(self) -> None:
        app_id = os.getenv("XF_APP_ID")
        api_key = os.getenv("XF_API_KEY")
        if not app_id or not api_key:
            raise RuntimeError("XF_APP_ID 和 XF_API_KEY 环境变量未配置，无法使用讯飞 STT")

        self.app_id = app_id
        self.api_key = api_key
        self.engine_type = os.getenv("XF_ENGINE_TYPE", "sms16k")
        self.aue = os.getenv("XF_AUE", "raw")


xf_settings = XfSettings()

