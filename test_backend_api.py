"""
智能生活助手 - 后端API综合测试脚本
测试所有后端功能，包括认证、用户中心、餐饮、出行等模块

运行方法：
1. 确保后端服务已启动: cd backend && uvicorn app.main:app --reload
2. 运行测试: python test_backend_api.py
"""

import requests
import json
import base64
import time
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
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def print_test(test_name: str):
    """打印测试名称"""
    print(f"\n[测试] {test_name}")


def print_result(success: bool, message: str, data: Optional[Dict] = None):
    """打印测试结果"""
    status = "✅ 成功" if success else "❌ 失败"
    print(f"{status}: {message}")
    if data:
        print(f"响应数据: {json.dumps(data, ensure_ascii=False, indent=2)}")


def get_auth_headers() -> Dict:
    """获取认证头"""
    if not access_token:
        raise ValueError("未获取到access_token，请先登录")
    return {"Authorization": f"Bearer {access_token}"}


def create_test_image_base64() -> str:
    """创建测试图片的base64编码"""
    # 1x1像素的PNG图片
    png_data = (
        b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
        b'\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00'
        b'\x01\x00\x00\x05\x00\x01\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82'
    )
    return base64.b64encode(png_data).decode('utf-8')


# ===========================================
# 1. 健康检查和根路径
# ===========================================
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
    
    print_test("GET /health - 健康检查")
    try:
        response = requests.get(f"{BASE_URL}/health")
        data = response.json()
        print_result(
            response.status_code == 200 and data.get("status") == "healthy",
            f"状态码: {response.status_code}, 服务状态: {data.get('status')}",
            data
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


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
# 4. 智能餐饮模块测试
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
                "image_base64": create_test_image_base64(),
                "user_tags": ["高蛋白", "低糖"]
            }
        )
        data = response.json()
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}, 识别菜品数: {len(data.get('dishes', []))}",
            {
                "success": data.get("success"),
                "dishes_count": len(data.get("dishes", [])),
                "has_warnings": len(data.get("allergy_warnings", [])) > 0,
                "tokens_used": data.get("tokens_used")
            }
        )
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
                "image_base64": create_test_image_base64(),
                "user_tags": ["高蛋白", "低卡路里"]
            }
        )
        data = response.json()
        has_insights = data.get("learning_insights") is not None
        print_result(
            response.status_code == 200 and has_insights,
            f"状态码: {response.status_code}, 学习洞察: {'已生成' if has_insights else '未生成'}",
            {
                "success": data.get("success"),
                "is_learning_mode": data.get("is_learning_mode"),
                "has_learning_insights": has_insights,
                "decision_tags": data.get("learning_insights", {}).get("decision_tags", []) if has_insights else []
            }
        )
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
        print_result(
            response.status_code == 200 and has_insights,
            f"状态码: {response.status_code}, 学习洞察: {'已生成' if has_insights else '未生成'}",
            {
                "success": data.get("success"),
                "is_learning_mode": data.get("is_learning_mode"),
                "has_learning_insights": has_insights,
                "decision_tags": data.get("learning_insights", {}).get("decision_tags", []) if has_insights else []
            }
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


def test_travel_planning_with_weather():
    """测试天气智能规划"""
    print_test("POST /travel/plan - 行程规划（天气双方案）")
    try:
        response = requests.post(
            f"{API_BASE}/travel/plan",
            headers=get_auth_headers(),
            json={
                "text_input": "下周末去南京旅游",
                "destination": "南京",
                "plan_type": "both"  # 生成双方案
            }
        )
        data = response.json()
        has_dual = data.get("has_dual_plan", False)
        print_result(
            response.status_code == 200,
            f"状态码: {response.status_code}, 双方案: {'是' if has_dual else '否'}",
            {
                "success": data.get("success"),
                "has_dual_plan": has_dual,
                "current_plan_type": data.get("current_plan_type"),
                "weather_forecast": data.get("weather_forecast", {}).get("overall_rain_probability") if data.get("weather_forecast") else None,
                "tokens_used": data.get("tokens_used")
            }
        )
    except Exception as e:
        print_result(False, f"请求失败: {str(e)}")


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
    print("\n" + "=" * 60)
    print("  智能生活助手 - 后端API综合测试")
    print("=" * 60)
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"API地址: {API_BASE}")
    print("=" * 60)
    
    try:
        # 1. 健康检查
        test_health_check()
        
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
        
        # 4. 智能餐饮模块
        test_menu_recognition()
        test_menu_recognition_with_learning()
        test_dining_history()
        
        # 5. 智能出行模块
        test_travel_planning()
        test_travel_planning_with_learning()
        test_travel_planning_with_weather()
        test_travel_history()
        
        # 6. 模板管理模块
        test_save_template()
        test_get_templates()
        test_apply_template()
        
    except Exception as e:
        print(f"\n❌ 测试过程中发生错误: {str(e)}")
    
    # 测试总结
    print("\n" + "=" * 60)
    print("  测试完成")
    print("=" * 60)
    print(f"测试用户: {TEST_USER['username']}")
    print(f"用户ID: {user_id}")
    print(f"Token: {'已获取' if access_token else '未获取'}")
    print("=" * 60)


if __name__ == "__main__":
    # 检查依赖
    try:
        import requests
    except ImportError:
        print("❌ 缺少依赖库 requests")
        print("请运行: pip install requests")
        exit(1)
    
    # 运行测试
    run_all_tests()
