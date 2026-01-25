"""
智能生活助手 - 完整功能测试脚本
整合了所有后端功能测试，包括：健康检查、认证、用户中心、餐饮、出行、模板管理等

运行方法：
1. 确保后端服务已启动: cd backend && uvicorn app.main:app --reload
2. 运行测试: python test_all_features.py
3. 快速健康检查: python test_all_features.py --health-check
"""

import requests
import json
import base64
import time
import sys
import os
from datetime import datetime, date, timedelta
from typing import Dict, Optional, List


# ===========================================
# 配置
# ===========================================
BASE_URL = "http://localhost:8000"
API_BASE = f"{BASE_URL}/api/v1"

# 测试用户信息
TEST_USER = {
    "username": f"test_user_{int(time.time())}",
    "password": "test_password_123",
    "email": f"test_{int(time.time())}@example.com"
}

# 全局变量
access_token: Optional[str] = None
user_id: Optional[int] = None
plan_id: Optional[int] = None
template_id: Optional[int] = None


# ===========================================
# 工具函数
# ===========================================
def print_section(title: str):
    """打印测试区块标题"""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_test(test_name: str):
    """打印测试名称"""
    print(f"\n[测试] {test_name}")


def print_result(success: bool, message: str, data: Optional[Dict] = None):
    """打印测试结果"""
    status = "✅ 成功" if success else "❌ 失败"
    print(f"{status}: {message}")
    if data and "--verbose" in sys.argv:
        print(f"响应数据: {json.dumps(data, ensure_ascii=False, indent=2)}")


def get_auth_headers() -> Dict:
    """获取认证头"""
    if not access_token:
        raise ValueError("未获取到access_token，请先登录")
    return {"Authorization": f"Bearer {access_token}"}


def load_test_image_base64(filename: str = "test.jpg") -> str:
    """从指定文件加载测试图片的base64编码"""
    # 尝试多个可能的路径
    possible_paths = [
        os.path.join(os.path.dirname(__file__), filename),
        os.path.join("backend", "app", "services", "dining", "menu_test.jpg"),
        filename
    ]
    
    for image_path in possible_paths:
        if os.path.exists(image_path):
            try:
                with open(image_path, "rb") as f:
                    image_data = f.read()
                print(f"    📷 使用图片: {image_path}")
                return base64.b64encode(image_data).decode('utf-8')
            except Exception as e:
                print(f"    ⚠️  读取图片失败: {str(e)}")
                continue
    
    # 如果所有路径都失败，返回 1x1 像素的备用图片
    print(f"    ⚠️  未找到测试图片，使用备用图片")
    png_data = (
        b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
        b'\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00'
        b'\x01\x00\x00\x05\x00\x01\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82'
    )
    return base64.b64encode(png_data).decode('utf-8')


# ===========================================
# 0. 健康检查
# ===========================================
def quick_health_check():
    """快速健康检查（独立运行）"""
    print_section("后端服务健康检查")
    print(f"检查地址: {BASE_URL}")
    print("-" * 70)
    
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
            return False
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
    
    print("\n" + "=" * 70)
    print("✅ 后端服务运行正常！")
    print("=" * 70)
    print("\n可以运行完整测试:")
    print("  python test_all_features.py")
    print("\n或访问API文档:")
    print(f"  {BASE_URL}/docs")
    print("=" * 70)
    
    return True


def test_health_check():
    """测试健康检查端点"""
    print_section("1. 健康检查和基础端点")
    
    print_test("GET / - 根路径")
    try:
        response = requests.get(BASE_URL)
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}",
            data
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")
        return False
    
    print_test("GET /health - 健康检查")
    try:
        response = requests.get(f"{BASE_URL}/health")
        data = response.json()
        print_result(
            response.status_code == 200 and data.get("status") == "healthy",
            f"状态码: {response.status_code}, 服务状态: {data.get('status')}",
            data
        )
        return response.status_code == 200
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")
        return False


