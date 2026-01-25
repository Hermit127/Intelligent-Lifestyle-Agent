from __future__ import annotations

"""
Tools.api

放置与“工具层能力”相关的 HTTP API 适配（如语音转文字）。
"""

from .speech_to_text import create_speech_to_text_blueprint

__all__ = ["create_speech_to_text_blueprint"]

