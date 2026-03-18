"""Tests for AI client helper methods and mocked API calls."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from app.services.user.ai_client import DeepSeekClient, QwenVLClient


class TestExtractJsonObject:
    def test_simple_json(self):
        assert DeepSeekClient._extract_json_object('{"a": 1}') == '{"a": 1}'

    def test_json_with_prefix(self):
        result = DeepSeekClient._extract_json_object('Here is the result: {"key": "value"}')
        assert result == '{"key": "value"}'

    def test_nested_json(self):
        text = '{"outer": {"inner": "val"}}'
        assert DeepSeekClient._extract_json_object(text) == text

    def test_no_json(self):
        assert DeepSeekClient._extract_json_object("no json here") is None

    def test_empty(self):
        assert DeepSeekClient._extract_json_object("") is None

    def test_none(self):
        assert DeepSeekClient._extract_json_object(None) is None

    def test_json_with_string_containing_braces(self):
        text = '{"msg": "hello {world}"}'
        result = DeepSeekClient._extract_json_object(text)
        assert result is not None
        parsed = json.loads(result)
        assert parsed["msg"] == "hello {world}"

    def test_json_with_escaped_quotes(self):
        text = '{"msg": "say \\"hi\\""}'
        result = DeepSeekClient._extract_json_object(text)
        assert result is not None

    def test_incomplete_json(self):
        result = DeepSeekClient._extract_json_object('{"key": "val"')
        assert result is None

    def test_json_with_markdown(self):
        text = '```json\n{"dishes": []}\n```'
        result = DeepSeekClient._extract_json_object(text)
        assert result == '{"dishes": []}'


@pytest.mark.asyncio
class TestDeepSeekChatCompletion:
    async def test_no_api_key_raises(self):
        client = DeepSeekClient(api_key="", api_base="http://test")
        with pytest.raises(ValueError):
            await client.chat_completion([{"role": "user", "content": "hi"}])

    @patch("app.services.user.ai_client.httpx.AsyncClient")
    async def test_successful_chat(self, MockClient):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "回复内容"}}]
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = AsyncMock()
        mock_client_instance.post = AsyncMock(return_value=mock_response)
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=False)
        MockClient.return_value = mock_client_instance

        client = DeepSeekClient(api_key="test-key", api_base="http://test")
        result = await client.chat_completion([{"role": "user", "content": "hi"}])
        assert result == "回复内容"

    @patch("app.services.user.ai_client.httpx.AsyncClient")
    async def test_chat_with_response_format(self, MockClient):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": '{"data": 1}'}}]
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = AsyncMock()
        mock_client_instance.post = AsyncMock(return_value=mock_response)
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=False)
        MockClient.return_value = mock_client_instance

        client = DeepSeekClient(api_key="key", api_base="http://test")
        result = await client.chat_completion(
            [{"role": "user", "content": "hi"}],
            response_format={"type": "json_object"},
        )
        assert result == '{"data": 1}'


@pytest.mark.asyncio
class TestDeepSeekChatCompletionWithTools:
    async def test_no_api_key_raises(self):
        client = DeepSeekClient(api_key="", api_base="http://test")
        with pytest.raises(ValueError):
            await client.chat_completion_with_tools(
                messages=[{"role": "user", "content": "hi"}],
                tools=[],
            )

    @patch("app.services.user.ai_client.httpx.AsyncClient")
    async def test_successful_tool_call(self, MockClient):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "function": {"name": "weather", "arguments": '{"city": "北京"}'},
                            }
                        ],
                    }
                }
            ]
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = AsyncMock()
        mock_client_instance.post = AsyncMock(return_value=mock_response)
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=False)
        MockClient.return_value = mock_client_instance

        client = DeepSeekClient(api_key="key", api_base="http://test")
        result = await client.chat_completion_with_tools(
            messages=[{"role": "user", "content": "weather?"}],
            tools=[{"type": "function", "function": {"name": "weather"}}],
        )
        assert "tool_calls" in result


@pytest.mark.asyncio
class TestDeepSeekAnalyzeDishes:
    @patch("app.services.user.ai_client.httpx.AsyncClient")
    async def test_analyze_dishes_success(self, MockClient):
        dish_result = {"dishes": [{"name": "鱼香肉丝", "calories": 300}]}
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": json.dumps(dish_result)}}]
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = AsyncMock()
        mock_client_instance.post = AsyncMock(return_value=mock_response)
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=False)
        MockClient.return_value = mock_client_instance

        client = DeepSeekClient(api_key="key", api_base="http://test")
        result = await client.analyze_dishes(["鱼香肉丝"], user_allergies=["花生"])
        assert "dishes" in result

    @patch("app.services.user.ai_client.httpx.AsyncClient")
    async def test_analyze_dishes_invalid_json_fallback(self, MockClient):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": 'some text {"dishes": []} more text'}}]
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = AsyncMock()
        mock_client_instance.post = AsyncMock(return_value=mock_response)
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=False)
        MockClient.return_value = mock_client_instance

        client = DeepSeekClient(api_key="key", api_base="http://test")
        result = await client.analyze_dishes(["菜品"])
        assert "dishes" in result

    @patch("app.services.user.ai_client.httpx.AsyncClient")
    async def test_analyze_dishes_map_empty(self, MockClient):
        client = DeepSeekClient(api_key="key", api_base="http://test")
        result = await client.analyze_dishes_map([])
        assert result == {}

    @patch("app.services.user.ai_client.httpx.AsyncClient")
    async def test_analyze_dishes_map_success(self, MockClient):
        map_result = {"宫保鸡丁": {"ingredients": ["鸡肉"], "allergens": [], "calories": 320, "tags": []}}
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": json.dumps(map_result)}}]
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = AsyncMock()
        mock_client_instance.post = AsyncMock(return_value=mock_response)
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=False)
        MockClient.return_value = mock_client_instance

        client = DeepSeekClient(api_key="key", api_base="http://test")
        result = await client.analyze_dishes_map(["宫保鸡丁"], user_allergies=["花生"])
        assert "宫保鸡丁" in result


@pytest.mark.asyncio
class TestDeepSeekFromUserConfig:
    async def test_from_user_config_no_config(self, test_db, test_user):
        client = await DeepSeekClient.from_user_config(test_user.id, test_db)
        assert isinstance(client, DeepSeekClient)

    async def test_from_user_config_nonexistent_user(self, test_db):
        client = await DeepSeekClient.from_user_config(99999, test_db)
        assert isinstance(client, DeepSeekClient)


@pytest.mark.asyncio
class TestQwenRecognizeImage:
    @patch("app.services.user.ai_client.httpx.AsyncClient")
    async def test_recognize_success(self, MockClient):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "output": {
                "choices": [
                    {"message": {"content": [{"text": "菜单识别结果"}]}}
                ]
            }
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = AsyncMock()
        mock_client_instance.post = AsyncMock(return_value=mock_response)
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=False)
        MockClient.return_value = mock_client_instance

        client = QwenVLClient()
        client.api_key = "test-key"
        client.api_base = "http://test"
        result = await client.recognize_image("base64data", "请识别菜单")
        assert result == "菜单识别结果"

    @patch("app.services.user.ai_client.httpx.AsyncClient")
    async def test_recognize_string_content(self, MockClient):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "output": {
                "choices": [
                    {"message": {"content": "直接字符串结果"}}
                ]
            }
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = AsyncMock()
        mock_client_instance.post = AsyncMock(return_value=mock_response)
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=False)
        MockClient.return_value = mock_client_instance

        client = QwenVLClient()
        client.api_key = "test-key"
        client.api_base = "http://test"
        result = await client.recognize_image("base64data", "prompt")
        assert result == "直接字符串结果"