# ===========================================
# 2. 认证模块测试
# ===========================================
def test_register():
    """测试用户注册"""
    print_section("2. 认证模块 - 注册与登录")
    
    print_test("POST /auth/register - 用户注册")
    try:
        response = requests.post(
            f"{API_BASE}/auth/register",
            json={
                "username": TEST_USER["username"],
                "password": TEST_USER["password"],
                "email": TEST_USER["email"]
            }
        )
        data = response.json()
        
        global user_id
        if response.status_code == 201:
            user_id = data.get("id")
        
        print_result(
            response.status_code == 201,
            f"状态码: {response.status_code}, 用户ID: {user_id}",
            data
        )
        return response.status_code == 201
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")
        return False


def test_login():
    """测试用户登录"""
    print_test("POST /auth/login - 用户登录")
    try:
        response = requests.post(
            f"{API_BASE}/auth/login",
            json={
                "username": TEST_USER["username"],
                "password": TEST_USER["password"]
            }
        )
        data = response.json()
        
        global access_token
        if response.status_code == 200:
            access_token = data.get("access_token")
        
        print_result(
            response.status_code == 200 and access_token is not None,
            f"状态码: {response.status_code}, Token已获取: {access_token is not None}",
            {"token_type": data.get("token_type"), "token_preview": access_token[:20] + "..." if access_token else None}
        )
        return response.status_code == 200
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")
        return False


# ===========================================
# 3. 用户中心模块测试
# ===========================================
def test_user_profile():
    """测试获取用户信息"""
    print_section("3. 用户中心模块")
    
    print_test("GET /user/profile - 获取用户档案")
    try:
        response = requests.get(
            f"{API_BASE}/user/profile",
            headers=get_auth_headers()
        )
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}, 用户名: {data.get('username')}",
            data
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_update_profile():
    """测试更新用户档案"""
    print_test("PUT /user/profile - 更新用户档案")
    try:
        response = requests.put(
            f"{API_BASE}/user/profile",
            headers=get_auth_headers(),
            json={
                "nickname": "测试昵称",
                "allergies": ["花生", "海鲜"],
                "dietary_preferences": ["少油", "少盐", "控糖"]
            }
        )
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}",
            data
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_token_balance():
    """测试获取Token余额"""
    print_test("GET /user/token/balance - 获取Token余额")
    try:
        response = requests.get(
            f"{API_BASE}/user/token/balance",
            headers=get_auth_headers()
        )
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}, 余额: {data.get('balance')}",
            data
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_daily_signin():
    """测试每日签到"""
    print_test("POST /user/signin - 每日签到")
    try:
        response = requests.post(
            f"{API_BASE}/user/signin",
            headers=get_auth_headers()
        )
        data = response.json()
        print_result(
            response.status_code in [200, 400],  # 400表示已签到
            f"状态码: {response.status_code}, 消息: {data.get('message') or data.get('detail')}",
            data if response.status_code == 200 else None
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_token_records():
    """测试获取Token消费记录"""
    print_test("GET /user/token/records - Token消费记录")
    try:
        response = requests.get(
            f"{API_BASE}/user/token/records?limit=10",
            headers=get_auth_headers()
        )
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}, 记录数: {len(data)}",
            {"records_count": len(data), "first_record": data[0] if data else None}
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_user_stats():
    """测试获取用户统计"""
    print_test("GET /user/stats - 用户统计数据")
    try:
        response = requests.get(
            f"{API_BASE}/user/stats",
            headers=get_auth_headers()
        )
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}",
            data
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


