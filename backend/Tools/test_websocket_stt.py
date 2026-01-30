# debug_websocket_detailed.py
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

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 设置环境变量
os.environ['XF_APP_ID'] = 'ff6dcac7'
os.environ['XF_API_KEY'] = '0a6169654822fb1467173ecabafe983a'
os.environ['XF_API_SECRET'] = 'ZDM4NGZiM2E5ODFhNTQ4NWI0ZjQyMTkw'  # 确保这是32位字符串

def verify_api_secret_format():
    """验证 API Secret 格式"""
    from Tools.speech_to_text.config import xf_settings
    
    app_id = xf_settings.app_id
    api_key = xf_settings.api_key
    api_secret = xf_settings.api_secret
    
    print("=== API 密钥格式验证 ===")
    print(f"APP_ID: {app_id} (长度: {len(app_id)})")
    print(f"API_KEY: {api_key[:10]}... (长度: {len(api_key)})")
    print(f"API_SECRET: {api_secret[:10]}... (长度: {len(api_secret)})")
    
    if len(api_secret) != 32:
        print(f"❌ API_SECRET 长度应为32位，实际为 {len(api_secret)} 位")
        return False
    
    if len(api_key) != 32:
        print(f"❌ API_KEY 长度应为32位，实际为 {len(api_key)} 位")
        return False
    
    print("✅ API 密钥格式正确")
    return True

def generate_auth_url():
    """生成并验证鉴权 URL"""
    from Tools.speech_to_text.config import xf_settings
    
    app_id = xf_settings.app_id
    api_key = xf_settings.api_key
    api_secret = xf_settings.api_secret
    
    print("\n=== 生成鉴权 URL ===")
    
    # 获取当前时间（RFC1123格式，GMT时区）
    date = datetime.datetime.now(datetime.timezone.utc).strftime('%a, %d %b %Y %H:%M:%S GMT')
    print(f"当前时间 (RFC1123): {date}")
    
    # 主机名
    host = "iat.cn-huabei-1.xf-yun.com"
    
    # 构建签名原始字符串
    signature_origin = f"host: {host}\ndate: {date}\nGET /v1 HTTP/1.1"
    print(f"\n签名原始字符串:\n{signature_origin}")
    
    # 使用 HMAC-SHA256 计算签名
    try:
        signature_sha = hmac.new(
            api_secret.encode('utf-8'),
            signature_origin.encode('utf-8'),
            digestmod=hashlib.sha256
        ).digest()
        
        signature = base64.b64encode(signature_sha).decode('utf-8')
        print(f"\nHMAC-SHA256 签名 (base64): {signature}")
        
    except Exception as e:
        print(f"❌ 签名计算失败: {e}")
        return None
    
    # 构建 authorization 原始字符串
    authorization_origin = f'api_key="{api_key}", algorithm="hmac-sha256", headers="host date request-line", signature="{signature}"'
    print(f"\nAuthorization 原始字符串:\n{authorization_origin}")
    
    # Base64 编码 authorization
    authorization = base64.b64encode(authorization_origin.encode('utf-8')).decode('utf-8')
    print(f"\nAuthorization (base64):\n{authorization}")
    
    # 构建完整的 WebSocket URL
    auth_url = f"wss://iat.cn-huabei-1.xf-yun.com/v1?authorization={urllib.parse.quote(authorization)}&date={urllib.parse.quote(date)}&host={host}"
    
    print(f"\n完整的 WebSocket URL:\n{auth_url}")
    return auth_url

def test_network_connectivity():
    """测试网络连接"""
    print("\n=== 网络连接测试 ===")
    
    import socket
    import ssl
    
    host = "iat.cn-huabei-1.xf-yun.com"
    port = 443
    
    try:
        # 创建 SSL 上下文
        context = ssl.create_default_context()
        
        # 创建 socket 连接
        with socket.create_connection((host, port), timeout=100) as sock:
            with context.wrap_socket(sock, server_hostname=host) as ssock:
                print(f"✅ 可以连接到 {host}:{port}")
                print(f"   使用的 SSL 版本: {ssock.version()}")
                return True
    except Exception as e:
        print(f"❌ 无法连接到 {host}:{port}")
        print(f"   错误信息: {e}")
        return False

def test_http_api():
    """测试 HTTP API（如果有的话）"""
    print("\n=== HTTP API 测试 ===")
    
    import requests
    
    # 尝试访问讯飞的其他 API 端点
    test_urls = [
        "https://api.xfyun.cn/",
        "https://www.xfyun.cn/",
        "https://console.xfyun.cn/",
    ]
    
    for url in test_urls:
        try:
            response = requests.get(url, timeout=100)
            print(f"✅ 可以访问 {url} (状态码: {response.status_code})")
        except Exception as e:
            print(f"❌ 无法访问 {url}: {e}")

def create_proper_audio():
    """创建符合讯飞要求的音频"""
    print("\n=== 创建测试音频 ===")
    
    import wave
    import struct
    import math
    
    sample_rate = 16000
    duration = 5  # 5秒
    num_samples = sample_rate * duration
    
    # 创建一个简单的声音（500Hz正弦波）
    audio_data = []
    for i in range(num_samples):
        # 500Hz正弦波，振幅适中
        value = int(32767 * 0.3 * math.sin(2 * math.pi * 500 * i / sample_rate))
        audio_data.append(value)
    
    # 打包为 PCM 16位小端格式
    audio_bytes = struct.pack('<{}h'.format(num_samples), *audio_data)
    
    print(f"音频参数:")
    print(f"  采样率: {sample_rate}Hz")
    print(f"  时长: {duration}秒")
    print(f"  样本数: {num_samples}")
    print(f"  音频大小: {len(audio_bytes)} 字节")
    print(f"  格式: PCM 16位，单声道，小端")
    
    # 保存为 WAV 文件以便检查
    with wave.open('test_audio.wav', 'wb') as wav_file:
        wav_file.setnchannels(1)  # 单声道
        wav_file.setsampwidth(2)  # 2字节（16位）
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio_bytes)
    
    print(f"✅ 音频文件已保存为: test_audio.wav")
    return audio_bytes

