"""
将上传的音频（m4a/aac 等）转为讯飞 STT 所需的 PCM 16kHz 单声道 L16。
使用 ffmpeg 子进程；需系统安装 ffmpeg。
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Optional


def _ffmpeg_fmt(fmt: str) -> str:
    if fmt in ("m4a", "aac", "mp3", "wav"):
        return fmt
    return "m4a"


def to_pcm16_16k_mono(audio_bytes: bytes, fmt: str = "m4a") -> Optional[bytes]:
    """
    转换为 PCM 16-bit 16kHz 单声道 raw bytes。
    若转换失败（如未装 ffmpeg）返回 None。
    """
    fmt = _ffmpeg_fmt(fmt)
    with tempfile.NamedTemporaryFile(suffix=f".{fmt}", delete=False) as inp:
        inp.write(audio_bytes)
        inp.flush()
        path_in = Path(inp.name)
    try:
        out = subprocess.run(
            [
                "ffmpeg", "-i", str(path_in),
                "-f", "s16le", "-acodec", "pcm_s16le",
                "-ar", "16000", "-ac", "1",
                "-",
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )
        if out.returncode != 0:
            return None
        return out.stdout or None
    except (FileNotFoundError, subprocess.TimeoutExpired, Exception):
        return None
    finally:
        path_in.unlink(missing_ok=True)


def infer_format(filename: Optional[str]) -> str:
    if not filename:
        return "m4a"
    n = (filename or "").lower()
    if n.endswith(".m4a") or "m4a" in n:
        return "m4a"
    if n.endswith(".aac"):
        return "aac"
    if n.endswith(".mp3"):
        return "mp3"
    if n.endswith(".wav"):
        return "wav"
    return "m4a"
