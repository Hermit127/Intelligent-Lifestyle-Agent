"""Normalize voice, image, and text into a shared intent packet."""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from typing import Any, Dict, Optional

from app.constants.modes import UnifiedMode, normalize_mode
from app.schemas.common.evidence import EvidenceItem
from app.schemas.multimodal import UserIntentPacket
from app.services.user.ai_client import QwenVLClient
from app.services.voice.audio_convert import infer_format, to_pcm16_16k_mono

logger = logging.getLogger(__name__)


class InputNormalizer:
    """Cross-modality input normalization."""

    def __init__(self) -> None:
        self.qwen_client = QwenVLClient()

    async def normalize(
        self,
        *,
        user_id: int,
        payload: Dict[str, Any],
        primary_modality: str,
        domain_hint: Optional[str] = None,
        mode: str | UnifiedMode | None = None,
    ) -> UserIntentPacket:
        normalized_mode = normalize_mode(mode, default=UnifiedMode.STANDARD)
        if primary_modality == "voice":
            return await self.normalize_voice(
                user_id=user_id,
                payload=payload,
                domain_hint=domain_hint,
                mode=normalized_mode,
            )
        if primary_modality == "image":
            return await self.normalize_image(
                user_id=user_id,
                payload=payload,
                domain_hint=domain_hint,
                mode=normalized_mode,
            )
        return self.normalize_text(
            user_id=user_id,
            payload=payload,
            domain_hint=domain_hint,
            mode=normalized_mode,
        )

    def normalize_text(
        self,
        *,
        user_id: int,
        payload: Dict[str, Any],
        domain_hint: Optional[str],
        mode: UnifiedMode,
    ) -> UserIntentPacket:
        text = (payload.get("text") or payload.get("text_input") or payload.get("voice_input") or "").strip()
        evidence = []
        if text:
            evidence.append(
                EvidenceItem(
                    source_type="user_input",
                    source_name="text_input",
                    modality="text",
                    content=text,
                    conclusion="文本输入已归一化为语义文本",
                )
            )
        return UserIntentPacket(
            user_id=user_id,
            primary_modality="text",
            modalities=["text"],
            raw_input=dict(payload),
            semantic_text=text,
            domain_hint=domain_hint,
            mode=mode,
            structured_payload=dict(payload),
            entities=self._extract_entities(text),
            evidence=evidence,
        )

    async def normalize_voice(
        self,
        *,
        user_id: int,
        payload: Dict[str, Any],
        domain_hint: Optional[str],
        mode: UnifiedMode,
    ) -> UserIntentPacket:
        transcript = (payload.get("transcript") or payload.get("text") or payload.get("voice_input") or "").strip()
        evidence = []

        if not transcript and payload.get("audio_bytes"):
            transcript = await self._transcribe_audio(
                audio_bytes=payload.get("audio_bytes"),
                filename=payload.get("filename") or "audio.m4a",
            )

        if transcript:
            evidence.append(
                EvidenceItem(
                    source_type="transcript",
                    source_name="speech_to_text",
                    modality="voice",
                    content=transcript,
                    conclusion="语音输入已转换为语义文本",
                    metadata={"provider": payload.get("provider")},
                )
            )

        packet = self.normalize_text(
            user_id=user_id,
            payload={**payload, "text": transcript},
            domain_hint=domain_hint,
            mode=mode,
        )
        packet.primary_modality = "voice"
        packet.modalities = ["voice", "text"]
        packet.evidence = evidence + packet.evidence
        return packet

    async def normalize_image(
        self,
        *,
        user_id: int,
        payload: Dict[str, Any],
        domain_hint: Optional[str],
        mode: UnifiedMode,
    ) -> UserIntentPacket:
        image_base64 = payload.get("image_base64")
        semantic_text = (payload.get("semantic_text") or "").strip()
        evidence = []

        if image_base64 and not semantic_text:
            prompt = self._image_prompt(domain_hint)
            try:
                semantic_text = await self.qwen_client.recognize_image(image_base64, prompt)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Image normalization fallback used: %s", exc)
                semantic_text = "图像输入已接收，但识别结果不可用"

        if semantic_text:
            evidence.append(
                EvidenceItem(
                    source_type="image_recognition",
                    source_name="qwen_vl",
                    modality="image",
                    content=semantic_text,
                    conclusion="图像内容已转为可编排的语义文本",
                )
            )

        return UserIntentPacket(
            user_id=user_id,
            primary_modality="image",
            modalities=["image", "text"],
            raw_input=dict(payload),
            semantic_text=semantic_text,
            domain_hint=domain_hint,
            mode=mode,
            structured_payload=dict(payload),
            entities=self._extract_entities(semantic_text),
            evidence=evidence,
        )

    async def _transcribe_audio(self, *, audio_bytes: bytes, filename: str) -> str:
        try:
            client = self._get_stt_client()
            fmt = infer_format(filename)
            pcm = to_pcm16_16k_mono(audio_bytes, fmt=fmt)
            result = await asyncio.to_thread(client.transcribe, pcm or audio_bytes)
            return (result.text or "").strip()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Audio normalization fallback used: %s", exc)
            return ""

    def _get_stt_client(self):
        try:
            from Tools.speech_to_text import get_stt_client
        except ImportError:
            import sys

            backend = Path(__file__).resolve().parents[4]
            if str(backend) not in sys.path:
                sys.path.insert(0, str(backend))
            from Tools.speech_to_text import get_stt_client
        return get_stt_client()

    def _image_prompt(self, domain_hint: Optional[str]) -> str:
        if domain_hint == "dining":
            return (
                "请识别图片中的菜单或点餐信息，仅输出简洁菜品与价格文本。"
            )
        return "请识别图片中的关键信息，并用简洁中文总结。"

    def _extract_entities(self, text: str) -> Dict[str, Any]:
        entities: Dict[str, Any] = {}
        if not text:
            return entities

        days_match = re.search(r"(\d+)\s*[天日]", text)
        if days_match:
            entities["days"] = int(days_match.group(1))

        mode_map = {
            "保守": "conservative",
            "稳妥": "conservative",
            "标准": "standard",
            "平衡": "standard",
            "探索": "exploratory",
            "尝鲜": "exploratory",
        }
        for token, mode in mode_map.items():
            if token in text:
                entities["mode"] = mode
                break

        if any(keyword in text for keyword in ["旅游", "行程", "出行", "旅行"]):
            entities["domain_hint"] = "travel"
        elif any(keyword in text for keyword in ["菜单", "吃饭", "餐饮", "菜品"]):
            entities["domain_hint"] = "dining"

        return entities
