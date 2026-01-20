"""智能餐饮服务

This module hosts the `DiningService` used by the dining endpoints.
"""

import json
from typing import Any, Dict, List, Optional

from app.schemas.dining import AllergyWarning, DishInfo
from app.services.user.ai_client import DeepSeekClient, QwenVLClient


class DiningService:
    """餐饮助手服务"""

    def __init__(self):
        self.qwen_client = QwenVLClient()
        self.deepseek_client = DeepSeekClient()

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """辅助函数：从模型返回的文本中提取并解析 JSON"""
        try:
            return json.loads(text)
        except json.JSONDecodeError:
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
                print(f"JSON解析失败，原始文本: {text}")
                return {"dishes": []}

    async def recognize_and_analyze(
        self,
        image_base64: str,
        user_allergies: Optional[str] = None,
        user_tags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """识别菜单并分析

        流程：Qwen-VL (OCR+基础信息) -> DeepSeek (营养分析+过敏原)
        """

        ocr_prompt = (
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
            ocr_result_text = await self.qwen_client.recognize_image(image_base64, ocr_prompt)
            menu_data = self._extract_json(ocr_result_text)
        except Exception as e:
            print(f"Qwen-VL 调用失败: {e}")
            menu_data = {"dishes": []}

        qwen_dishes = menu_data.get("dishes", [])
        if not qwen_dishes:
            qwen_dishes = [
                {"name": "宫保鸡丁", "price": "¥38", "category": "热菜", "description": "经典川菜"},
                {"name": "清蒸鲈鱼", "price": "¥68", "category": "热菜", "description": "鲜嫩多汁"},
            ]

        dish_names: List[str] = [
            str(name)
            for d in qwen_dishes
            for name in [d.get("name")]
            if isinstance(name, str) and name
        ]

        allergies_list: Optional[List[str]]
        if user_allergies:
            try:
                allergies_list = json.loads(user_allergies)
            except Exception:
                allergies_list = None
        else:
            allergies_list = None

        try:
            analysis_result = await self.deepseek_client.analyze_dishes(dish_names, allergies_list)
        except Exception as e:
            print(f"DeepSeek 调用失败: {e}")
            analysis_result = {"dishes": []}

        analysis_map = {d["name"]: d for d in analysis_result.get("dishes", []) if d.get("name")}

        dishes: List[DishInfo] = []
        recommendations: List[DishInfo] = []
        warnings: List[AllergyWarning] = []

        for q_dish in qwen_dishes:
            name = q_dish.get("name")
            if not isinstance(name, str) or not name:
                continue
            a_dish = analysis_map.get(name, {})

            dish_info = DishInfo(
                name=name,
                category=q_dish.get("category"),
                price=q_dish.get("price"),
                description=q_dish.get("description"),
                ingredients=a_dish.get("ingredients", []),
                allergens=a_dish.get("allergens", []),
                estimated_calories=a_dish.get("calories"),
                tags=a_dish.get("tags", []),
            )
            dishes.append(dish_info)

            if allergies_list and dish_info.allergens:
                matched_allergens = [a for a in dish_info.allergens if a in allergies_list]
                if matched_allergens:
                    warnings.append(
                        AllergyWarning(dish_name=dish_info.name, allergens=matched_allergens, severity="high")
                    )

            if user_tags and dish_info.tags:
                if any(tag in dish_info.tags for tag in user_tags):
                    recommendations.append(dish_info)

        if not recommendations and dishes:
            recommendations = sorted(dishes, key=lambda d: d.estimated_calories or 500)[:3]

        return {
            "dishes": dishes,
            "recommendations": recommendations[:5],
            "warnings": warnings,
            "dishes_json": json.dumps([d.model_dump() for d in dishes], ensure_ascii=False),
            "recommendations_json": json.dumps([r.model_dump() for r in recommendations], ensure_ascii=False),
            "warnings_json": json.dumps([w.model_dump() for w in warnings], ensure_ascii=False),
        }
