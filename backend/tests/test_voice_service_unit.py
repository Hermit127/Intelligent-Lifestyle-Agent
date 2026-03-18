"""Unit tests for voice service and AI client helpers."""

import base64
import io
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.voice.service import process
from app.services.user.ai_client import QwenVLClient, DeepSeekClient


# ── Voice service ──────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestVoiceProcess:
    async def test_empty_text(self):
        db = MagicMock()
        result = await process(user_id=1, text="", db=db)
        assert result["success"] is False
        assert result["intent"] == "unknown"
        assert result["message"] == "请说出您的需求"

    async def test_none_text(self):
        db = MagicMock()
        result = await process(user_id=1, text=None, db=db)
        assert result["success"] is False

    @patch("app.services.voice.service.TaskOrchestrator")
    async def test_delegates_to_orchestrator(self, MockOrch):
        mock_instance = AsyncMock()
        mock_instance.execute = AsyncMock(return_value={
            "success": True,
            "intent": "navigate_dining",
            "route": "/dining",
            "route_params": {},
            "data": {"test": True},
            "message": "已完成",
        })
        MockOrch.return_value = mock_instance
        db = MagicMock()
        result = await process(user_id=1, text="打开餐饮", db=db)
        assert result["success"] is True
        assert result["intent"] == "navigate_dining"


# ── QwenVLClient ───────────────────────────────────────────────────────

class TestQwenVLClient:
    def test_compress_empty(self):
        client = QwenVLClient()
        assert client._compress_image_base64("") == ""
        assert client._compress_image_base64(None) == ""

    def test_compress_invalid_base64(self):
        client = QwenVLClient()
        result = client._compress_image_base64("not-valid-base64!!!")
        assert result == "not-valid-base64!!!"

    def test_compress_valid_image(self):
        from PIL import Image
        img = Image.new("RGB", (2048, 2048), color="red")
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        raw_b64 = base64.b64encode(buf.getvalue()).decode()

        client = QwenVLClient()
        compressed = client._compress_image_base64(raw_b64, max_side=512)
        assert len(compressed) < len(raw_b64)

    def test_compress_with_data_url_prefix(self):
        from PIL import Image
        img = Image.new("RGB", (100, 100), color="blue")
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        raw_b64 = base64.b64encode(buf.getvalue()).decode()
        data_url = f"data:image/jpeg;base64,{raw_b64}"

        client = QwenVLClient()
        result = client._compress_image_base64(data_url)
        assert result.startswith("data:image/jpeg;base64,")

    def test_compress_rgba_image(self):
        from PIL import Image
        img = Image.new("RGBA", (200, 200), color=(255, 0, 0, 128))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        raw_b64 = base64.b64encode(buf.getvalue()).decode()

        client = QwenVLClient()
        result = client._compress_image_base64(raw_b64)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_compress_grayscale_image(self):
        from PIL import Image
        img = Image.new("L", (200, 200), color=128)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        raw_b64 = base64.b64encode(buf.getvalue()).decode()

        client = QwenVLClient()
        result = client._compress_image_base64(raw_b64)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_recognize_image_no_api_key(self):
        client = QwenVLClient()
        client.api_key = ""
        with pytest.raises(ValueError, match="QWEN_API_KEY"):
            await client.recognize_image("abc", "prompt")


# ── DeepSeekClient ─────────────────────────────────────────────────────

class TestDeepSeekClient:
    @patch("app.services.user.ai_client.settings")
    def test_init_uses_settings(self, mock_settings):
        mock_settings.DEEPSEEK_API_KEY = "test-key"
        mock_settings.DEEPSEEK_API_BASE = "http://test"
        mock_settings.DEEPSEEK_MODEL = "test-model"
        mock_settings.QWEN_API_KEY = ""
        mock_settings.QWEN_API_BASE = ""
        client = DeepSeekClient()
        assert client.api_key == "test-key"
        assert client.api_base == "http://test"

    @patch("app.services.user.ai_client.settings")
    def test_init_custom_params(self, mock_settings):
        mock_settings.DEEPSEEK_API_KEY = "default"
        mock_settings.DEEPSEEK_API_BASE = "http://default"
        mock_settings.DEEPSEEK_MODEL = "default"
        mock_settings.QWEN_API_KEY = ""
        mock_settings.QWEN_API_BASE = ""
        client = DeepSeekClient(
            api_key="custom-key",
            api_base="http://custom",
            model="custom-model",
        )
        assert client.api_key == "custom-key"
        assert client.api_base == "http://custom"
        assert client.model == "custom-model"