def test_simple_websocket():
    """使用简单的 WebSocket 测试连接"""
    print("\n=== 简单 WebSocket 连接测试 ===")
    
    # 先生成鉴权 URL
    auth_url = generate_auth_url()
    if not auth_url:
        return False
    
    import websocket
    import threading
    import queue
    
    result_queue = queue.Queue()
    
    def on_message(ws, message):
        print(f"收到消息: {message[:200]}...")
        result_queue.put(("message", message))
    
    def on_error(ws, error):
        print(f"WebSocket 错误: {error}")
        result_queue.put(("error", str(error)))
    
    def on_close(ws, close_status_code, close_msg):
        print(f"WebSocket 连接关闭: code={close_status_code}, msg={close_msg}")
        result_queue.put(("close", (close_status_code, close_msg)))
    
    def on_open(ws):
        print("✅ WebSocket 连接已建立")
        result_queue.put(("open", None))
        
        # 只发送一个简单的测试帧
        test_frame = {
            "common": {
                "app_id": os.getenv("XF_APP_ID")
            },
            "business": {
                "language": "zh_cn",
                "domain": "iat",
                "accent": "mandarin",
                "sample_rate": 16000,
                "encoding": "raw"
            },
            "data": {
                "status": 0,
                "format": "audio/L16;rate=16000",
                "encoding": "raw",
                "audio": ""
            }
        }
        
        try:
            ws.send(json.dumps(test_frame))
            print("✅ 已发送测试帧")
        except Exception as e:
            print(f"❌ 发送失败: {e}")
            result_queue.put(("error", f"发送失败: {e}"))
    
    print(f"\n尝试连接 WebSocket...")
    print(f"URL 长度: {len(auth_url)} 字符")
    
    # 创建 WebSocket 连接（添加更多选项）
    ws = websocket.WebSocketApp(
        auth_url,
        on_open=on_open,
        on_message=on_message,
        on_error=on_error,
        on_close=on_close,
        header={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
    )
    
    # 在后台线程中运行 WebSocket
    wst = threading.Thread(target=ws.run_forever, kwargs={
        'ping_interval': 10,
        'ping_timeout': 50
    })
    wst.daemon = True
    wst.start()
    
    # 等待结果
    try:
        event_type, data = result_queue.get(timeout=150)
        
        if event_type == "open":
            print("✅ 连接成功建立")
            
            # 等待服务器响应
            try:
                msg_type, msg_data = result_queue.get(timeout=50)
                if msg_type == "message":
                    print(f"✅ 收到服务器响应: {msg_data}")
                    return True
                else:
                    print(f"❌ 收到非预期事件: {msg_type}")
                    return False
            except queue.Empty:
                print("⚠️ 未收到服务器响应（可能正常）")
                return True
                
        elif event_type == "error":
            print(f"❌ 连接错误: {data}")
            return False
        else:
            print(f"❌ 非预期事件: {event_type}")
            return False
            
    except queue.Empty:
        print("❌ 连接超时（15秒）")
        return False
    finally:
        try:
            ws.close()
        except:
            pass

def main():
    """主调试函数"""
    print("讯飞 WebSocket 详细调试工具")
    print("=" * 60)
    
    # 1. 验证 API 密钥格式
    if not verify_api_secret_format():
        print("\n❌ API 密钥格式不正确，请检查 .env 文件")
        print("API_SECRET 应该是32位的字符串")
        return
    
    # 2. 测试网络连接
    if not test_network_connectivity():
        print("\n⚠️ 网络连接可能有问题，请检查:")
        print("   1. 是否能够访问外网")
        print("   2. 是否需要设置代理")
        print("   3. 讯飞服务器是否可访问")
        
        # 测试其他 API
        test_http_api()
    
    # 3. 创建测试音频
    audio_bytes = create_proper_audio()
    
    # 4. 测试简单 WebSocket 连接
    success = test_simple_websocket()
    
    if success:
        print("\n" + "=" * 60)
        print("✅ 基础测试通过！")
        print("\n下一步:")
        print("1. 现在可以运行完整的语音识别测试")
        print("2. 如果还有问题，请检查音频格式")
    else:
        print("\n" + "=" * 60)
        print("❌ 测试失败")
        print("\n可能的原因:")
        print("1. API Secret 不正确（需要32位字符串）")
        print("2. 时间戳格式错误")
        print("3. 签名计算错误")
        print("4. 网络连接问题（可能需要科学上网）")
        print("5. 讯飞账户没有语音识别服务权限")
        
        print("\n建议:")
        print("1. 登录讯飞控制台，确认:")
        print("   - 应用状态为'已上线'")
        print("   - 已开通'语音听写（流式版）'服务")
        print("   - API Secret 正确（32位）")
        print("2. 尝试在控制台生成新的 API Secret")
        print("3. 检查系统时间是否正确（允许300秒偏差）")

if __name__ == "__main__":
    main()