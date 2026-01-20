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
            # DashScope 也接受该头；同时发送可提升兼容性
            "X-DashScope-Api-Key": self.api_key,
            "Content-Type": "application/json",
        }

        image_payload = image_base64.strip()
        # Accept either a full data URL or raw base64.
        if not image_payload.startswith("data:image/"):
            image_payload = f"data:image/jpeg;base64,{image_payload}"

        payload = {
            "model": "qwen-vl-max",
            "input": {
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"image": image_payload},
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
            try:
                response = await client.post(
                    f"{self.api_base}/services/aigc/multimodal-generation/generation",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
            except httpx.HTTPStatusError as e:
                body = ""
                try:
                    body = e.response.text
                except Exception:
                    body = "(no response body)"
                raise ValueError(f"Qwen API HTTP {e.response.status_code}: {body}") from e
            except httpx.RequestError as e:
                raise ValueError(f"Qwen API request error: {str(e)}") from e

            result = response.json()

            # 解析返回结果（兼容不同返回结构）
            content = (
                result.get("output", {})
                .get("choices", [{}])[0]
                .get("message", {})
                .get("content", [])
            )
            if isinstance(content, list) and content:
                first = content[0]
                if isinstance(first, dict):
                    return first.get("text", "") or ""
            if isinstance(content, str):
                return content
            return ""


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


    async def analyze_menu(
        self,
        dishes: List[Dict[str, str]],
        user_allergies: Optional[List[str]] = None,
        user_tags: Optional[List[str]] = None,
        dietary_preferences: Optional[List[str]] = None,
    ) -> Dict:
        """结合用户档案对菜单做营养/过敏原/推荐分析。

        返回严格 JSON（无 markdown），用于后端合并到结构化响应。
        """

        allergy_text = ", ".join(user_allergies) if user_allergies else "无"
        tag_text = ", ".join(user_tags) if user_tags else "无"
        pref_text = ", ".join(dietary_preferences) if dietary_preferences else "无"

        # Provide menu context (name/category/price/description) to improve reasoning.
        dish_lines: List[str] = []
        for i, d in enumerate(dishes):
            name = (d.get("name") or "").strip()
            if not name:
                continue
            category = (d.get("category") or "").strip()
            price = (d.get("price") or "").strip()
            desc = (d.get("description") or "").strip()
            dish_lines.append(
                f"{i + 1}. 名称: {name} | 分类: {category or '未知'} | 价格: {price or '未知'} | 描述: {desc or '无'}"
            )
        dish_block = "\n".join(dish_lines) if dish_lines else "(无菜品)"

        prompt = (
            "你是一个餐饮健康助手，需要在不泄露用户隐私的前提下给出建议。\n"
            "请严格遵守：只输出一个 JSON 对象（不要 Markdown、不要代码块、不要解释文字）。\n\n"
            "【用户隐私档案（仅用于内部判断，不要逐字复述到输出）】\n"
            f"- 用户过敏原: {allergy_text}\n"
            f"- 健康标签偏好: {tag_text}\n"
            f"- 饮食偏好/忌口: {pref_text}\n\n"
            "【菜单菜品】\n"
            f"{dish_block}\n\n"
            "【你需要产出】\n"
            "1) 对每道菜推断：主要食材/配料（ingredients，尽量具体）、可能过敏原（allergens）\n"
            "2) 营养估算：热量区间 calories_kcal_range=[min,max]（整数），以及可选 macros_g={protein_g,fat_g,carbs_g}、sodium_mg_range、sugar_g_range\n"
            "3) 结合用户过敏原与健康标签，给出推荐分数 recommendation_score (0-1) 与推荐理由 recommendation_reason（1-2 句）\n"
            "4) 过敏风险：如果命中用户过敏原，必须给出 warning_severity=high 且 highlight=red，并写 warning_message（简短明确）\n"
            "5) 在 recommendations 输出 3-5 道最适合的菜（按 score 降序），每项给 name、reason、calories_kcal_range\n\n"
            "【输出 JSON 结构（必须完全一致，不可增删顶层字段）】\n"
            "{\n"
            "  \"dishes\": [\n"
            "    {\n"
            "      \"name\": \"\",\n"
            "      \"ingredients\": [],\n"
            "      \"allergens\": [],\n"
            "      \"tags\": [],\n"
            "      \"nutrition\": {\n"
            "        \"calories_kcal_range\": [0, 0],\n"
            "        \"macros_g\": {\"protein_g\": 0, \"fat_g\": 0, \"carbs_g\": 0},\n"
            "        \"sodium_mg_range\": [0, 0],\n"
            "        \"sugar_g_range\": [0, 0]\n"
            "      },\n"
            "      \"recommendation_score\": 0.0,\n"
            "      \"recommendation_reason\": \"\",\n"
            "      \"warning_severity\": \"none\",\n"
            "      \"highlight\": \"none\",\n"
            "      \"warning_message\": \"\"\n"
            "    }\n"
            "  ],\n"
            "  \"recommendations\": [\n"
            "    {\"name\": \"\", \"reason\": \"\", \"calories_kcal_range\": [0, 0]}\n"
            "  ]\n"
            "}\n"
        )

        messages = [{"role": "user", "content": prompt}]
        response = await self.chat_completion(messages, temperature=0.2)

        import json
        import re

        json_match = re.search(r"\{.*\}", response, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        return {"dishes": [], "recommendations": []}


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
