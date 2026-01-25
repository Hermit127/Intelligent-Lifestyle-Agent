import requests
import base64
import json
import os
import sys
import time
import random

# 配置
BASE_URL = "http://127.0.0.1:8000/api/v1"
DEFAULT_IMAGE_CANDIDATES = [
    os.environ.get("DINING_TEST_IMAGE"),
    os.path.join("backend", "app", "services", "dining", "menu_test.jpg"),
    "menu.jpg",  # 脚本同级目录
]


def _pick_image_path() -> str:
    for p in DEFAULT_IMAGE_CANDIDATES:
        if p and os.path.exists(p):
            return p
    return DEFAULT_IMAGE_CANDIDATES[-1]

def get_auth_token():
    """获取认证 Token (自动注册并登录一个测试账号)"""
    # Dev bypass: no DB needed.
    if os.environ.get("DEV_BYPASS_DB") in {"1", "true", "True", "YES", "yes"}:
        try:
            response = requests.post(f"{BASE_URL}/auth/dev/login")
            if response.status_code == 200:
                print("✅ Dev 登录成功（绕过数据库）")
                return response.json()["access_token"]
            print(f"❌ Dev 登录失败: {response.text}")
            return None
        except Exception as e:
            print(f"❌ 连接服务器失败: {e}")
            return None

    suffix = f"{int(time.time())}_{random.randint(100, 999)}"
    username = f"test_user_{suffix}"
    password = "password123"
    email = f"test_{suffix}@example.com"

    # 1. 尝试登录
    login_url = f"{BASE_URL}/auth/login"
    try:
        response = requests.post(login_url, json={"username": username, "password": password})
        if response.status_code == 200:
            print(f"✅ 登录成功: {username}")
            return response.json()["access_token"]
    except Exception:
        pass

    # 2. 如果登录失败，尝试注册
    print(f"⚠️ 登录失败，尝试注册新用户: {username}...")
    register_url = f"{BASE_URL}/auth/register"
    reg_data = {
        "username": username,
        "password": password,
        "email": email
    }
    try:
        response = requests.post(register_url, json=reg_data)
        
        if response.status_code in [200, 201]:
            print("✅ 注册成功，正在登录...")
            # 注册后再次登录
            response = requests.post(login_url, json={"username": username, "password": password})
            if response.status_code == 200:
                return response.json()["access_token"]
        
        print(f"❌ 认证失败: {response.text}")
    except Exception as e:
        print(f"❌ 连接服务器失败: {e}")
        print("请确保后端服务已启动 (uvicorn app.main:app --reload)")
    
    return None

def test_menu_recognition(token):
    image_path = _pick_image_path()
    if not os.path.exists(image_path):
        print(f"❌ 错误：找不到图片文件 '{image_path}'")
        print("👉 可用方式：")
        print("   1) 把菜单图片命名为 menu.jpg 放在脚本同级目录")
        print("   2) 或设置环境变量 DINING_TEST_IMAGE 指向图片路径")
        return

    print(f"📂 正在读取图片: {image_path} ...")
    
    with open(image_path, "rb") as image_file:
        base64_string = base64.b64encode(image_file.read()).decode('utf-8')

    url = f"{BASE_URL}/dining/recognize"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    # 构造请求体 (匹配 MenuRecognitionRequest Schema)
    payload = {
        "image_base64": base64_string,
        # 示例：少油少盐/控糖/增肌高蛋白/低脂等
        "user_tags": ["少油", "少盐", "控糖", "高蛋白"]
    }

    print("🚀 正在发送请求给 AI 服务 (可能需要几十秒)...")
    try:
        response = requests.post(url, json=payload, headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            print("\n" + "="*40)
            print("🎉 识别与分析成功！")
            print("="*40)
            
            print(f"\n💰 消耗 Token: {data.get('tokens_used')}")
            print(f"💳 剩余余额: {data.get('remaining_balance')}")
            if data.get("calorie_disclaimer"):
                print(f"\n📌 说明: {data.get('calorie_disclaimer')}")

            print("\n📋 [识别到的菜品]:")
            for dish in data.get("dishes", []):
                price = dish.get('price') or "未知价格"
                print(f"  • {dish['name']} ({price})")
                if dish.get('description'):
                    print(f"    📝 {dish['description']}")
                if dish.get('estimated_calories'):
                    print(f"    🔥 热量: {dish['estimated_calories']} kcal")
                if dish.get('estimated_calories_range'):
                    lo, hi = dish['estimated_calories_range']
                    print(f"    🔥 热量区间: {lo}-{hi} kcal")
                if dish.get('nutrition') and dish['nutrition'].get('macros_g'):
                    macros = dish['nutrition']['macros_g']
                    print(f"    🧬 三大营养素(g): 蛋白{macros.get('protein_g')} 脂肪{macros.get('fat_g')} 碳水{macros.get('carbs_g')}")
                if dish.get('ingredients'):
                    print(f"    🥦 食材: {', '.join(dish['ingredients'])}")

            print("\n🌟 [为您推荐]:")
            for rec in data.get("recommendations", []):
                reason = rec.get("recommendation_reason") or "符合您的健康标签/偏好"
                print(f"  • {rec['name']} (理由: {reason})")

            if data.get("allergy_warnings"):
                print("\n⚠️ [过敏原警告]:")
                for warn in data.get("allergy_warnings", []):
                    msg = warn.get("message") or ""
                    print(f"  !!! [{warn.get('highlight', 'red')}] {warn['dish_name']} 含有 {', '.join(warn['allergens'])} {msg}")
            else:
                print("\n✅ 无过敏原风险")
                
        else:
            print(f"❌ 请求失败 (状态码 {response.status_code})")
            try:
                print(response.json())
            except:
                print(response.text)

    except Exception as e:
        print(f"❌ 发生异常: {e}")

if __name__ == "__main__":
    print("--- 智能餐饮助手集成测试 ---")
    
    # 1. 获取 Token
    token = get_auth_token()
    
    if token:
        # 2. 执行测试
        test_menu_recognition(token)
    else:
        print("无法继续测试，因为无法获取有效的 Auth Token。")
