from __future__ import annotations

import base64
import hashlib
import json
import time
from typing import Any

import requests

from .base import SpeechToTextClient, SttResult
from .config import xf_settings


class XunFeiSttClient(SpeechToTextClient):
    """
    科大讯飞 WebAPI 语音听写（短语音）客户端。

    注意：
      - 这里按官方 WebAPI v1 /iat 的典型用法实现，具体字段以你控制台文档为准。
      - 建议音频使用 16k 采样、16bit、单声道 PCM（raw）或 wav。
    """

    IAT_URL = "http://api.xfyun.cn/v1/service/v1/iat"

    def __init__(self) -> None:
        self._app_id = xf_settings.app_id
        self._api_key = xf_settings.api_key
        self._engine_type = xf_settings.engine_type
        self._aue = xf_settings.aue

    def _build_headers(self) -> dict[str, str]:
        # 按照讯飞 WebAPI 协议构造 X-CurTime / X-Param / X-CheckSum 等头
        cur_time = str(int(time.time()))
        param_obj = {
            "engine_type": self._engine_type,
            "aue": self._aue,
        }
        param_json = json.dumps(param_obj, separators=(",", ":"))
        param_base64 = base64.b64encode(param_json.encode("utf-8")).decode("utf-8")

        m = hashlib.md5()
        m.update((self._api_key + cur_time + param_base64).encode("utf-8"))
        checksum = m.hexdigest()

        return {
            "X-Appid": self._app_id,
            "X-CurTime": cur_time,
            "X-Param": param_base64,
            "X-CheckSum": checksum,
            "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
        }

    def transcribe(self, audio_bytes: bytes) -> SttResult:
        # 音频按 WebAPI 要求 base64 后放入 audio 字段
        audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
        data = {"audio": audio_b64}

        headers = self._build_headers()
        resp = requests.post(self.IAT_URL, headers=headers, data=data, timeout=30)
        resp.raise_for_status()

        payload: dict[str, Any] = resp.json()
        code = str(payload.get("code"))
        if code != "0":
            # 讯飞一般 code != 0 表示失败，desc 为错误说明
            raise RuntimeError(f"XunFei STT error: code={code}, desc={payload.get('desc')}")

        # 不同套餐/版本 data 结构可能不同，这里做一个保守的提取：
        data_field = payload.get("data")
        text = ""
        if isinstance(data_field, dict) and "result" in data_field:
            # 有的版本会返回 json 字符串，需要再解析一次
            result = data_field["result"]
            if isinstance(result, str):
                try:
                    result_obj = json.loads(result)
                except json.JSONDecodeError:
                    text = result
                else:
                    # 典型结构：ws -> cw -> w
                    words: list[str] = []
                    for ws in result_obj.get("ws", []):
                        for cw in ws.get("cw", []):
                            w = cw.get("w")
                            if w:
                                words.append(w)
                    text = "".join(words)
            elif isinstance(result, dict):
                words = []
                for ws in result.get("ws", []):
                    for cw in ws.get("cw", []):
                        w = cw.get("w")
                        if w:
                            words.append(w)
                text = "".join(words)
        elif isinstance(data_field, str):
            text = data_field

        return SttResult(text=text, provider="xunfei", raw=payload)


def get_default_client() -> SpeechToTextClient:
    """对外暴露的默认客户端工厂，方便在业务层统一调用。"""

    return XunFeiSttClient()

