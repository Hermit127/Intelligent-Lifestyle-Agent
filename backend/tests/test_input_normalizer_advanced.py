"""Advanced tests for InputNormalizer: voice, image, and audio paths."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.constants.modes import UnifiedMode
from app.services.multimodal.input_normalizer import InputNormalizer


def _make_normalizer():
    normalizer = InputNormalizer.__new__(InputNormalizer)
    normalizer.qwen_client = MagicMock()
    return normalizer


@pytest.mark.asyncio
class TestNormalizeVoice:
    async def test_with_transcript(self):
        normalizer = _make_normalizer()
        result = await normalizer.normalize_voice(
            user_id=1,
            payload={"transcript": "推荐一家川菜馆"},
            domain_hint="dining",
            mode=UnifiedMode.STANDARD,
        )
        assert result.primary_modality == "voice"
        assert result.semantic_text == "推荐一家川菜馆"
        assert "voice" in result.modalities

    async def test_with_text_field(self):
        normalizer = _make_normalizer()
        result = await normalizer.normalize_voice(
            user_id=1,
            payload={"text": "北京三日游"},
            domain_hint="travel",
            mode=UnifiedMode.STANDARD,
        )
        assert result.semantic_text == "北京三日游"

    @patch.object(InputNormalizer, "_transcribe_audio", new_callable=AsyncMock)
    async def test_with_audio_bytes(self, mock_transcribe):
        mock_transcribe.return_value = "语音识别结果"
        normalizer = _make_normalizer()
        result = await normalizer.normalize_voice(
            user_id=1,
            payload={"audio_bytes": b"fake_audio"},
            domain_hint=None,
            mode=UnifiedMode.STANDARD,
        )
        assert result.semantic_text == "语音识别结果"
        mock_transcribe.assert_awaited_once()


@pytest.mark.asyncio
class TestNormalizeImage:
    async def test_with_pre_recognized_text(self):
        normalizer = _make_normalizer()
        result = await normalizer.normalize_image(
            user_id=1,
            payload={"image_base64": "fake", "semantic_text": "菜单：宫保鸡丁"},
            domain_hint="dining",
            mode=UnifiedMode.STANDARD,
        )
        assert result.primary_modality == "image"
        assert "菜单" in result.semantic_text

    async def test_with_qwen_recognition(self):
        normalizer = _make_normalizer()
        normalizer.qwen_client.recognize_image = AsyncMock(return_value="识别：番茄炒蛋")
        result = await normalizer.normalize_image(
            user_id=1,
            payload={"image_base64": "fake"},
            domain_hint="dining",
            mode=UnifiedMode.STANDARD,
        )
        assert "番茄炒蛋" in result.semantic_text

    async def test_qwen_exception_fallback(self):
        normalizer = _make_normalizer()
        normalizer.qwen_client.recognize_image = AsyncMock(side_effect=Exception("API error"))
        result = await normalizer.normalize_image(
            user_id=1,
            payload={"image_base64": "fake"},
            domain_hint=None,
            mode=UnifiedMode.STANDARD,
        )
        assert "不可用" in result.semantic_text


class TestImagePrompt:
    def test_dining_domain(self):
        normalizer = _make_normalizer()
        prompt = normalizer._image_prompt("dining")
        assert "菜单" in prompt

    def test_generic_domain(self):
        normalizer = _make_normalizer()
        prompt = normalizer._image_prompt("travel")
        assert "识别" in prompt

    def test_none_domain(self):
        normalizer = _make_normalizer()
        prompt = normalizer._image_prompt(None)
        assert "识别" in prompt


@pytest.mark.asyncio
class TestTranscribeAudio:
    @patch.object(InputNormalizer, "_get_stt_client")
    @patch("app.services.multimodal.input_normalizer.to_pcm16_16k_mono")
    async def test_success(self, mock_pcm, mock_stt):
        mock_pcm.return_value = b"pcm_data"
        mock_client = MagicMock()
        mock_client.transcribe = MagicMock(return_value=MagicMock(text="你好"))
        mock_stt.return_value = mock_client

        normalizer = _make_normalizer()
        result = await normalizer._transcribe_audio(audio_bytes=b"audio", filename="test.m4a")
        assert result == "你好"

    @patch.object(InputNormalizer, "_get_stt_client")
    async def test_exception_returns_empty(self, mock_stt):
        mock_stt.side_effect = Exception("STT unavailable")
        normalizer = _make_normalizer()
        result = await normalizer._transcribe_audio(audio_bytes=b"audio", filename="test.m4a")
        assert result == ""
