"""
智能餐饮服务
"""
import json
from typing import Optional, List, Dict
from app.services.user.ai_client import QwenVLClient, DeepSeekClient
from app.schemas.dining import DishInfo, AllergyWarning


class DiningService:
    """
餐饮助手服务
"""

    def __init__(self):
        self.qwen_client = QwenVLClient()
        self.deepseek_client = DeepSeekClient()

    async def recognize_and_analyze(
        self,
        image_base64: str,
        user_allergies: Optional[str] = None,
        user_tags: Optional[List[str]] = None,
    ) -> Dict:
        """
        识别菜单并分析

        Args:
            image_base64: 菜单图片 Base64
            user_allergies: 用户过敏源（JSON字符串）
            user_tags: 用户健康标签

        Returns:
            分析结果
        """
        # Step 1: 使用 Qwen-VL 识别菜单
        ocr_prompt = """
请识别这张菜单图片中的所有菜品名称和价格。

请按照以下格式返回：
菜品名称1 | 价格1
菜品名称2 | 价格2
...
"""

        try:
            ocr_result = await self.qwen_client.recognize_image(image_base64, ocr_prompt)
        except Exception as e:
            # 如果API未配置，返回模拟数据
            print(f"Qwen-VL 调用失败: {e}")
            ocr_result = "宫保鸡丁 | 38元\n麻婆豆腐 | 28元\n清蒸鲈鱼 | 68元\n蒜蓉西兰花 | 18元"

        # 解析识别结果
        dish_names: List[str] = []
        dish_prices: Dict[str, str] = {}
        for line in ocr_result.split('\n'):
            if '|' in line:
                parts = [p.strip() for p in line.split('|', 1)]
                name = parts[0] if parts else ""
                price = parts[1] if len(parts) > 1 else ""
                if name:
                    dish_names.append(name)
                    if price:
                        dish_prices[name] = price

        # Step 2: 使用 DeepSeek 分析菜品
        allergies_list = None
        if user_allergies:
            try:
                allergies_list = json.loads(user_allergies)
            except:
                allergies_list = None

        try:
            analysis = await self.deepseek_client.analyze_dishes_map(dish_names, allergies_list)
        except Exception as e:
            print(f"DeepSeek 调用失败: {e}")
            # 模拟返回
            analysis = self._mock_analysis(dish_names, allergies_list)

        # Step 3: 生成推荐和警告
        dishes = []
        recommendations = []
        warnings = []

        def _norm(n: str) -> str:
            return "".join((n or "").split())

        norm_map = {_norm(k): v for k, v in (analysis or {}).items() if isinstance(k, str) and isinstance(v, dict)}

        for name in dish_names:
            dish_data = norm_map.get(_norm(name), {})
            dish = DishInfo(
                name=name,
                price=dish_prices.get(name),
                ingredients=dish_data.get("ingredients", []),
                allergens=dish_data.get("allergens", []),
                estimated_calories=dish_data.get("calories"),
                tags=dish_data.get("tags", []),
            )
            dishes.append(dish)

            # 检查过敏原
            if allergies_list and dish.allergens:
                matched_allergens = [a for a in dish.allergens if a in allergies_list]
                if matched_allergens:
                    warnings.append(AllergyWarning(
                        dish_name=dish.name,
                        allergens=matched_allergens,
                        severity="high"
                    ))

            # 根据标签推荐
            if user_tags:
                if any(tag in (dish.tags or []) for tag in user_tags):
                    recommendations.append(dish)

        # 如果没有特定标签，推荐热量适中的
        if not recommendations and dishes:
            recommendations = sorted(
                dishes,
                key=lambda d: d.estimated_calories or 500
            )[:3]

        return {
            "dishes": dishes,
            "recommendations": recommendations[:5],
            "warnings": warnings,
            "dishes_json": json.dumps([d.model_dump() for d in dishes], ensure_ascii=False),
            "recommendations_json": json.dumps([r.model_dump() for r in recommendations], ensure_ascii=False),
            "warnings_json": json.dumps([w.model_dump() for w in warnings], ensure_ascii=False),
        }

    def _mock_analysis(self, dish_names: List[str], allergies: Optional[List[str]]) -> Dict:
        """
模拟分析结果（用于开发测试）
"""
        mock_data = {
            "宫保鸡丁": {
                "ingredients": ["鸡肉", "花生", "干辣椒", "葱姜蒜"],
                "allergens": ["花生"],
                "calories": 320,
                "tags": ["高蛋白"]
            },
            "麻婆豆腐": {
                "ingredients": ["豆腐", "牛肉末", "豆瓣酱", "花椒"],
                "allergens": ["豆类"],
                "calories": 180,
                "tags": ["素食友好", "低脂"]
            },
            "清蒸鲈鱼": {
                "ingredients": ["鲈鱼", "姜", "葱", "料酒"],
                "allergens": ["海鲜"],
                "calories": 150,
                "tags": ["低脂", "高蛋白", "低糖"]
            },
            "蒜蓉西兰花": {
                "ingredients": ["西兰花", "大蒜", "橄榄油"],
                "allergens": [],
                "calories": 80,
                "tags": ["素食", "低糖", "低脂"]
            }
        }

        out: Dict[str, Dict] = {}
        for name in dish_names:
            if name in mock_data:
                out[name] = mock_data[name]
            else:
                out[name] = {
                    "ingredients": ["待分析"],
                    "allergens": [],
                    "calories": 250,
                    "tags": [],
                }

        return out
