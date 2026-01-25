from __future__ import annotations

"""
Tools.speech_to_text

后端统一使用的“语音转文字”工具层，目前实现为科大讯飞 WebAPI。

用法示例（在你的业务代码中）::

    from Tools.speech_to_text import get_stt_client

    client = get_stt_client()
    result = client.transcribe(audio_bytes)
    print(result.text)
"""

from .base import SpeechToTextClient, SttResult
from .xf_provider import XunFeiSttClient, get_default_client


def get_stt_client() -> SpeechToTextClient:
    """获取默认 STT 客户端（目前为讯飞实现）."""

    return get_default_client()


__all__ = [
    "SpeechToTextClient",
    "SttResult",
    "XunFeiSttClient",
    "get_stt_client",
]

