import os
import json
import base64
import dashscope
from http import HTTPStatus
from typing import Dict, Any, Optional

# 配置 API KEY (建议在环境变量中设置，这里为了演示直接赋值)
#dashscope.api_key = "sk-326918771505490b95636fb3975bfc0b"  # <--- 请替换这里

class MockUserAccount:
    """
    模拟用户账户系统 (对应 FR-3.4 和 FR-4.3)
    """
    def __init__(self, username, balance=500):
        self.username = username
        self.token_balance = balance

    def check_balance(self, cost):
        return self.token_balance >= cost

    def deduct_tokens(self, cost):
        if self.check_balance(cost):
            self.token_balance -= cost
            return True
        return False

class SmartDiningAssistant:
    """
    智能餐饮助手核心逻辑 (对应 FR-2.1)
    """
    def __init__(self):
        # 指定模型版本，Qwen-VL-Max 是目前通义千问视觉能力最强的版本
        self.model = "qwen3-vl-flash" 
        
    def _encode_image_to_base64(self, image_path: str) -> str:
        """
        辅助函数：将本地图片转换为 Base64 格式，以便 API 调用
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"找不到文件: {image_path}")
            
        with open(image_path, "rb") as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
            # 根据文件扩展名判断 mime type (这里简单处理，实际可更严谨)
            ext = os.path.splitext(image_path)[1].lower()
            mime_type = "image/png" if ext == ".png" else "image/jpeg"
            return f"data:{mime_type};base64,{encoded_string}"

    def extract_json_from_response(self, text: str) -> Dict[str, Any]:
        """
        辅助函数：从模型返回的文本中提取并解析 JSON
        """
        try:
            # 1. 尝试直接解析
            return json.loads(text)
        except json.JSONDecodeError:
            # 2. 如果模型还是加了 Markdown 标记 (```json ... ```)，进行清洗
            clean_text = text.strip()
            if clean_text.startswith("```json"):
                clean_text = clean_text[7:]
            if clean_text.startswith("```"):
                clean_text = clean_text[3:]
            if clean_text.endswith("```"):
                clean_text = clean_text[:-3]
            
            try:
                return json.loads(clean_text)
            except json.JSONDecodeError:
                print(f"解析失败，原始返回内容: {text}")
                return {"error": "JSON解析失败", "raw_content": text}

    def analyze_menu(self, user: MockUserAccount, image_path: str) -> Dict[str, Any]:
        """
        核心功能：菜单识别
        """
        cost = 10  # 每次识别扣除 10 Tokens
        
        # 1. 检查余额
        if not user.check_balance(cost):
            return {
                "success": False, 
                "message": "Token余额不足，请去签到获取！", 
                "current_balance": user.token_balance
            }

        print(f"正在处理图片: {image_path}...")
        
        # 2. 准备 Prompt 和 图片数据
        prompt_content = (
            "### 任务要求（必须严格遵守）\n"
            "请分析这张菜单图片，精准识别所有菜品信息，并仅返回标准 JSON 格式数据，无任何额外内容（无开场白、无结束语、无Markdown代码块、无注释）。\n"
            "### JSON 格式规范（不可修改结构）\n"
            "{\n"
            "  \"dishes\": [\n"
            "    {\n"
            "      \"name\": \"菜品名称（与菜单完全一致）\",\n"
            "      \"category\": \"菜品分类（仅限：热菜/凉菜/主食/饮品）\",\n"
            "      \"price\": \"价格（保留原格式，如 ¥68、¥4/碗）\",\n"
            "      \"description\": \"约30字介绍，包含主要食材、口味特点、推荐理由\"\n"
            "    }\n"
            "  ]\n"
            "}\n"
            "### 格式示例（参考此结构输出）\n"
            "{\"dishes\": [{\"name\": \"不一样的酸菜鱼\", \"category\": \"热菜\", \"price\": \"¥68\", \"description\": \"酸辣开胃的酸菜鱼，鱼肉鲜嫩，汤汁浓郁，搭配酸菜提味\"}]}"
        )

        try:
            image_url = self._encode_image_to_base64(image_path)
            
            # 3. 调用 Qwen-VL-Max
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"image": image_url},
                        {"text": prompt_content}
                    ]
                }
            ]

            response = dashscope.MultiModalConversation.call(model=self.model, messages=messages)

            # 4. 处理 API 响应
            if response.status_code == HTTPStatus.OK:
                # 扣费逻辑
                user.deduct_tokens(cost)
                
                # 提取文本内容
                content = response.output.choices[0].message.content[0]['text']
                
                # 解析 JSON
                parsed_data = self.extract_json_from_response(content)
                
                return {
                    "success": True,
                    "data": parsed_data,
                    "cost": cost,
                    "remaining_balance": user.token_balance
                }
            else:
                return {
                    "success": False,
                    "message": f"API调用失败: {response.code} - {response.message}",
                    "current_balance": user.token_balance
                }

        except Exception as e:
            return {
                "success": False, 
                "message": f"系统错误: {str(e)}",
                "current_balance": user.token_balance
            }

# --- 测试代码 ---
if __name__ == "__main__":
    # 1. 创建一个测试图片 (请确保当前目录下有一张名为 menu_test.jpg 的菜单图片，或者修改此处路径)
    # 如果你没有图片，请先找一张菜单图放在脚本同级目录下
    TEST_IMAGE_PATH = "menu_test.jpg" 

    # 2. 初始化用户和助手
    current_user = MockUserAccount(username="Hermit127", balance=1200)
    assistant = SmartDiningAssistant()

    print(f"用户: {current_user.username}, 当前余额: {current_user.token_balance}")

    # 3. 执行识别 (确保文件存在)
    if os.path.exists(TEST_IMAGE_PATH):
        result = assistant.analyze_menu(current_user, TEST_IMAGE_PATH)
        
        if result['success']:
            print("-" * 30)
            print("✅ 识别成功！")
            print(f"本次消耗: {result['cost']} Tokens")
            print(f"剩余余额: {result['remaining_balance']} Tokens")
            print("-" * 30)
            
            # 打印解析后的菜品数据
            dishes = result['data'].get('dishes', [])
            for dish in dishes:
                print(f"🥘 菜名: {dish.get('name')}")
                print(f"💰 价格: {dish.get('price')}")
                print(f"🏷️ 分类: {dish.get('category')}")
                print(f"📝 介绍: {dish.get('description')}")
                print("-" * 20)
        else:
            print(f"❌ 失败: {result['message']}")
    else:
        print(f"⚠️ 请在代码同级目录下放置一张名为 '{TEST_IMAGE_PATH}' 的菜单图片进行测试。")