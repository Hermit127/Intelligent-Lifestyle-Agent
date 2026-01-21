from __future__ import annotations

from flask import Blueprint, jsonify, request

from Tools.speech_to_text import get_stt_client


def create_speech_to_text_blueprint() -> Blueprint:
    """
    创建一个 Flask Blueprint，用于提供语音转文字 HTTP 接口。

    - 路由：POST /speech-to-text   （在宿主应用中通过 url_prefix 决定完整路径）
    - 请求：multipart/form-data，字段名为 "file"，可选 "language"
    - 响应：{"text": "...", "provider": "xunfei", "raw": {...}}
    """

    bp = Blueprint("tools_speech_to_text", __name__)

    @bp.post("/speech-to-text")
    def speech_to_text():
        if "file" not in request.files:
            return jsonify({"error": "BadRequest", "message": "缺少音频文件字段 file"}), 400

        f = request.files["file"]
        audio_bytes = f.read()
        if not audio_bytes:
            return jsonify({"error": "BadRequest", "message": "音频文件为空"}), 400

        client = get_stt_client()
        result = client.transcribe(audio_bytes)

        return jsonify(
            {
                "text": result.text,
                "provider": result.provider,
                "raw": result.raw,
            }
        )

    return bp

