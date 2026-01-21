from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class SttResult:
    """统一的语音识别结果结构."""

    text: str
    provider: str
    raw: dict | None = None


class SpeechToTextClient(ABC):
    """STT 抽象基类，便于后续扩展不同厂商."""

    @abstractmethod
    def transcribe(self, audio_bytes: bytes) -> SttResult:  # pragma: no cover - interface
        """将音频二进制数据转为文本."""
        raise NotImplementedError

