"""
快速健康检查脚本
用于快速验证后端服务是否正常运行

运行方法: python quick_health_check.py
"""

import sys

try:
    import requests
except ImportError:
    print("❌ 未安装 requests 库")
    print("请运行: pip install requests")
    sys.exit(1)

BASE_URL = "http://localhost:8000"

def check_service():
    """检查服务状态"""
    print("=" * 50)
    print("  后端服务健康检查")
    print("=" * 50)
    print(f"检查地址: {BASE_URL}")
    print("-" * 50)
    
    # 1. 检查根路径
    print("\n[1/3] 检查根路径...")
    try:
        response = requests.get(BASE_URL, timeout=3)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ 根路径正常")
            print(f"    应用名称: {data.get('message')}")
            print(f"    版本: {data.get('version')}")
        else:
            print(f"⚠️  状态码异常: {response.status_code}")
    except requests.exceptions.ConnectionError:
        print("❌ 连接失败：后端服务未启动")
        print("\n请先启动后端服务:")
        print("  cd backend")
        print("  uvicorn app.main:app --reload")
        return False
    except Exception as e:
        print(f"❌ 请求失败: {str(e)}")
        return False
    
    # 2. 检查健康端点
    print("\n[2/3] 检查健康端点...")
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=3)
        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "healthy":
                print(f"✅ 服务健康")
                print(f"    状态: {data.get('status')}")
                print(f"    服务: {data.get('service')}")
            else:
                print(f"⚠️  服务状态异常: {data.get('status')}")
        else:
            print(f"⚠️  状态码异常: {response.status_code}")
    except Exception as e:
        print(f"❌ 请求失败: {str(e)}")
        return False
    
    # 3. 检查API文档
    print("\n[3/3] 检查API文档...")
    try:
        response = requests.get(f"{BASE_URL}/docs", timeout=3)
        if response.status_code == 200:
            print(f"✅ API文档可访问")
            print(f"    文档地址: {BASE_URL}/docs")
        else:
            print(f"⚠️  状态码异常: {response.status_code}")
    except Exception as e:
        print(f"⚠️  文档访问失败: {str(e)}")
    
    print("\n" + "=" * 50)
    print("✅ 后端服务运行正常！")
    print("=" * 50)
    print("\n可以运行完整测试:")
    print("  python test_backend_api.py")
    print("\n或访问API文档:")
    print(f"  {BASE_URL}/docs")
    print("=" * 50)
    
    return True

if __name__ == "__main__":
    success = check_service()
    sys.exit(0 if success else 1)
