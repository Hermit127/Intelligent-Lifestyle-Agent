"""Unit tests for InputNormalizer and multimodal processing."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.constants.modes import UnifiedMode
from app.services.multimodal.input_normalizer import InputNormalizer


class TestNormalizeText:
    def test_basic_text(self):
        normalizer = InputNormalizer()
        packet = normalizer.normalize_text(
            user_id=1,
            payload={"text": "我想去旅游"},
            domain_hint="travel",
            mode=UnifiedMode.STANDARD,
        )
        assert packet.user_id == 1
        assert packet.primary_modality == "text"
        assert packet.semantic_text == "我想去旅游"
        assert packet.domain_hint == "travel"
        assert packet.mode == UnifiedMode.STANDARD
        assert len(packet.evidence) == 1
        assert packet.evidence[0].source_type == "user_input"

    def test_empty_text(self):
        normalizer = InputNormalizer()
        packet = normalizer.normalize_text(
            user_id=2,
            payload={"text": ""},
            domain_hint=None,
            mode=UnifiedMode.STANDARD,
        )
        assert packet.semantic_text == ""
        assert len(packet.evidence) == 0

    def test_voice_input_key(self):
        normalizer = InputNormalizer()
        packet = normalizer.normalize_text(
            user_id=3,
            payload={"voice_input": "语音输入文本"},
            domain_hint=None,
            mode=UnifiedMode.EXPLORATORY,
        )
        assert packet.semantic_text == "语音输入文本"

    def test_text_input_key(self):
        normalizer = InputNormalizer()
        packet = normalizer.normalize_text(
            user_id=4,
            payload={"text_input": "文本输入"},
            domain_hint=None,
            mode=UnifiedMode.CONSERVATIVE,
        )
        assert packet.semantic_text == "文本输入"


class TestExtractEntities:
    def test_extract_days(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("3天的行程")
        assert entities.get("days") == 3

    def test_extract_days_with_日(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("5日游")
        assert entities.get("days") == 5

    def test_extract_mode_conservative(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("保守一点的路线")
        assert entities.get("mode") == "conservative"

    def test_extract_mode_cautious(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("稳妥的选择")
        assert entities.get("mode") == "conservative"

    def test_extract_mode_standard(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("标准方案")
        assert entities.get("mode") == "standard"

    def test_extract_mode_balanced(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("平衡安排")
        assert entities.get("mode") == "standard"

    def test_extract_mode_exploratory(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("探索新地方")
        assert entities.get("mode") == "exploratory"

    def test_extract_mode_adventurous(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("尝鲜美食")
        assert entities.get("mode") == "exploratory"

    def test_extract_domain_travel(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("帮我规划一个旅行行程")
        assert entities.get("domain_hint") == "travel"

    def test_extract_domain_dining(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("看看菜单上有什么菜品")
        assert entities.get("domain_hint") == "dining"

    def test_empty_text(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("")
        assert entities == {}

    def test_no_matches(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("你好")
        assert entities == {}

    def test_extract_destination_preferences_and_budget(self):
        normalizer = InputNormalizer()
        text = "下周去杭州玩3天，预算每天800元，想拍照打卡和逛街购物"
        entities = normalizer._extract_entities(text)
        assert entities.get("destination") == "杭州"
        assert entities.get("days") == 3
        assert entities.get("daily_budget_limit") == 800.0
        assert "拍照打卡" in entities.get("preferences", [])
        assert "购物" in entities.get("preferences", [])

    def test_extract_must_visit_pois(self):
        normalizer = InputNormalizer()
        entities = normalizer._extract_entities("去北京，必去故宫、天坛、国家博物馆")
        assert "故宫" in entities.get("must_visit_pois", [])
        assert "天坛" in entities.get("must_visit_pois", [])


class TestNormalizeTextPayloadMerge:
    def test_merge_entities_into_structured_payload(self):
        normalizer = InputNormalizer()
        packet = normalizer.normalize_text(
            user_id=10,
            payload={"text": "去苏州玩2天，预算每天500元，必去拙政园，喜欢拍照"},
            domain_hint="travel",
            mode=UnifiedMode.STANDARD,
        )
        assert packet.structured_payload.get("text_input")
        assert packet.structured_payload.get("destination") == "苏州"
        assert packet.structured_payload.get("days") == 2
        assert "拍照打卡" in (packet.structured_payload.get("preferences") or [])
        hard = ((packet.structured_payload.get("constraint_set") or {}).get("hard") or {})
        assert hard.get("daily_budget_limit") == 500.0
        assert "拙政园" in (hard.get("must_visit_pois") or [])


class TestImagePrompt:
    def test_dining_prompt(self):
        normalizer = InputNormalizer()
        prompt = normalizer._image_prompt("dining")
        assert "菜单" in prompt

    def test_generic_prompt(self):
        normalizer = InputNormalizer()
        prompt = normalizer._image_prompt("travel")
        assert "识别图片" in prompt

    def test_none_prompt(self):
        normalizer = InputNormalizer()
        prompt = normalizer._image_prompt(None)
        assert "识别图片" in prompt


@pytest.mark.asyncio
class TestNormalizeVoice:
    async def test_voice_with_transcript(self):
        normalizer = InputNormalizer()
        packet = await normalizer.normalize_voice(
            user_id=1,
            payload={"transcript": "我想吃饭"},
            domain_hint="dining",
            mode=UnifiedMode.STANDARD,
        )
        assert packet.primary_modality == "voice"
        assert "voice" in packet.modalities
        assert packet.semantic_text == "我想吃饭"
        assert any(e.source_type == "transcript" for e in packet.evidence)

    async def test_voice_with_text_key(self):
        normalizer = InputNormalizer()
        packet = await normalizer.normalize_voice(
            user_id=2,
            payload={"text": "打开健康"},
            domain_hint=None,
            mode=UnifiedMode.STANDARD,
        )
        assert packet.semantic_text == "打开健康"

    async def test_voice_empty(self):
        normalizer = InputNormalizer()
        packet = await normalizer.normalize_voice(
            user_id=3,
            payload={},
            domain_hint=None,
            mode=UnifiedMode.STANDARD,
        )
        assert packet.semantic_text == ""


@pytest.mark.asyncio
class TestNormalizeImage:
    async def test_image_with_semantic_text(self):
        normalizer = InputNormalizer()
        packet = await normalizer.normalize_image(
            user_id=1,
            payload={"image_base64": "abc", "semantic_text": "菜品信息"},
            domain_hint="dining",
            mode=UnifiedMode.STANDARD,
        )
        assert packet.primary_modality == "image"
        assert packet.semantic_text == "菜品信息"
        assert "image" in packet.modalities

    @patch.object(InputNormalizer, "__init__", lambda self: None)
    async def test_image_recognition_fallback_on_error(self):
        normalizer = InputNormalizer()
        normalizer.qwen_client = MagicMock()
        normalizer.qwen_client.recognize_image = AsyncMock(side_effect=RuntimeError("API fail"))
        packet = await normalizer.normalize_image(
            user_id=2,
            payload={"image_base64": "abc123"},
            domain_hint="dining",
            mode=UnifiedMode.STANDARD,
        )
        assert "不可用" in packet.semantic_text


@pytest.mark.asyncio
class TestNormalizeDispatch:
    async def test_dispatch_text(self):
        normalizer = InputNormalizer()
        packet = await normalizer.normalize(
            user_id=1,
            payload={"text": "你好"},
            primary_modality="text",
        )
        assert packet.primary_modality == "text"

    async def test_dispatch_voice(self):
        normalizer = InputNormalizer()
        packet = await normalizer.normalize(
            user_id=1,
            payload={"transcript": "你好"},
            primary_modality="voice",
        )
        assert packet.primary_modality == "voice"

    @patch.object(InputNormalizer, "__init__", lambda self: None)
    async def test_dispatch_image(self):
        normalizer = InputNormalizer()
        normalizer.qwen_client = MagicMock()
        normalizer.qwen_client.recognize_image = AsyncMock(return_value="test result")
        packet = await normalizer.normalize(
            user_id=1,
            payload={"image_base64": "aaa", "semantic_text": "已有结果"},
            primary_modality="image",
        )
        assert packet.primary_modality == "image"