# ===========================================
# 3.5 健康档案和卡路里追踪模块测试
# ===========================================
def test_health_profile():
    """测试健康档案管理"""
    print_section("3.5 健康档案和卡路里追踪模块")
    
    print_test("GET /health/profile - 获取健康档案")
    try:
        response = requests.get(
            f"{API_BASE}/health/profile",
            headers=get_auth_headers()
        )
        data = response.json()
        print_result(
            response.status_code in [200, 404],
            f"状态码: {response.status_code}",
            data if response.status_code == 200 else None
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_update_health_profile():
    """测试更新健康档案"""
    print_test("PUT /health/profile - 更新健康档案")
    try:
        response = requests.put(
            f"{API_BASE}/health/profile",
            headers=get_auth_headers(),
            json={
                "height_cm": 175.0,
                "weight_kg": 70.0,
                "gender": "male",
                "birth_date": "1990-01-01",
                "activity_level": "moderate",
                "target_calories": 2000
            }
        )
        data = response.json()
        
        if response.status_code == 200:
            print_result(True, f"状态码: {response.status_code}")
            print(f"    📊 BMI: {data.get('bmi', 'N/A'):.1f}")
            print(f"    🔥 基础代谢(BMR): {data.get('bmr', 'N/A'):.0f} kcal")
            print(f"    💪 每日消耗(TDEE): {data.get('tdee', 'N/A'):.0f} kcal")
        else:
            print_result(False, f"状态码: {response.status_code}", data)
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_calorie_calculator():
    """测试卡路里计算器"""
    print_test("POST /health/calculator - 卡路里计算器")
    try:
        response = requests.post(
            f"{API_BASE}/health/calculator",
            headers=get_auth_headers(),
            json={
                "height_cm": 170.0,
                "weight_kg": 65.0,
                "age": 28,
                "gender": "female",
                "activity_level": "moderate"
            }
        )
        data = response.json()
        
        if response.status_code == 200:
            print_result(True, f"状态码: {response.status_code}")
            print(f"\n    📊 [健康数据]:")
            print(f"      BMI: {data.get('bmi', 0):.1f}")
            print(f"      基础代谢(BMR): {data.get('bmr', 0):.0f} kcal")
            print(f"      每日消耗(TDEE): {data.get('tdee', 0):.0f} kcal")
            
            if data.get('recommended_calories'):
                print(f"\n    🎯 [推荐卡路里]:")
                for goal, cal in data.get('recommended_calories', {}).items():
                    print(f"      {goal}: {cal} kcal")
        else:
            print_result(False, f"状态码: {response.status_code}", data)
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_today_calories():
    """测试今日卡路里状态"""
    print_test("GET /health/calories/today - 今日卡路里")
    try:
        response = requests.get(
            f"{API_BASE}/health/calories/today",
            headers=get_auth_headers()
        )
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}",
            {
                "target_calories": data.get("target_calories"),
                "consumed_calories": data.get("consumed_calories"),
                "remaining_calories": data.get("remaining_calories")
            }
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_track_calories():
    """测试卡路里追踪"""
    print_test("POST /health/calories/track - 追踪卡路里")
    try:
        response = requests.post(
            f"{API_BASE}/health/calories/track",
            headers=get_auth_headers(),
            json={
                "consumed_calories": 450
            }
        )
        data = response.json()
        
        if response.status_code == 200:
            print_result(True, f"状态码: {response.status_code}")
            print(f"    已消耗: {data.get('consumed_calories')} kcal")
            print(f"    剩余: {data.get('remaining_calories')} kcal")
        else:
            print_result(False, f"状态码: {response.status_code}", data)
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


