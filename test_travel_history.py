#!/usr/bin/env python
"""
测试旅游规划历史记录 API
"""
import requests
import json
import sys
from datetime import datetime, timedelta

# 配置
BASE_URL = "http://localhost:8000"
API_BASE = f"{BASE_URL}/api/v1"

# 测试用户信息
TEST_USER = {
    "username": "test_user_history",
    "password": "test_password_123"
}

def print_header(title):
    """打印标题"""
    print("\n" + "="*60)
    print(f"  {title}")
    print("="*60)

def test_travel_history():
    """测试旅游规划历史"""
    print_header("测试旅游规划历史")
    
    try:
        # 1. 注册用户
        print("\n📝 1. 注册测试用户...")
        reg_response = requests.post(
            f"{API_BASE}/auth/register",
            json={
                "username": TEST_USER["username"],
                "password": TEST_USER["password"],
                "email": f"{TEST_USER['username']}@example.com"
            }
        )
        if reg_response.status_code not in [200, 409]:  # 409 表示用户已存在
            print(f"❌ 注册失败: {reg_response.status_code} - {reg_response.text}")
            return False
        print(f"✅ 用户注册成功")
        
        # 2. 登录
        print("\n🔐 2. 用户登录...")
        login_response = requests.post(
            f"{API_BASE}/auth/login",
            json={
                "username": TEST_USER["username"],
                "password": TEST_USER["password"]
            }
        )
        if login_response.status_code != 200:
            print(f"❌ 登录失败: {login_response.status_code} - {login_response.text}")
            return False
        
        token = login_response.json().get("access_token")
        if not token:
            print("❌ 无法获取 token")
            return False
        print(f"✅ 登录成功，token: {token[:20]}...")
        
        headers = {"Authorization": f"Bearer {token}"}
        
        # 3. 获取历史记录
        print("\n📋 3. 获取旅游规划历史...")
        history_response = requests.get(
            f"{API_BASE}/travel/history?limit=10",
            headers=headers
        )
        
        print(f"📊 响应状态码: {history_response.status_code}")
        
        if history_response.status_code != 200:
            print(f"❌ 获取历史失败: {history_response.status_code}")
            print(f"响应体: {history_response.text}")
            return False
        
        history_data = history_response.json()
        
        # 验证响应格式
        if not isinstance(history_data, list):
            print(f"❌ 响应格式错误: 期望 list，但获得 {type(history_data)}")
            return False
        
        print(f"✅ 成功获取 {len(history_data)} 条历史记录")
        
        # 打印样本信息（如果有的话）
        if history_data:
            print("\n📌 样本记录:")
            for i, record in enumerate(history_data[:2], 1):
                print(f"\n   记录 {i}:")
                print(f"   - ID: {record.get('id')}")
                print(f"   - 标题: {record.get('title')}")
                print(f"   - 目的地: {record.get('destination')}")
                print(f"   - Tokens: {record.get('tokens_used')}")
                print(f"   - 本地保存: {record.get('is_saved_locally')}")
                
                itinerary = record.get('itinerary')
                if itinerary:
                    if isinstance(itinerary, list):
                        print(f"   - 行程项数: {len(itinerary)}")
                    else:
                        print(f"   - ⚠️ 行程类型异常: {type(itinerary)}")
        else:
            print("ℹ️ 暂无历史记录（正常）")
        
        return True
        
    except Exception as e:
        print(f"❌ 测试异常: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    try:
        success = test_travel_history()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️ 测试被中断")
        sys.exit(1)
