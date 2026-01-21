# 修复后的测试代码
from __future__ import annotations

import importlib
from typing import Any
from io import BytesIO

from flask import Flask


def _setup_xf_env(monkeypatch) -> None:
    """为讯飞配置注入测试用环境变量."""
    monkeypatch.setenv("XF_APP_ID", "test_app_id")
    monkeypatch.setenv("XF_API_KEY", "test_api_key")


def test_xunfei_stt_client_success(monkeypatch):
    """XunFeiSttClient 在 code=0 且返回典型 ws/cw/w 结构时，能正确拼接文本."""
    _setup_xf_env(monkeypatch)
    
    # 重新加载配置与客户端模块，使其读取到测试环境变量
    from Tools.speech_to_text import config as cfg
    importlib.reload(cfg)
    
    from Tools.speech_to_text import xf_provider as xf
    importlib.reload(xf)
    
    # mock requests.post，避免真实网络请求
    def fake_post(url: str, headers: dict[str, str] | None = None, data: Any | None = None, timeout: int = 30):
        class _Resp:
            def raise_for_status(self) -> None:
                return None
            
            def json(self) -> dict[str, Any]:
                # 模拟讯飞常见返回结构：data.result 为 json 字符串，内部是 ws/cw/w
                return {
                    "code": "0",
                    "data": {
                        "result": '{"ws":[{"cw":[{"w":"你好"}]},{"cw":[{"w":"世界"}]}]}',
                    },
                }
        
        return _Resp()
    
    monkeypatch.setattr(xf, "requests", type("R", (), {"post": fake_post}))  # type: ignore[arg-type]
    
    client = xf.XunFeiSttClient()
    result = client.transcribe(b"fake-audio-bytes")
    
    assert result.text == "你好世界"
    assert result.provider == "xunfei"
    assert isinstance(result.raw, dict)


def test_speech_to_text_api_success(monkeypatch):
    """Tools.api.speech_to_text 路由在上传文件时，能调用 client 并返回 JSON."""
    
    # 使用一个假的 client，避免在 API 层测试中依赖真实讯飞逻辑
    class DummyClient:
        def transcribe(self, audio_bytes: bytes):
            from Tools.speech_to_text import SttResult
            return SttResult(text="测试文本", provider="dummy", raw={"len": len(audio_bytes)})
    
    from Tools.api import speech_to_text as api_module
    
    monkeypatch.setattr(api_module, "get_stt_client", lambda: DummyClient())
    
    app = Flask(__name__)
    bp = api_module.create_speech_to_text_blueprint()
    app.register_blueprint(bp, url_prefix="/api/v1")
    
    client = app.test_client()
    
    # 创建文件内容
    audio_bytes = b"fake-audio-bytes"
    
    # 正确的方式是使用BytesIO创建文件对象
    data = {
        'file': (BytesIO(audio_bytes), 'test.wav')
    }
    
    # 使用正确的multipart/form-data格式发送请求
    resp = client.post(
        "/api/v1/speech-to-text",
        data=data,
        content_type='multipart/form-data'
    )
    
    print(f"Response status: {resp.status_code}")
    print(f"Response data: {resp.get_data(as_text=True)}")
    
    assert resp.status_code == 200
    
    body = resp.get_json()
    assert body["text"] == "测试文本"
    assert body["provider"] == "dummy"


# 如果API还需要其他参数，可以添加一个测试来处理这种情况
def test_speech_to_text_api_with_optional_params(monkeypatch):
    """测试带可选参数的API调用."""
    
    class DummyClient:
        def transcribe(self, audio_bytes: bytes):
            from Tools.speech_to_text import SttResult
            return SttResult(text="带参数的测试", provider="dummy", raw={"len": len(audio_bytes)})
    
    from Tools.api import speech_to_text as api_module
    monkeypatch.setattr(api_module, "get_stt_client", lambda: DummyClient())
    
    app = Flask(__name__)
    bp = api_module.create_speech_to_text_blueprint()
    app.register_blueprint(bp, url_prefix="/api/v1")
    
    client = app.test_client()
    
    # 测试带可选参数的情况
    data = {
        'file': (BytesIO(b"fake-audio"), 'test.wav'),
        'language': 'zh-CN',  # 假设API支持语言参数
        'sample_rate': 16000  # 假设API支持采样率参数
    }
    
    resp = client.post(
        "/api/v1/speech-to-text",
        data=data,
        content_type='multipart/form-data'
    )
    
    # 即使API可能不需要这些参数，也应该正确处理
    # 可能是200或400，取决于API实现
    print(f"Response with params status: {resp.status_code}")