# ===========================================
# 4. 智能餐饮模块测试（增强版）
# ===========================================
def test_menu_recognition():
    """测试菜单识别（不带学习模式）"""
    print_section("4. 智能餐饮模块")
    
    print_test("POST /dining/recognize - 菜单识别（普通模式）")
    try:
        response = requests.post(
            f"{API_BASE}/dining/recognize",
            headers=get_auth_headers(),
            json={
                "image_base64": load_test_image_base64(),
                "user_tags": ["高蛋白", "低糖"]
            }
        )
        data = response.json()
        
        if response.status_code == 200:
            print_result(True, f"状态码: {response.status_code}")
            
            # 详细输出识别结果
            print(f"\n    💰 消耗 Token: {data.get('tokens_used')}")
            print(f"    💳 剩余余额: {data.get('remaining_balance')}")
            
            print("\n    📋 [识别到的菜品]:")
            for dish in data.get("dishes", [])[:5]:  # 只显示前5个
                price = dish.get('price') or "未知价格"
                print(f"      • {dish['name']} ({price})")
                if dish.get('description'):
                    print(f"        📝 {dish['description']}")
                if dish.get('estimated_calories'):
                    print(f"        🔥 热量: {dish['estimated_calories']:.0f} kcal")
                elif dish.get('estimated_calories_range'):
                    lo, hi = dish['estimated_calories_range']
                    print(f"        🔥 热量区间: {lo}-{hi} kcal")
                if dish.get('nutrition') and dish['nutrition'].get('macros_g'):
                    macros = dish['nutrition']['macros_g']
                    print(f"        🧬 营养素(g): 蛋白{macros.get('protein_g')} 脂肪{macros.get('fat_g')} 碳水{macros.get('carbs_g')}")
                if dish.get('ingredients'):
                    print(f"        🥦 食材: {', '.join(dish['ingredients'][:5])}")
            
            if len(data.get("dishes", [])) > 5:
                print(f"      ... 还有 {len(data.get('dishes', [])) - 5} 道菜品")
            
            print("\n    🌟 [为您推荐]:")
            for rec in data.get("recommendations", [])[:3]:
                reason = rec.get("recommendation_reason") or "符合您的健康标签/偏好"
                print(f"      • {rec['name']} (理由: {reason})")
            
            if data.get("allergy_warnings"):
                print("\n    ⚠️  [过敏原警告]:")
                for warn in data.get("allergy_warnings", []):
                    msg = warn.get("message") or ""
                    print(f"      !!! [{warn.get('highlight', 'red')}] {warn['dish_name']} 含有 {', '.join(warn['allergens'])} {msg}")
            else:
                print("\n    ✅ 无过敏原风险")
        else:
            print_result(False, f"状态码: {response.status_code}", data)
            
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_menu_recognition_with_learning():
    """测试菜单识别（带学习模式）"""
    print_test("POST /dining/recognize?learning_mode=true - 菜单识别（学习模式）")
    try:
        response = requests.post(
            f"{API_BASE}/dining/recognize?learning_mode=true",
            headers=get_auth_headers(),
            json={
                "image_base64": load_test_image_base64(),
                "user_tags": ["高蛋白", "低卡路里"]
            }
        )
        data = response.json()
        has_insights = data.get("learning_insights") is not None
        
        if response.status_code == 200 and has_insights:
            print_result(True, f"状态码: {response.status_code}, 学习洞察: 已生成")
            
            insights = data.get("learning_insights", {})
            print(f"\n    📊 [学习模式分析]:")
            print(f"      决策标签: {', '.join(insights.get('decision_tags', []))}")
            
            print(f"\n      推理步骤:")
            for step in insights.get('reasoning_steps', [])[:5]:
                print(f"        {step}")
            
            print(f"\n      关键因素:")
            for key, value in insights.get('key_factors', {}).items():
                print(f"        • {key}: {value}")
            
            print(f"\n      健康建议:")
            for alt in insights.get('alternatives', []):
                print(f"        • {alt}")
        else:
            print_result(
                response.status_code == 200,
                f"状态码: {response.status_code}, 学习洞察: {'已生成' if has_insights else '未生成'}",
                data if response.status_code != 200 else None
            )
            
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_menu_recognition_with_modes():
    """测试餐饮推荐模式（尝鲜/推荐/平衡）"""
    print_test("POST /dining/recognize - 测试推荐模式")
    
    modes = ["explorer", "normal", "balanced"]
    for mode in modes:
        try:
            response = requests.post(
                f"{API_BASE}/dining/recognize",
                headers=get_auth_headers(),
                json={
                    "image_base64": load_test_image_base64(),
                    "recommendation_mode": mode,
                    "user_tags": ["健康"]
                }
            )
            data = response.json()
            
            if response.status_code == 200:
                print(f"\n    ✅ {mode}模式: 推荐{len(data.get('recommendations', []))}道菜")
                if data.get('recommendation_reason'):
                    print(f"       推荐理由: {data['recommendation_reason'][:60]}...")
            else:
                print(f"\n    ❌ {mode}模式: 失败")
        except Exception as e:
            print(f"\n    ❌ {mode}模式: {str(e)}")


