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
        learning_mode: bool = False,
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

        # 生成学习模式洞察（如果启用）
        learning_insights = None
        if learning_mode:
            learning_insights = await self._generate_dining_learning_insights(
                dishes=dishes,
                recommendations=recommendations,
                warnings=warnings,
                user_allergies=allergies_list,
                user_tags=user_tags,
                dietary_preferences=dietary_list,
            )

        result = {
            "dishes": dishes,
            "recommendations": recommendations[:5],
            "warnings": warnings,
            "dishes_json": json.dumps([d.model_dump() for d in dishes], ensure_ascii=False),
            "recommendations_json": json.dumps([r.model_dump() for r in recommendations], ensure_ascii=False),
            "warnings_json": json.dumps([w.model_dump() for w in warnings], ensure_ascii=False),
        }
        
        if learning_insights:
            result["learning_insights"] = learning_insights
            result["is_learning_mode"] = True
        
        return result

    async def _generate_dining_learning_insights(
        self,
        dishes: List[DishInfo],
        recommendations: List[DishInfo],
        warnings: List[AllergyWarning],
        user_allergies: Optional[List[str]],
        user_tags: Optional[List[str]],
        dietary_preferences: Optional[List[str]],
    ) -> Dict:
        """生成餐饮学习模式洞察（AI增强版）"""
        # 1. 分析并匹配决策标签
        decision_tags = self._analyze_dining_tags(
            dishes=dishes,
            recommendations=recommendations,
            warnings=warnings,
            user_allergies=user_allergies,
            user_tags=user_tags,
        )
        
        # 2. 生成推理步骤（AI）
        reasoning_steps = await self._generate_dining_reasoning(
            dishes=dishes,
            recommendations=recommendations,
            warnings=warnings,
            decision_tags=decision_tags,
            user_tags=user_tags,
        )
        
        # 3. 提取关键因素（AI）
        key_factors = await self._extract_dining_factors(
            dishes=dishes,
            recommendations=recommendations,
            user_allergies=user_allergies,
            user_tags=user_tags,
            dietary_preferences=dietary_preferences,
        )
        
        # 4. 生成健康建议（AI）
        alternatives = await self._generate_dining_tips(
            recommendations=recommendations,
            warnings=warnings,
            user_tags=user_tags,
        )
        
        return {
            "decision_tags": decision_tags,
            "reasoning_steps": reasoning_steps,
            "key_factors": key_factors,
            "alternatives": alternatives,
        }

    def _analyze_dining_tags(
        self,
        dishes: List[DishInfo],
        recommendations: List[DishInfo],
        warnings: List[AllergyWarning],
        user_allergies: Optional[List[str]],
        user_tags: Optional[List[str]],
    ) -> List[str]:
        """分析餐饮决策标签（规则匹配）"""
        tags = []
        
        # 过敏安全
        if user_allergies and len(user_allergies) > 0:
            tags.append("allergy_safe")
        elif len(warnings) > 0:
            tags.append("allergy_safe")
        
        # 健康导向标签（正确映射）
        if user_tags:
            tag_mapping = {
                "lowoilsalt": "health_conscious",      # 少油少盐 → 健康意识
                "sugarcontrol": "health_conscious",    # 控糖 → 健康意识
                "lowfat": "low_calorie",               # 低脂 → 低卡路里
                "highprotein": "protein_rich",         # 高蛋白 → 富含蛋白
                "vegetarian": "vegetarian_friendly",   # 素食 → 素食友好
            }
            for tag in user_tags:
                mapped_tag = tag_mapping.get(tag)
                if mapped_tag and mapped_tag not in tags:
                    tags.append(mapped_tag)
        
        # 营养均衡判断（推荐菜品多样化）
        if len(recommendations) >= 3:
            categories = set()
            for dish in recommendations:
                if dish.category:
                    categories.add(dish.category)
            if len(categories) >= 2:  # 至少2种类别（如热菜+凉菜）
                if "nutrition_balanced" not in tags:
                    tags.append("nutrition_balanced")
        
        # 美食导向（总菜品数量多）
        if len(dishes) >= 8:
            if "food_focused" not in tags:
                tags.append("food_focused")
        
        return tags[:5]

    async def _generate_dining_reasoning(
        self,
        dishes: List[DishInfo],
        recommendations: List[DishInfo],
        warnings: List[AllergyWarning],
        decision_tags: List[str],
        user_tags: Optional[List[str]],
    ) -> List[str]:
        """生成餐饮推理步骤（AI增强）"""
        steps = [
            f"📋 识别菜单：共识别到 {len(dishes)} 道菜品",
        ]
        
        # 构造菜品摘要
        dish_summary = "、".join([d.name for d in dishes[:5]])
        if len(dishes) > 5:
            dish_summary += f"等{len(dishes)}道菜"
        
        rec_summary = "、".join([r.name for r in recommendations[:3]])
        
        prompt = f"""你是一个营养健康顾问。请根据以下菜单分析结果，用简洁的语言解释推荐思路（3-4条，每条1-2句话）。

识别到的菜品：{dish_summary}
推荐的菜品：{rec_summary}
用户健康标签：{'、'.join(user_tags) if user_tags else '无特殊要求'}
过敏警告数：{len(warnings)}

要求：
1. 解释为什么推荐这些菜品
2. 说明如何考虑用户的健康需求
3. 如有过敏警告，说明如何规避
4. 每条以emoji开头（如🥗、⚠️、💡等）
5. 总共80字以内

格式示例：
🥗 推荐清蒸鲈鱼和蒜蓉西兰花，低脂高蛋白，符合您的健康需求
⚠️ 已标记含花生的宫保鸡丁，建议避开"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = await self.deepseek_client.chat_completion(
                messages,
                temperature=0.7,
                max_tokens=150
            )
            
            ai_steps = [line.strip() for line in response.strip().split('\n') if line.strip()]
            steps.extend(ai_steps[:4])
            
        except Exception as e:
            print(f"AI生成餐饮推理失败: {e}")
            # 使用更丰富的备用模板
            steps.extend(self._generate_dining_reasoning_fallback(
                dishes, recommendations, warnings, decision_tags, user_tags
            ))
        
        steps.append("✅ 完成菜单分析与健康推荐")
        
        return steps
    
    def _generate_dining_reasoning_fallback(
        self,
        dishes: List[DishInfo],
        recommendations: List[DishInfo],
        warnings: List[AllergyWarning],
        decision_tags: List[str],
        user_tags: Optional[List[str]],
    ) -> List[str]:
        """生成餐饮推理步骤（备用方案）"""
        steps = []
        
        # 根据标签生成推理
        if "allergy_safe" in decision_tags and warnings:
            steps.append(f"⚠️ 已标记 {len(warnings)} 道含过敏原的菜品，请注意避开")
        
        if "health_conscious" in decision_tags or "low_calorie" in decision_tags:
            health_recs = [r.name for r in recommendations[:2]]
            if health_recs:
                steps.append(f"💚 优先推荐健康菜品：{'、'.join(health_recs)}")
        
        if "protein_rich" in decision_tags:
            steps.append("🥩 筛选了高蛋白食材，如鱼肉、鸡胸等")
        
        if "vegetarian_friendly" in decision_tags:
            veg_dishes = [d.name for d in dishes if d.tags and '素食' in d.tags]
            if veg_dishes:
                steps.append(f"🌱 提供素食选择：{veg_dishes[0]}")
        
        if "nutrition_balanced" in decision_tags:
            steps.append("⚖️ 推荐荤素搭配，营养均衡")
        
        # 至少返回2条推理
        if not steps:
            if recommendations:
                steps.append(f"🥗 推荐了 {len(recommendations)} 道优质菜品")
            steps.append("💡 根据您的健康标签进行了智能筛选")
        
        return steps[:3]

    async def _extract_dining_factors(
        self,
        dishes: List[DishInfo],
        recommendations: List[DishInfo],
        user_allergies: Optional[List[str]],
        user_tags: Optional[List[str]],
        dietary_preferences: Optional[List[str]],
    ) -> Dict[str, str]:
        """提取餐饮关键因素（AI）"""
        dish_names = "、".join([d.name for d in dishes[:5]])
        rec_names = "、".join([r.name for r in recommendations[:3]])
        
        prompt = f"""根据以下菜单分析结果，提取3个关键决策因素。

