"""智能餐饮服务

This module hosts the `DiningService` used by the dining endpoints.
"""

import json
from typing import Any, Dict, List, Optional

from app.schemas.dining import AllergyWarning, DishInfo, NutritionEstimate
from app.services.user.ai_client import DeepSeekClient, QwenVLClient
from app.core.config import settings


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

    @staticmethod
    def _normalize_dish_name(name: Optional[str]) -> str:
        if not isinstance(name, str):
            return ""
        cleaned = name.replace("\u3000", " ").strip()
        # Collapse whitespace to improve matching across OCR/LLM
        cleaned = " ".join(cleaned.split())
        return cleaned

    async def recognize_and_analyze(
        self,
        image_base64: str,
        user_allergies: Optional[str] = None,
        user_tags: Optional[List[str]] = None,
        dietary_preferences: Optional[str] = None,
        daily_status: Optional[Dict[str, Any]] = None,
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
            # 如果配置了 QWEN_API_KEY 但仍失败，说明是请求/权限/配额等问题。
            # 这时不应悄悄返回默认菜品，否则会误以为“识别成功”。
            print(f"Qwen-VL 调用失败: {e}")
            if settings.QWEN_API_KEY:
                raise
            menu_data = {"dishes": []}

        qwen_dishes = menu_data.get("dishes", [])
        if not qwen_dishes:
            qwen_dishes = [
                {"name": "宫保鸡丁", "price": "¥38", "category": "热菜", "description": "经典川菜"},
                {"name": "清蒸鲈鱼", "price": "¥68", "category": "热菜", "description": "鲜嫩多汁"},
            ]

        allergies_list: Optional[List[str]]
        if user_allergies:
            try:
                allergies_list = json.loads(user_allergies)
            except Exception:
                allergies_list = None
        else:
            allergies_list = None

        dietary_list: Optional[List[str]]
        if dietary_preferences:
            try:
                dietary_list = json.loads(dietary_preferences)
            except Exception:
                dietary_list = None
        else:
            dietary_list = None

        try:
            analysis_result = await self.deepseek_client.analyze_menu(
                dishes=[
                    {
                        "name": d.get("name") or "",
                        "category": d.get("category") or "",
                        "price": d.get("price") or "",
                        "description": d.get("description") or "",
                    }
                    for d in qwen_dishes
                    if isinstance(d.get("name"), str) and d.get("name")
                ],
                user_allergies=allergies_list,
                user_tags=user_tags,
                dietary_preferences=dietary_list,
                daily_status=daily_status,
            )
        except Exception as e:
            print(f"DeepSeek 调用失败: {e}")
            # DeepSeek 已配置但调用失败时，不要静默吞掉，否则上层会误以为“模型没返回字段”。
            if settings.DEEPSEEK_API_KEY:
                raise
            analysis_result = {"dishes": [], "recommendations": []}

        analysis_map = {
            self._normalize_dish_name(d.get("name")): d
            for d in (analysis_result.get("dishes", []) or [])
            if isinstance(d, dict) and d.get("name")
        }
        recommended_name_set = {
            self._normalize_dish_name(r.get("name"))
            for r in (analysis_result.get("recommendations") or [])
            if isinstance(r, dict) and r.get("name")
        }

        dishes: List[DishInfo] = []
        recommendations: List[DishInfo] = []
        warnings: List[AllergyWarning] = []

        for q_dish in qwen_dishes:
            name = q_dish.get("name")
            if not isinstance(name, str) or not name:
                continue
            normalized_name = self._normalize_dish_name(name)
            a_dish = analysis_map.get(normalized_name, {})

            # 补全 DeepSeek 缺省字段，避免下游看到 None/缺字段像“没返回”。
            if not isinstance(a_dish, dict):
                a_dish = {}
            if not isinstance(a_dish.get("ingredients"), list):
                a_dish["ingredients"] = []
            if not isinstance(a_dish.get("allergens"), list):
                a_dish["allergens"] = []
            if not isinstance(a_dish.get("tags"), list):
                a_dish["tags"] = []

            nutrition_obj: Optional[NutritionEstimate] = None
            nutrition = a_dish.get("nutrition")
            if isinstance(nutrition, dict):
                nutrition_obj = NutritionEstimate(
                    calories_kcal_range=nutrition.get("calories_kcal_range"),
                    macros_g=nutrition.get("macros_g"),
                    sugar_g_range=nutrition.get("sugar_g_range"),
                    sodium_mg_range=nutrition.get("sodium_mg_range"),
                )

            estimated_calories = a_dish.get("calories")
            if estimated_calories is None and nutrition_obj and nutrition_obj.calories_kcal_range:
                try:
                    lo, hi = nutrition_obj.calories_kcal_range
                    estimated_calories = (float(lo) + float(hi)) / 2.0
                except Exception:
                    estimated_calories = None

            dish_info = DishInfo(
                name=name,
                category=q_dish.get("category"),
                price=q_dish.get("price"),
                description=q_dish.get("description"),
                ingredients=a_dish.get("ingredients", []),
                allergens=a_dish.get("allergens", []),
                estimated_calories=estimated_calories,
                estimated_calories_range=(nutrition_obj.calories_kcal_range if nutrition_obj else None),
                nutrition=nutrition_obj,
                tags=a_dish.get("tags", []),
                recommendation_reason=a_dish.get("recommendation_reason"),
                recommendation_score=a_dish.get("recommendation_score"),
            )
            dishes.append(dish_info)

            if allergies_list and dish_info.allergens:
                matched_allergens = [a for a in dish_info.allergens if a in allergies_list]
                if matched_allergens:
                    warnings.append(
                        AllergyWarning(
                            dish_name=dish_info.name,
                            allergens=matched_allergens,
                            severity="high",
                            highlight="red",
                            message=(
                                a_dish.get("warning_message")
                                or f"命中用户过敏原：{', '.join(matched_allergens)}，请勿食用或与商家确认成分。"
                            ),
                        )
                    )

            # Prefer model-ranked recommendations; fallback to tag match.
            if normalized_name in recommended_name_set:
                recommendations.append(dish_info)
            elif user_tags and dish_info.tags:
                if any(tag in dish_info.tags for tag in user_tags):
                    recommendations.append(dish_info)

        if not recommendations and dishes:
            recommendations = sorted(dishes, key=lambda d: (d.recommendation_score or 0.0), reverse=True)[:3]

        return {
            "dishes": dishes,
            "recommendations": recommendations[:5],
            "warnings": warnings,
            "dishes_json": json.dumps([d.model_dump() for d in dishes], ensure_ascii=False),
            "recommendations_json": json.dumps([r.model_dump() for r in recommendations], ensure_ascii=False),
            "warnings_json": json.dumps([w.model_dump() for w in warnings], ensure_ascii=False),
        }
