"""
AI 服务客户端封装
"""
import httpx
import base64
from typing import Optional, List, Dict
from app.core.config import settings


class QwenVLClient:
    """Qwen-VL-Max 视觉识别客户端"""

    def __init__(self):
        self.api_key = settings.QWEN_API_KEY
        self.api_base = settings.QWEN_API_BASE

    async def recognize_image(self, image_base64: str, prompt: str) -> str:
        """
        图像识别

        Args:
            image_base64: Base64 编码的图片
            prompt: 提示词

        Returns:
            识别结果文本
        """
        if not self.api_key:
            raise ValueError("QWEN_API_KEY 未配置")

        # 这里使用通义千问 API 格式
        # 实际使用时需要根据官方文档调整
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": "qwen-vl-max",
            "input": {
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"image": f"data:image/jpeg;base64,{image_base64}"},
                            {"text": prompt}
                        ]
                    }
                ]
            },
            "parameters": {
                "result_format": "message"
            }
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.api_base}/services/aigc/multimodal-generation/generation",
                headers=headers,
                json=payload
            )
            response.raise_for_status()
            result = response.json()

            # 解析返回结果
            return result.get("output", {}).get("choices", [{}])[0].get("message", {}).get("content", [{}])[0].get("text", "")


class DeepSeekClient:
    """DeepSeek-V3 推理客户端"""

    def __init__(self):
        self.api_key = settings.DEEPSEEK_API_KEY
        self.api_base = settings.DEEPSEEK_API_BASE

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> str:
        """
        对话补全

        Args:
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大 token 数

        Returns:
            回复文本
        """
        if not self.api_key:
            raise ValueError("DEEPSEEK_API_KEY 未配置")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": "deepseek-chat",
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.api_base}/chat/completions",
                headers=headers,
                json=payload
            )
            response.raise_for_status()
            result = response.json()

            return result["choices"][0]["message"]["content"]

    async def analyze_dishes(self, dish_names: List[str], user_allergies: Optional[List[str]] = None) -> Dict:
        """
分析菜品信息"""
        dish_block = "\n".join(f"{i + 1}. {dish}" for i, dish in enumerate(dish_names))
        allergy_text = ", ".join(user_allergies) if user_allergies else "无"

        # NOTE: Don't use an f-string containing unescaped `{}` for the JSON example.
        prompt = (
            "请分析以下菜品的详细信息：\n\n"
            f"菜品列表：\n{dish_block}\n\n"
            f"用户过敏源：{allergy_text}\n\n"
            "请提供：\n"
            "1. 每道菜的主要食材和配料\n"
            "2. 可能的过敏原（海鲜、花生、麸质、蛋奶等）\n"
            "3. 大致热量估算（kcal/份）\n"
            "4. 健康标签（低糖、低脂、高蛋白等）\n\n"
            "请以 JSON 格式返回，格式如下：\n"
            "{\n"
            '  "dishes": [\n'
            "    {\n"
            '      "name": "菜品名",\n'
            '      "ingredients": ["食材1", "食材2"],\n'
            '      "allergens": ["过敏原1"],\n'
            '      "calories": 估算热量,\n'
            '      "tags": ["标签1", "标签2"]\n'
            "    }\n"
            "  ]\n"
            "}\n"
        )

        messages = [{"role": "user", "content": prompt}]
        response = await self.chat_completion(messages, temperature=0.3)

        # 解析 JSON
        import json
        import re
        # 提取 JSON 部分
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        return {"dishes": []}


class TavilyClient:
    """Tavily AI 搜索客户端"""

    def __init__(self):
        self.api_key = settings.TAVILY_API_KEY
        self.api_base = "https://api.tavily.com"

    async def search(
        self,
        query: str,
        max_results: int = 5,
        search_depth: str = "basic"
    ) -> List[Dict]:
        """
        搜索

        Args:
            query: 搜索查询
            max_results: 最大结果数
            search_depth: 搜索深度 (basic/advanced)

        Returns:
            搜索结果列表
        """
        if not self.api_key:
            raise ValueError("TAVILY_API_KEY 未配置")

        headers = {
            "Content-Type": "application/json",
        }

        payload = {
            "api_key": self.api_key,
            "query": query,
            "max_results": max_results,
            "search_depth": search_depth,
            "include_answer": True,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self.api_base}/search",
                headers=headers,
                json=payload
            )
            response.raise_for_status()
            result = response.json()

            return result.get("results", [])

    async def search_attractions(self, destination: str) -> List[Dict]:
        """
搜索景点信息"""
        query = f"{destination} 旅游景点推荐 门票预订"
        return await self.search(query, max_results=5)