def test_menu_with_daily_status():
    """测试基于日常状态的餐饮推荐"""
    print_test("POST /dining/recognize - 测试日常状态")
    
    statuses = [
        {"daily_status": ["sick"], "mood": "tired", "energy_level": 3},
        {"daily_status": ["training"], "mood": "excited", "energy_level": 9},
        {"daily_status": ["busy"], "mood": "stressed", "energy_level": 6}
    ]
    
    for status_data in statuses:
        try:
            response = requests.post(
                f"{API_BASE}/dining/recognize",
                headers=get_auth_headers(),
                json={
                    "image_base64": load_test_image_base64(),
                    **status_data,
                    "user_tags": ["健康"]
                }
            )
            data = response.json()
            
            if response.status_code == 200:
                print(f"\n    ✅ 状态[{status_data['daily_status']}]: 推荐成功")
                if data.get('recommendation_reason'):
                    print(f"       {data['recommendation_reason'][:60]}...")
            else:
                print(f"\n    ❌ 状态[{status_data['daily_status']}]: 失败")
        except Exception as e:
            print(f"\n    ❌ 状态[{status_data['daily_status']}]: {str(e)}")


def test_menu_with_budget_calories():
    """测试预算和卡路里约束"""
    print_test("POST /dining/recognize - 测试预算和卡路里")
    try:
        response = requests.post(
            f"{API_BASE}/dining/recognize",
            headers=get_auth_headers(),
            json={
                "image_base64": load_test_image_base64(),
                "meal_budget": 50.0,
                "target_calories": 600,
                "user_tags": ["健康"]
            }
        )
        data = response.json()
        
        if response.status_code == 200:
            print_result(True, f"状态码: {response.status_code}")
            
            if data.get('budget_summary'):
                print(f"\n    💰 预算总结: {data['budget_summary']}")
            if data.get('calorie_summary'):
                print(f"    🔥 热量总结: {data['calorie_summary']}")
        else:
            print_result(False, f"状态码: {response.status_code}", data)
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_dining_history():
    """测试获取餐饮分析历史"""
    print_test("GET /dining/history - 获取分析历史")
    try:
        response = requests.get(
            f"{API_BASE}/dining/history?limit=5",
            headers=get_auth_headers()
        )
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}, 历史记录数: {len(data)}",
            {"history_count": len(data)}
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


