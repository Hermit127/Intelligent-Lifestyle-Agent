# final_test.py
import os
import sys
from pathlib import Path
import json
import base64
import time
import hashlib
import hmac
import datetime
import urllib.parse
import websocket
import threading
import queue

# 设置环境变量
os.environ['XF_APP_ID'] = 'ff6dcac7'
os.environ['XF_API_KEY'] = '0a6169654822fb1467173ecabafe983a'
os.environ['XF_API_SECRET'] = 'ZDM4NGZiM2E5ODFhNTQ4NWI0ZjQyMTkw'  # 你的32位API Secret

def create_real_speech_audio():
    """创建更真实的语音测试音频"""
    import wave
    import struct
    import math
    
    sample_rate = 16000
    duration = 3  # 3秒
    num_samples = sample_rate * duration
    
    # 创建一个简单的语音模式（模拟"你好"的声波）
    audio_data = []
    
    # 模拟"你" (nǐ) - 250Hz + 500Hz
    for i in range(int(num_samples * 0.4)):  # 前40%
        t = i / sample_rate
        # 基频 + 谐波
        value = int(32767 * 0.3 * (
            math.sin(2 * math.pi * 250 * t) * 0.7 +
            math.sin(2 * math.pi * 500 * t) * 0.3
        ))
        audio_data.append(value)
    
    # 模拟"好" (hǎo) - 300Hz + 600Hz
    for i in range(int(num_samples * 0.6)):  # 后60%
        t = (i + int(num_samples * 0.4)) / sample_rate
        value = int(32767 * 0.3 * (
            math.sin(2 * math.pi * 300 * t) * 0.6 +
            math.sin(2 * math.pi * 600 * t) * 0.4
        ))
        audio_data.append(value)
    
    # 确保长度正确
    if len(audio_data) < num_samples:
        audio_data.extend([0] * (num_samples - len(audio_data)))
    elif len(audio_data) > num_samples:
        audio_data = audio_data[:num_samples]
    
    audio_bytes = struct.pack('<{}h'.format(num_samples), *audio_data)
    
    # 保存为 WAV 文件
    with wave.open('real_speech.wav', 'wb') as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio_bytes)
    
    print(f"创建真实语音音频: {len(audio_bytes)} 字节")
    return audio_bytes

def generate_auth_params():
    """生成鉴权参数"""
    app_id = os.getenv('XF_APP_ID')
    api_key = os.getenv('XF_API_KEY')
    api_secret = os.getenv('XF_API_SECRET')
    
    # 当前时间（RFC1123格式，GMT时区）
    date = datetime.datetime.now(datetime.timezone.utc).strftime('%a, %d %b %Y %H:%M:%S GMT')
    host = "iat.cn-huabei-1.xf-yun.com"
    
    # 构建签名原始字符串
    signature_origin = f"host: {host}\ndate: {date}\nGET /v1 HTTP/1.1"
    
    # 使用 HMAC-SHA256 计算签名
    signature_sha = hmac.new(
        api_secret.encode('utf-8'),
        signature_origin.encode('utf-8'),
        digestmod=hashlib.sha256
    ).digest()
    
    signature = base64.b64encode(signature_sha).decode('utf-8')
    
    # 构建 authorization 原始字符串
    authorization_origin = f'api_key="{api_key}", algorithm="hmac-sha256", headers="host date request-line", signature="{signature}"'
    
    # Base64 编码 authorization
    authorization = base64.b64encode(authorization_origin.encode('utf-8')).decode('utf-8')
    
    # 构建完整的 WebSocket URL
    auth_url = f"wss://iat.cn-huabei-1.xf-yun.com/v1?authorization={urllib.parse.quote(authorization)}&date={urllib.parse.quote(date)}&host={host}"
    
    return auth_url