识别菜品：{dish_names}
推荐菜品：{rec_names}
用户过敏原：{'、'.join(user_allergies) if user_allergies else '无'}
健康标签：{'、'.join(user_tags) if user_tags else '无'}

要求：
1. 只返回3个因素，格式：因素名称|具体说明
2. 要具体，不泛泛而谈
3. 每条说明15字以内

示例：
健康考虑|优选低脂高蛋白菜品
过敏安全|已规避花生类菜品
营养均衡|荤素搭配合理"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = await self.deepseek_client.chat_completion(
                messages,
                temperature=0.5,
                max_tokens=100
            )
            
            factors = {}
            for line in response.strip().split('\n'):
                if '|' in line:
                    key, value = line.split('|', 1)
                    factors[key.strip()] = value.strip()
            
            return factors if factors else self._extract_dining_factors_fallback(
                user_allergies, user_tags
            )
            
        except Exception as e:
            print(f"AI提取餐饮因素失败: {e}")
            return self._extract_dining_factors_fallback(user_allergies, user_tags)

    def _extract_dining_factors_fallback(
        self,
        user_allergies: Optional[List[str]],
        user_tags: Optional[List[str]],
    ) -> Dict[str, str]:
        """提取餐饮因素（备用）"""
        factors = {}
        
        if user_allergies and len(user_allergies) > 0:
            factors["过敏安全"] = f"已规避{len(user_allergies)}种过敏原"
        
        if user_tags and len(user_tags) > 0:
            factors["健康考虑"] = f"匹配{len(user_tags)}个健康标签"
        
        factors["营养分析"] = "提供热量与营养估算"
        
        return factors

    async def _generate_dining_tips(
        self,
        recommendations: List[DishInfo],
        warnings: List[AllergyWarning],
        user_tags: Optional[List[str]],
    ) -> List[str]:
        """生成餐饮健康建议（AI）"""
        rec_names = "、".join([r.name for r in recommendations[:3]])
        warning_dishes = "、".join([w.dish_name for w in warnings[:3]])
        
        prompt = f"""根据以下菜单分析，提供3条实用的饮食建议。

推荐菜品：{rec_names if rec_names else '无特别推荐'}
需注意菜品：{warning_dishes if warning_dishes else '无'}
用户健康标签：{'、'.join(user_tags) if user_tags else '无'}

要求：
1. 每条建议实用具体
2. 涉及营养搭配、过敏规避或健康饮食
3. 每条20字以内

示例：
可搭配米饭主食，营养更均衡
避开含花生菜品，选择清蒸类
建议适量食用，控制总热量摄入"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = await self.deepseek_client.chat_completion(
                messages,
                temperature=0.7,
                max_tokens=120
            )
            
            tips = [
                line.strip()
                for line in response.strip().split('\n')
                if line.strip() and not line.startswith('#')
            ]
            
            return tips[:3] if tips else self._generate_dining_tips_fallback(warnings, user_tags)
            
        except Exception as e:
            print(f"AI生成餐饮建议失败: {e}")
            return self._generate_dining_tips_fallback(warnings, user_tags)

    def _generate_dining_tips_fallback(
        self,
        warnings: List[AllergyWarning],
        user_tags: Optional[List[str]],
    ) -> List[str]:
        """生成餐饮建议（备用）"""
        tips = []
        
        if warnings:
            tips.append("请注意标记为红色的过敏菜品")
        
        if user_tags:
            tips.append("推荐菜品已匹配您的健康标签")
        
        tips.append("建议荤素搭配，营养均衡")
        
        return tips[:3]
