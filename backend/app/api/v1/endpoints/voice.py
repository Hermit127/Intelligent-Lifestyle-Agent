"""
语音助手 API：STT、意图解析与路由
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user_id
from app.db.session import get_db
from app.services.voice.audio_convert import infer_format, to_pcm16_16k_mono

logger = logging.getLogger(__name__)

router = APIRouter()


def _get_stt_client():
    """Lazy import Tools STT to avoid import errors when XF not configured."""
    try:
        from Tools.speech_to_text import get_stt_client
    except ImportError:
        import sys
        from pathlib import Path

        backend = Path(__file__).resolve().parents[4]
        if str(backend) not in sys.path:
            sys.path.insert(0, str(backend))
        from Tools.speech_to_text import get_stt_client

    return get_stt_client()


@router.post(
    "/stt",
    response_model=dict,
    summary="语音转文字",
    description="上传音频文件，返回识别文本。需 JWT。",
)
async def speech_to_text(
    file: UploadFile = File(..., alias="file"),
    user_id: int = Depends(get_current_user_id),
):
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="缺少音频文件",
        )
    try:
        audio_bytes = await file.read()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"读取音频失败: {e}",
        )
    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="音频文件为空",
        )

    # 讯飞要求 PCM 16kHz 单声道 L16；APP 上传多为 m4a，先转换
    fmt = infer_format(file.filename)
    logger.info(f"收到音频文件: {file.filename}, 格式: {fmt}, 原始大小: {len(audio_bytes)} 字节")
    
    pcm = to_pcm16_16k_mono(audio_bytes, fmt=fmt)
    if pcm is not None:
        duration_seconds = len(pcm) / (16000 * 2)  # 16kHz, 16-bit (2 bytes)
        logger.info(f"STT 音频已转换 {fmt} -> PCM 16k mono, {len(audio_bytes)} -> {len(pcm)} 字节, 时长约 {duration_seconds:.2f} 秒")
        audio_bytes = pcm
    else:
        logger.warning("STT 音频未转换（格式=%s），直接使用原字节；若缺 pydub/ffmpeg 可能导致讯飞格式错误", fmt)

    try:
        client = _get_stt_client()
        result = await asyncio.to_thread(client.transcribe, audio_bytes)
        if not (result.text or "").strip():
            logger.warning("讯飞 STT 返回空文本，可能原因：音频格式需 PCM 16k（请安装 ffmpeg）、录音过短或静音")
        return {"text": result.text or "", "provider": result.provider}
    except RuntimeError as e:
        error_msg = str(e)
        logger.exception("语音识别失败: %s", error_msg)
        
        # 检查是否是讯飞API错误
        if "10404" in error_msg or "no category route found" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="讯飞语音识别API配置错误或密钥已过期，请联系管理员更新API密钥",
            )
        elif "XF_APP_ID" in error_msg or "XF_API_KEY" in error_msg or "XF_API_SECRET" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="语音识别服务未正确配置（缺少讯飞环境变量），请联系管理员检查 XF_APP_ID/XF_API_KEY/XF_API_SECRET",
            )
        elif "识别超时" in error_msg or "timeout" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="语音识别超时，请缩短录音时长后重试，或改用文字输入",
            )
        elif "Broken pipe" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="语音识别服务连接中断，请稍后重试或使用文字输入",
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="语音识别服务暂时不可用，请使用文字输入",
            )
    except Exception as e:
        logger.exception("语音识别失败: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="语音识别服务暂时不可用，请使用文字输入",
        )


class VoiceAssistantRequest(BaseModel):
    text: str


class VoiceAssistantResponse(BaseModel):
    success: bool
    intent: str
    route: str
    route_params: dict[str, Any] = {}
    data: dict[str, Any] | None = None
    message: str


@router.post(
    "/assistant",
    response_model=VoiceAssistantResponse,
    summary="语音助手",
    description="提交用户文本，解析意图并执行对应操作，返回路由与数据。",
)
async def voice_assistant(
    body: VoiceAssistantRequest,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    from app.services.voice.service import process

    result = await process(user_id=user_id, text=body.text, db=db)
    return VoiceAssistantResponse(**result)