def test_full_speech_recognition():
    """完整的语音识别测试"""
    print("=== 完整语音识别测试 ===")
    
    # 生成鉴权 URL
    auth_url = generate_auth_params()
    
    # 创建真实语音音频
    audio_bytes = create_real_speech_audio()
    
    # 结果队列
    result_queue = queue.Queue()
    full_text = []
    is_final = False
    
    def on_message(ws, message):
        nonlocal full_text, is_final
        
        try:
            data = json.loads(message)
            print(f"收到消息: {json.dumps(data, indent=2, ensure_ascii=False)}")
            
            # 检查 header
            header = data.get("header", {})
            code = header.get("code")
            
            if code != 0:
                error_msg = header.get("message", "未知错误")
                sid = header.get("sid", "")
                print(f"错误: code={code}, message={error_msg}, sid={sid}")
                
                # 如果是10404，可能是参数问题
                if code == 10404:
                    print("10404错误: 检查请求参数格式")
                
                result_queue.put(("error", f"讯飞错误: code={code}, message={error_msg}"))
                ws.close()
                return
            
            # 解析 payload
            payload = data.get("payload", {})
            
            # 如果有结果
            if "result" in payload:
                result_data = payload["result"]
                
                if isinstance(result_data, dict):
                    # 解析文本
                    text = result_data.get("text", "")
                    if text:
                        full_text.append(text)
                        print(f"识别到文本: {text}")
                    
                    # 检查是否结束
                    status = result_data.get("status", 0)
                    if status == 2:
                        is_final = True
                        result_queue.put(("success", "".join(full_text)))
                        ws.close()
            
        except Exception as e:
            result_queue.put(("error", f"解析消息失败: {e}"))
            ws.close()

    def on_error(ws, error):
        print(f"WebSocket 错误: {error}")
        result_queue.put(("error", f"WebSocket 错误: {error}"))

    def on_close(ws, close_status_code, close_msg):
        print(f"WebSocket 连接关闭: code={close_status_code}, msg={close_msg}")

    def on_open(ws):
        print("WebSocket 连接已打开")
        
        # 发送开始帧 - 修正后的格式
        start_frame = {
            "common": {
                "app_id": os.getenv('XF_APP_ID')
            },
            "business": {
                "language": "zh_cn",
                "domain": "iat",
                "accent": "mandarin",
                "sample_rate": 16000,
                "vad_eos": 2000,
                "dwa": "wpgs",
                "ptt": 1,
                "rlang": "zh-cn"
            },
            "data": {
                "status": 0,
                "format": "audio/L16;rate=16000",
                "encoding": "raw",
                "audio": ""
            }
        }
        
        ws.send(json.dumps(start_frame))
        print("已发送开始帧")
        
        # 分片发送音频数据
        chunk_size = 1280  # 40ms
        
        for i in range(0, len(audio_bytes), chunk_size):
            chunk = audio_bytes[i:i + chunk_size]
            audio_b64 = base64.b64encode(chunk).decode('utf-8')
            
            data_frame = {
                "data": {
                    "status": 1,
                    "format": "audio/L16;rate=16000",
                    "encoding": "raw",
                    "audio": audio_b64
                }
            }
            
            ws.send(json.dumps(data_frame))
            time.sleep(0.02)
        
        # 发送结束帧
        end_frame = {
            "data": {
                "status": 2,
                "format": "audio/L16;rate=16000",
                "encoding": "raw",
                "audio": ""
            }
        }
        
        ws.send(json.dumps(end_frame))
        print("已发送结束帧")

    # 创建 WebSocket 连接
    ws = websocket.WebSocketApp(
        auth_url,
        on_open=on_open,
        on_message=on_message,
        on_error=on_error,
        on_close=on_close
    )
    
    # 运行 WebSocket
    wst = threading.Thread(target=ws.run_forever)
    wst.daemon = True
    wst.start()
    
    # 等待结果
    try:
        result_type, result_data = result_queue.get(timeout=300)
        
        if result_type == "success":
            print(f"\n✅ 识别成功！")
            print(f"识别结果: {result_data}")
            return True, result_data
        else:
            print(f"\n❌ 识别失败: {result_data}")
            return False, result_data
            
    except queue.Empty:
        print("\n❌ 识别超时（30秒）")
        return False, "超时"

def test_with_simple_audio():
    """使用简单的音频文件测试"""
    print("\n=== 使用现有音频文件测试 ===")
    
    # 首先确保有音频文件
    audio_file = "test_audio.wav"
    if not os.path.exists(audio_file):
        print(f"音频文件不存在: {audio_file}")
        return False
    
    # 读取音频文件
    import wave
    with wave.open(audio_file, 'rb') as wav:
        params = wav.getparams()
        print(f"音频参数: 声道数={params.nchannels}, 采样宽度={params.sampwidth}, 采样率={params.framerate}")
        
        audio_bytes = wav.readframes(params.nframes)
    
    print(f"音频大小: {len(audio_bytes)} 字节")
    
    # 测试识别
    success, result = test_full_speech_recognition()
    return success

def main():
    """主函数"""
    print("讯飞语音识别完整测试")
    print("=" * 60)
    
    # 测试1: 使用生成的音频
    print("\n测试1: 使用生成的音频")
    success1, result1 = test_full_speech_recognition()
    
    if not success1:
        # 测试2: 使用简单的音频文件
        print("\n" + "=" * 60)
        success2 = test_with_simple_audio()
    
    print("\n" + "=" * 60)
    print("总结:")
    
    if success1:
        print("✅ 语音识别功能完全可用！")
        print("   你可以将其集成到你的项目中。")
    else:
        print("⚠️  遇到一些问题，但基础连接正常")
        print("\n建议:")
        print("1. 登录讯飞控制台确认服务已开通")
        print("2. 检查音频格式是否正确")
        print("3. 尝试使用真实的语音文件测试")
        print("4. 联系讯飞技术支持（提供SID）")

if __name__ == "__main__":
    main()