# ===========================================
# 5. 智能出行模块测试
# ===========================================
def test_travel_planning():
    """测试行程规划（普通模式）"""
    print_section("5. 智能出行模块")
    
    print_test("POST /travel/plan - 行程规划（普通模式）")
    try:
        response = requests.post(
            f"{API_BASE}/travel/plan",
            headers=get_auth_headers(),
            json={
                "text_input": "我想本周末去苏州玩，安排一下行程",
                "destination": "苏州",
                "preferences": ["文化", "美食"],
                "plan_type": "auto"
            }
        )
        data = response.json()
        
        global plan_id
        if response.status_code == 200:
            plan_id = data.get("plan_id")
        
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}, 计划ID: {plan_id}",
            {
                "success": data.get("success"),
                "plan_id": plan_id,
                "title": data.get("title"),
                "destination": data.get("destination"),
                "itinerary_days": len(data.get("itinerary", [])),
                "tokens_used": data.get("tokens_used"),
                "has_weather": data.get("weather_forecast") is not None
            }
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_travel_planning_with_learning():
    """测试行程规划（学习模式）"""
    print_test("POST /travel/plan?learning_mode=true - 行程规划（学习模式）")
    try:
        response = requests.post(
            f"{API_BASE}/travel/plan?learning_mode=true",
            headers=get_auth_headers(),
            json={
                "text_input": "想带孩子去杭州西湖玩两天",
                "destination": "杭州",
                "preferences": ["亲子游", "自然风光"],
                "plan_type": "auto"
            }
        )
        data = response.json()
        has_insights = data.get("learning_insights") is not None
        
        if response.status_code == 200 and has_insights:
            print_result(True, f"状态码: {response.status_code}, 学习洞察: 已生成")
            
            insights = data.get("learning_insights", {})
            print(f"\n    📊 [学习模式分析]:")
            print(f"      决策标签: {', '.join(insights.get('decision_tags', []))}")
            
            print(f"\n      推理步骤:")
            for step in insights.get('reasoning_steps', [])[:5]:
                print(f"        {step}")
            
            print(f"\n      关键因素:")
            for key, value in insights.get('key_factors', {}).items():
                print(f"        • {key}: {value}")
            
            print(f"\n      备选方案:")
            for alt in insights.get('alternatives', []):
                print(f"        • {alt}")
        else:
            print_result(
                response.status_code == 200,
                f"状态码: {response.status_code}, 学习洞察: {'已生成' if has_insights else '未生成'}",
                data if response.status_code != 200 else None
            )
            
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_travel_planning_with_weather():
    """测试天气智能规划（双方案）"""
    print_test("POST /travel/plan - 行程规划（天气双方案）")
    try:
        response = requests.post(
            f"{API_BASE}/travel/plan",
            headers=get_auth_headers(),
            json={
                "text_input": "下周末去南京旅游",
                "destination": "南京",
                "plan_type": "both"  # 强制生成双方案
            }
        )
        data = response.json()
        has_dual = data.get("has_dual_plan", False)
        
        if response.status_code == 200:
            print_result(True, f"状态码: {response.status_code}, 双方案: {'是' if has_dual else '否'}")
            
            if data.get("weather_forecast"):
                weather = data.get("weather_forecast")
                print(f"\n    🌤️  [天气信息]:")
                print(f"      降雨概率: {weather.get('overall_rain_probability')}%")
                print(f"      天气建议: {weather.get('recommendation', '暂无')[:60]}")
            
            print(f"\n    📅 [行程方案]:")
            print(f"      当前展示: {data.get('current_plan_type')} 方案")
            print(f"      消耗Token: {data.get('tokens_used')}")
            
            if has_dual:
                print(f"      ✅ 已生成晴天和雨天双方案")
        else:
            print_result(False, f"状态码: {response.status_code}", data)
            
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_travel_with_attraction_modes():
    """测试景点推荐模式（尝鲜/普通/平衡）"""
    print_test("POST /travel/plan - 测试景点推荐模式")
    
    modes = ["explorer", "normal", "balanced"]
    destinations = ["苏州", "西安", "成都"]
    
    for mode, dest in zip(modes, destinations):
        try:
            response = requests.post(
                f"{API_BASE}/travel/plan",
                headers=get_auth_headers(),
                json={
                    "text_input": f"周末去{dest}玩",
                    "destination": dest,
                    "attraction_mode": mode,
                    "preferences": ["美食", "文化"],
                    "plan_type": "auto"
                }
            )
            data = response.json()
            
            if response.status_code == 200:
                print(f"\n    ✅ {mode}模式 ({dest}): 计划ID {data.get('plan_id')}")
                print(f"       行程天数: {len(data.get('itinerary', []))}天")
            else:
                print(f"\n    ❌ {mode}模式 ({dest}): 失败")
        except Exception as e:
            print(f"\n    ❌ {mode}模式 ({dest}): {str(e)}")


def test_travel_history():
    """测试获取行程历史"""
    print_test("GET /travel/history - 获取行程历史")
    try:
        response = requests.get(
            f"{API_BASE}/travel/history?limit=5",
            headers=get_auth_headers()
        )
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}, 历史记录数: {len(data)}",
            {"history_count": len(data)}
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


