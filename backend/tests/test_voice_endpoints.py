"""
Voice endpoints API tests.
Covers: POST /voice/stt (various error paths and success),
        POST /voice/assistant.
"""
import io
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from app.models.user import User


# ---------------------------------------------------------------------------
# POST /voice/stt
# ---------------------------------------------------------------------------
class TestSpeechToText:
    @pytest.mark.asyncio
    async def test_missing_file(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        resp = await client.post(
            "/api/v1/voice/stt",
            files={"file": ("", b"", "audio/wav")},
            headers=auth_headers,
        )
        assert resp.status_code in (400, 422)

    @pytest.mark.asyncio
    async def test_empty_file(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        resp = await client.post(
            "/api/v1/voice/stt",
            files={"file": ("test.wav", io.BytesIO(b""), "audio/wav")},
            headers=auth_headers,
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_success(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        mock_result = MagicMock()
        mock_result.text = "你好世界"
        mock_result.provider = "xunfei"

        mock_client = MagicMock()
        mock_client.transcribe.return_value = mock_result

        with patch(
            "app.api.v1.endpoints.voice._get_stt_client",
            return_value=mock_client,
        ), patch(
            "app.api.v1.endpoints.voice.to_pcm16_16k_mono",
            return_value=b"\x00" * 3200,
        ):
            resp = await client.post(
                "/api/v1/voice/stt",
                files={"file": ("test.wav", io.BytesIO(b"\x00" * 100), "audio/wav")},
                headers=auth_headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["text"] == "你好世界"
        assert data["provider"] == "xunfei"

    @pytest.mark.asyncio
    async def test_xunfei_10404_error(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        with patch(
            "app.api.v1.endpoints.voice._get_stt_client",
        ) as mock_get:
            mock_client = MagicMock()
            mock_client.transcribe.side_effect = RuntimeError("10404 no category route found")
            mock_get.return_value = mock_client

            with patch(
                "app.api.v1.endpoints.voice.to_pcm16_16k_mono",
                return_value=b"\x00" * 100,
            ):
                resp = await client.post(
                    "/api/v1/voice/stt",
                    files={"file": ("test.wav", io.BytesIO(b"\x00" * 100), "audio/wav")},
                    headers=auth_headers,
                )
        assert resp.status_code == 503
        assert "API配置错误" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_broken_pipe_error(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        with patch(
            "app.api.v1.endpoints.voice._get_stt_client",
        ) as mock_get:
            mock_client = MagicMock()
            mock_client.transcribe.side_effect = RuntimeError("Broken pipe")
            mock_get.return_value = mock_client

            with patch(
                "app.api.v1.endpoints.voice.to_pcm16_16k_mono",
                return_value=b"\x00" * 100,
            ):
                resp = await client.post(
                    "/api/v1/voice/stt",
                    files={"file": ("test.wav", io.BytesIO(b"\x00" * 100), "audio/wav")},
                    headers=auth_headers,
                )
        assert resp.status_code == 503
        assert "连接中断" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_generic_runtime_error(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        with patch(
            "app.api.v1.endpoints.voice._get_stt_client",
        ) as mock_get:
            mock_client = MagicMock()
            mock_client.transcribe.side_effect = RuntimeError("something else")
            mock_get.return_value = mock_client

            with patch(
                "app.api.v1.endpoints.voice.to_pcm16_16k_mono",
                return_value=b"\x00" * 100,
            ):
                resp = await client.post(
                    "/api/v1/voice/stt",
                    files={"file": ("test.wav", io.BytesIO(b"\x00" * 100), "audio/wav")},
                    headers=auth_headers,
                )
        assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_general_exception(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        with patch(
            "app.api.v1.endpoints.voice._get_stt_client",
        ) as mock_get:
            mock_client = MagicMock()
            mock_client.transcribe.side_effect = Exception("unexpected")
            mock_get.return_value = mock_client

            with patch(
                "app.api.v1.endpoints.voice.to_pcm16_16k_mono",
                return_value=b"\x00" * 100,
            ):
                resp = await client.post(
                    "/api/v1/voice/stt",
                    files={"file": ("test.wav", io.BytesIO(b"\x00" * 100), "audio/wav")},
                    headers=auth_headers,
                )
        assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/voice/stt",
            files={"file": ("test.wav", io.BytesIO(b"\x00"), "audio/wav")},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /voice/assistant
# ---------------------------------------------------------------------------
class TestVoiceAssistant:
    @pytest.mark.asyncio
    async def test_success(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        with patch(
            "app.services.voice.service.process",
            new_callable=AsyncMock,
            return_value={
                "success": True,
                "intent": "navigate_travel",
                "route": "/travel",
                "route_params": {},
                "data": None,
                "message": "好的，为您打开旅行规划",
            },
        ) as mock_proc:
            resp = await client.post(
                "/api/v1/voice/assistant",
                json={"text": "帮我规划一个苏州两日游"},
                headers=auth_headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["intent"] == "navigate_travel"

    @pytest.mark.asyncio
    async def test_empty_text(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        with patch(
            "app.services.voice.service.process",
            new_callable=AsyncMock,
            return_value={
                "success": False,
                "intent": "unknown",
                "route": "/home",
                "route_params": {},
                "data": None,
                "message": "请说出您的需求",
            },
        ):
            resp = await client.post(
                "/api/v1/voice/assistant",
                json={"text": ""},
                headers=auth_headers,
            )
        assert resp.status_code == 200
        assert resp.json()["intent"] == "unknown"

    @pytest.mark.asyncio
    async def test_unauthorized(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/voice/assistant",
            json={"text": "hello"},
        )
        assert resp.status_code == 401
