"""Normalize voice, image, and text into a shared intent packet."""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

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
        entities = self._extract_entities(text)
        structured_payload = dict(payload)
        if text and not structured_payload.get("text_input"):
            structured_payload["text_input"] = text
        self._merge_entities_into_payload(structured_payload, entities)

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
            structured_payload=structured_payload,
            entities=entities,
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
                "请识别图片中的菜单或点餐信息。\n\n"
                "请按照以下格式返回，每行一道菜：\n"
                "菜品名称1 | 价格1\n"
                "菜品名称2 | 价格2\n"
                "...\n\n"
                "仅输出菜品与价格，不要输出其他内容。"
            )
        return "请识别图片中的关键信息，并用简洁中文总结。"

    def _extract_entities(self, text: str) -> Dict[str, Any]:
        entities: Dict[str, Any] = {}
        if not text:
            return entities

        days_match = re.search(r"(\d+)\s*[天日]", text)
        if days_match:
            entities["days"] = int(days_match.group(1))

        destination = self._extract_destination(text)
        if destination:
            entities["destination"] = destination

        daily_budget = self._extract_daily_budget(text)
        if daily_budget is not None:
            entities["daily_budget_limit"] = daily_budget

        preferences = self._extract_travel_preferences(text)
        if preferences:
            entities["preferences"] = preferences

        must_visit_pois = self._extract_must_visit_pois(text)
        if must_visit_pois:
            entities["must_visit_pois"] = must_visit_pois

        if any(keyword in text for keyword in ["下雨", "雨天", "暴雨", "雷阵雨"]):
            entities["plan_type"] = "rainy"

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

    def _merge_entities_into_payload(self, payload: Dict[str, Any], entities: Dict[str, Any]) -> None:
        if entities.get("days") and payload.get("days") is None:
            payload["days"] = entities["days"]

        if entities.get("destination") and not payload.get("destination"):
            payload["destination"] = entities["destination"]

        merged_preferences: List[str] = []
        current_preferences = payload.get("preferences")
        if isinstance(current_preferences, list):
            merged_preferences.extend([str(item) for item in current_preferences if item])
        for pref in entities.get("preferences") or []:
            if pref not in merged_preferences:
                merged_preferences.append(pref)
        if merged_preferences:
            payload["preferences"] = merged_preferences

        constraint_set = payload.get("constraint_set")
        if not isinstance(constraint_set, dict):
            constraint_set = {}
        hard = constraint_set.get("hard")
        if not isinstance(hard, dict):
            hard = {}

        daily_budget = entities.get("daily_budget_limit")
        if daily_budget is not None and hard.get("daily_budget_limit") is None:
            hard["daily_budget_limit"] = daily_budget

        existing_must_visit = hard.get("must_visit_pois")
        if not isinstance(existing_must_visit, list):
            existing_must_visit = []
        for poi in entities.get("must_visit_pois") or []:
            if poi not in existing_must_visit:
                existing_must_visit.append(poi)
        if existing_must_visit:
            hard["must_visit_pois"] = existing_must_visit

        if hard:
            constraint_set["hard"] = hard
            payload["constraint_set"] = constraint_set

        if entities.get("plan_type") and not payload.get("plan_type"):
            payload["plan_type"] = entities["plan_type"]

    def _extract_destination(self, text: str) -> Optional[str]:
        pattern = re.compile(r"(?:去|到|前往|想去|计划去|飞往|目的地(?:是|为)?)([\u4e00-\u9fa5A-Za-z]{2,12})(?:旅游|旅行|出差|玩|走走|逛逛)?")
        match = pattern.search(text)
        if match:
            candidate = re.sub(r"(旅游|旅行|出差|玩|游|走走|逛逛)$", "", match.group(1))
            return candidate.strip() or None
        suffix_match = re.search(r"([\u4e00-\u9fa5]{2,10})(?:市|州|县|区)", text)
        if suffix_match:
            return suffix_match.group(1)
        return None

    def _extract_daily_budget(self, text: str) -> Optional[float]:
        patterns = [
            r"(?:每天|日均|每日|人均每天|一天)(?:预算)?(?:不超过|控制在|约|在)?\s*(\d{2,5})\s*元",
            r"(?:预算)(?:不超过|控制在|约|在)?\s*(\d{2,5})\s*元(?:/天|每天)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return float(match.group(1))
        return None

    def _extract_travel_preferences(self, text: str) -> List[str]:
        keyword_map = {
            "亲子": ["亲子", "孩子", "儿童", "宝宝", "小朋友"],
            "老人同行": ["老人", "长辈", "父母", "爷爷", "奶奶"],
            "少走路": ["少走路", "不想太累", "轻松", "慢节奏", "休闲"],
            "高强度": ["特种兵", "暴走", "高强度", "赶景点"],
            "美食": ["美食", "小吃", "探店", "餐厅", "火锅", "甜品", "咖啡"],
            "购物": ["购物", "逛街", "商场", "奥莱", "买东西"],
            "拍照打卡": ["拍照", "打卡", "摄影", "出片", "网红"],
            "夜生活": ["夜生活", "夜景", "夜游", "酒吧", "livehouse"],
            "博物馆": ["博物馆", "展览", "美术馆", "人文"],
            "自然风景": ["自然", "山", "湖", "公园", "海边", "风景"],
            "历史文化": ["古镇", "古城", "历史", "文化", "寺庙", "园林"],
            "无障碍": ["无障碍", "轮椅", "婴儿车"],
        }
        result: List[str] = []
        for label, tokens in keyword_map.items():
            if any(token in text for token in tokens):
                result.append(label)
        return result

    def _extract_must_visit_pois(self, text: str) -> List[str]:
        poi_names: List[str] = []
        patterns = [
            r"(?:必去|必须去|一定要去|想去|一定打卡)([^。；;\n]+)",
            r"(?:包含|安排上)([^。；;\n]+)",
        ]
        stop_words = {"一下", "那里", "那边", "景点", "地方"}
        for pattern in patterns:
            for raw_segment in re.findall(pattern, text):
                segment = raw_segment
                for token in ["，", ",", "和", "及", "还有", "再去", "顺便"]:
                    segment = segment.replace(token, "、")
                for candidate in segment.split("、"):
                    cleaned = candidate.strip(" ：:。；;，,")
                    if len(cleaned) < 2 or cleaned in stop_words:
                        continue
                    if any(prefix in cleaned for prefix in ["预算", "行程", "酒店", "住宿"]):
                        continue
                    poi_names.append(cleaned)
        deduped: List[str] = []
        for poi in poi_names:
            if poi not in deduped:
                deduped.append(poi)
        return deduped[:8]