# ===========================================
# 6. 模板管理模块测试
# ===========================================
def test_save_template():
    """测试保存模板"""
    print_section("6. 模板管理模块")
    
    if not plan_id:
        print("⚠️  跳过模板测试：未生成行程计划")
        return
    
    print_test("POST /templates/save - 保存模板")
    try:
        response = requests.post(
            f"{API_BASE}/templates/save",
            headers=get_auth_headers(),
            json={
                "template_name": "周末苏州游模板",
                "plan_id": plan_id
            }
        )
        data = response.json()
        
        global template_id
        if response.status_code == 200:
            template_id = data.get("template_id")
        
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}, 模板ID: {template_id}",
            data
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_get_templates():
    """测试获取模板列表"""
    print_test("GET /templates/list - 获取模板列表")
    try:
        response = requests.get(
            f"{API_BASE}/templates/list",
            headers=get_auth_headers()
        )
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}, 模板数: {len(data)}",
            {"templates_count": len(data)}
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_apply_template():
    """测试应用模板"""
    if not template_id:
        print("⚠️  跳过应用模板测试：未创建模板")
        return
    
    print_test("POST /templates/{template_id}/apply - 应用模板")
    try:
        response = requests.post(
            f"{API_BASE}/templates/{template_id}/apply",
            headers=get_auth_headers()
        )
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}",
            {
                "success": data.get("success"),
                "plan_id": data.get("plan_id"),
                "title": data.get("title")
            }
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


# ===========================================
# 主测试流程
# ===========================================
def run_all_tests():
    """运行所有测试"""
    print("\n" + "=" * 70)
    print("  智能生活助手 - 完整功能测试")
    print("=" * 70)
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"API地址: {API_BASE}")
    print("=" * 70)
    
    try:
        # 1. 健康检查
        if not test_health_check():
            print("\n❌ 健康检查失败，停止测试")
            return
        
        # 2. 认证模块
        if not test_register():
            print("\n❌ 注册失败，停止测试")
            return
        
        if not test_login():
            print("\n❌ 登录失败，停止测试")
            return
        
        # 3. 用户中心模块
        test_user_profile()
        test_update_profile()
        test_token_balance()
        test_daily_signin()
        test_token_records()
        test_user_stats()
        
        # 3.5 健康档案和卡路里追踪模块
        test_health_profile()
        test_update_health_profile()
        test_calorie_calculator()
        test_today_calories()
        test_track_calories()
        
        # 4. 智能餐饮模块（增强版）
        test_menu_recognition()
        test_menu_recognition_with_learning()
        test_menu_recognition_with_modes()
        test_menu_with_daily_status()
        test_menu_with_budget_calories()
        test_dining_history()
        
        # 5. 智能出行模块
        test_travel_planning()
        test_travel_planning_with_learning()
        test_travel_planning_with_weather()
        test_travel_with_attraction_modes()
        test_travel_history()
        
        # 6. 模板管理模块
        test_save_template()
        test_get_templates()
        test_apply_template()
        
    except KeyboardInterrupt:
        print("\n\n⚠️  测试被用户中断")
    except Exception as e:
        print(f"\n❌ 测试过程中发生错误: {str(e)}")
    
    # 测试总结
    print("\n" + "=" * 70)
    print("  测试完成")
    print("=" * 70)
    print(f"测试用户: {TEST_USER['username']}")
    print(f"用户ID: {user_id}")
    print(f"Token: {'已获取' if access_token else '未获取'}")
    print("=" * 70)


def print_usage():
    """打印使用说明"""
    print("""
使用方法:
    
    python test_all_features.py              # 运行完整测试
    python test_all_features.py --health-check   # 仅健康检查
    python test_all_features.py --verbose        # 详细输出模式
    python test_all_features.py --help           # 显示帮助信息

说明:
    - 确保后端服务已启动: cd backend && uvicorn app.main:app --reload
    - 测试图片: 将测试菜单图片命名为 test.jpg 放在项目根目录
    - API文档: http://localhost:8000/docs
    """)


if __name__ == "__main__":
    # 检查依赖
    try:
        import requests
    except ImportError:
        print("❌ 缺少依赖库 requests")
        print("请运行: pip install requests")
        sys.exit(1)
    
    # 解析命令行参数
    if "--help" in sys.argv or "-h" in sys.argv:
        print_usage()
        sys.exit(0)
    
    if "--health-check" in sys.argv:
        success = quick_health_check()
        sys.exit(0 if success else 1)
    
    # 运行完整测试
    run_all_tests()
