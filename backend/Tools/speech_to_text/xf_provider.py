from __future__ import annotations

import base64
import hashlib
import json
import time
import hmac
import datetime
from typing import Any
import threading
import queue

import websocket
import requests

from .base import SpeechToTextClient, SttResult
from .config import xf_settings


class XunFeiSttClient(SpeechToTextClient):
    """
    科大讯飞 WebSocket 语音听写（流式版）客户端。
    使用官方 WebSocket API：wss://iat.cn-huabei-1.xf-yun.com/v1
    """
    
    # WebSocket URL - 使用通用域名而非区域域名
    WS_URL = "wss://iat-api.xfyun.cn/v2/iat"
    
    def __init__(self) -> None:
        self._app_id = xf_settings.app_id
        self._api_key = xf_settings.api_key
        
        # 注意：根据文档，这里需要 API Secret，但我们只有 API Key
        # 假设 xf_settings 提供了 api_secret
        self._api_secret = getattr(xf_settings, 'api_secret', self._api_key)
        
        print(f"初始化讯飞 WebSocket 客户端: app_id={self._app_id[:8]}...")

    def _generate_auth_url(self) -> str:
        """生成带鉴权参数的 WebSocket URL - 使用V2 API"""
        # 获取当前时间（RFC1123格式，GMT时区）
        date = datetime.datetime.now(datetime.timezone.utc).strftime('%a, %d %b %Y %H:%M:%S GMT')
        
        # 主机名 - 使用通用域名
        host = "iat-api.xfyun.cn"
        
        # 构建签名原始字符串 - V2 API 使用 /v2/iat
        signature_origin = f"host: {host}\ndate: {date}\nGET /v2/iat HTTP/1.1"
        
        # 使用 HMAC-SHA256 计算签名
        signature_sha = hmac.new(
            self._api_secret.encode('utf-8'),
            signature_origin.encode('utf-8'),
            digestmod=hashlib.sha256
        ).digest()
        
        signature = base64.b64encode(signature_sha).decode('utf-8')
        
        # 构建 authorization 原始字符串
        authorization_origin = f'api_key="{self._api_key}", algorithm="hmac-sha256", headers="host date request-line", signature="{signature}"'
        
        # Base64 编码 authorization
        authorization = base64.b64encode(authorization_origin.encode('utf-8')).decode('utf-8')
        
        # URL 编码参数
        import urllib.parse
        auth_url = f"wss://iat-api.xfyun.cn/v2/iat?authorization={urllib.parse.quote(authorization)}&date={urllib.parse.quote(date)}&host={host}"
        
        print(f"生成鉴权URL: {auth_url[:100]}...")
        return auth_url

    def transcribe(self, audio_bytes: bytes) -> SttResult:
        """使用 WebSocket 进行语音转文字"""
        
        # 生成鉴权 URL
        auth_url = self._generate_auth_url()
        app_id = self._app_id
        
        # 用于存储结果的队列
        result_queue = queue.Queue()
        full_text = []
        is_final = False
        
        def on_message(ws, message):
            """收到消息时的回调函数"""
            nonlocal full_text, is_final
            
            try:
                data = json.loads(message)
                print(f"收到消息: {json.dumps(data, indent=2, ensure_ascii=False)}")
                
                # 检查状态码 - 讯飞可能返回 header.code 或直接 code
                header = data.get("header", {})
                code = header.get("code") if header else data.get("code")
                
                if code is not None and code != 0:
                    error_msg = header.get("message") if header else data.get("message", "未知错误")
                    result_queue.put(("error", f"讯飞错误: code={code}, message={error_msg}"))
                    ws.close()
                    return
                
                # 解析结果
                data_field = data.get("data", {})
                status = data_field.get("status", 0)
                
                if "result" in data_field:
                    result_data = data_field["result"]
                    
                    if isinstance(result_data, dict):
                        # 解析结构化结果
                        words = []
                        for ws_item in result_data.get("ws", []):
                            for cw in ws_item.get("cw", []):
                                w = cw.get("w", "")
                                if w:
                                    words.append(w)
                        text = "".join(words)
                        
                        if text:
                            full_text.append(text)
                            print(f"识别到文本: {text}")
                    
                    elif isinstance(result_data, str):
                        text = result_data
                        if text:
                            full_text.append(text)
                            print(f"识别到文本: {text}")
                
                # 检查是否结束
                if status == 2:
                    is_final = True
                    result_queue.put(("success", "".join(full_text)))
                    ws.close()
                    
            except Exception as e:
                result_queue.put(("error", f"解析消息失败: {e}"))
                ws.close()

        def on_error(ws, error):
            """发生错误时的回调函数"""
            print(f"WebSocket 错误: {error}")
            result_queue.put(("error", f"WebSocket 错误: {error}"))

        def on_close(ws, close_status_code, close_msg):
            """连接关闭时的回调函数"""
            print(f"WebSocket 连接关闭: code={close_status_code}, msg={close_msg}")
            if not is_final and result_queue.qsize() == 0:
                # 如果还没收到最终结果，且队列为空，说明连接意外关闭
                result_queue.put(("error", "连接意外关闭"))

        def on_open(ws):
            """连接打开时的回调函数"""
            print("WebSocket 连接已打开，准备发送音频数据...")
            
            try:
                # 发送开始帧 - 调整VAD参数以识别完整音频
                start_frame = {
                    "common": {
                        "app_id": app_id
                    },
                    "business": {
                        "language": "zh_cn",
                        "domain": "iat",
                        "accent": "mandarin",
                        "vad_eos": 10000,  # VAD尾点检测时间，设置为10秒（最大值）
                        "dwa": "wpgs"  # 动态修正
                    },
                    "data": {
                        "status": 0,  # 0:开始
                        "format": "audio/L16;rate=16000",
                        "encoding": "raw",
                        "audio": ""
                    }
                }
        
                ws.send(json.dumps(start_frame))
                print("已发送开始帧")
                
                # 分片发送音频数据（每1280字节一个分片）
                chunk_size = 1280  # 40ms的数据（16000*2*0.04=1280）
                total_chunks = (len(audio_bytes) + chunk_size - 1) // chunk_size
                print(f"音频总大小: {len(audio_bytes)} 字节，将分为 {total_chunks} 个分片")
                
                # 将音频数据分片
                for i in range(0, len(audio_bytes), chunk_size):
                    chunk = audio_bytes[i:i + chunk_size]
                    audio_b64 = base64.b64encode(chunk).decode('utf-8')
                    
                    data_frame = {
                        "data": {
                            "status": 1,  # 1:继续
                            "format": "audio/L16;rate=16000",
                            "encoding": "raw",
                            "audio": audio_b64
                        }
                    }
                    
                    ws.send(json.dumps(data_frame))
                    chunk_num = i//chunk_size + 1
                    if chunk_num % 10 == 0:  # 每10个分片打印一次
                        print(f"已发送音频分片 {chunk_num}/{total_chunks}")
                    
                    # 延迟40ms，模拟实时语音流（每个分片是40ms的音频）
                    time.sleep(0.04)
                
                # 发送结束帧
                end_frame = {
                    "data": {
                        "status": 2,  # 2:结束
                        "format": "audio/L16;rate=16000",
                        "encoding": "raw",
                        "audio": ""
                    }
                }
                
                ws.send(json.dumps(end_frame))
                print("已发送结束帧，等待识别结果...")
                
            except Exception as e:
                print(f"发送音频数据时出错: {e}")
                result_queue.put(("error", f"发送音频失败: {e}"))

        # 创建 WebSocket 连接
        print(f"正在连接 WebSocket: {auth_url}")
        
        # 设置 WebSocket
        ws = websocket.WebSocketApp(
            auth_url,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close
        )
        
        # 在后台线程中运行 WebSocket
        wst = threading.Thread(target=ws.run_forever)
        wst.daemon = True
        wst.start()
        
        print("等待识别结果...")
        
        # 等待结果（最多30秒）
        try:
            result_type, result_data = result_queue.get(timeout=30)
            
            if result_type == "success":
                print(f"识别完成，总文本: {result_data}")
                return SttResult(
                    text=result_data,
                    provider="xunfei",
                    raw={"text": result_data}
                )
            else:
                raise RuntimeError(result_data)
                
        except queue.Empty:
            ws.close()
            raise RuntimeError("识别超时（30秒）")
            
        finally:
            # 确保 WebSocket 关闭
            try:
                ws.close()
            except:
                pass

def get_default_client() -> SpeechToTextClient:
    return XunFeiSttClient()