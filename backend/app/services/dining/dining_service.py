"""
智能餐饮服务
"""
import json
from typing import Optional, List, Dict
from app.services.user.ai_client import QwenVLClient, DeepSeekClient
from app.schemas.dining import DishInfo, AllergyWarning, NutritionEstimate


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
        dietary_preferences: Optional[str] = None,
        learning_mode: bool = False,
        daily_status: Optional[Dict] = None,
        recommendation_mode: str = "balanced",
        meal_budget: Optional[int] = None,
        target_calories: Optional[int] = None,
    ) -> Dict:
        """
        识别菜单并分析

        Args:
            image_base64: 菜单图片 Base64
            user_allergies: 用户过敏源（JSON字符串）
            user_tags: 用户健康标签
            dietary_preferences: 饮食偏好（JSON字符串）
            learning_mode: 是否启用学习模式
            daily_status: 当天状态
            recommendation_mode: 推荐模式（explorer/recommended/balanced）
            meal_budget: 本餐预算
            target_calories: 本餐目标卡路里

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

        # Step 2: 解析用户偏好和过敏源
        allergies_list = None
        if user_allergies:
            try:
                allergies_list = json.loads(user_allergies)
            except (json.JSONDecodeError, TypeError):
                allergies_list = None
        
        preferences_list = None
        if dietary_preferences:
            try:
                preferences_list = json.loads(dietary_preferences)
            except (json.JSONDecodeError, TypeError):
                preferences_list = None

        # Step 3: 使用 DeepSeek 分析菜品（增强版）
        try:
            analysis = await self.deepseek_client.analyze_dishes_enhanced(
                dish_names=dish_names,
                allergies=allergies_list,
                preferences=preferences_list,
                daily_status=daily_status,
                include_calories_per_100g=True,  # 新增：返回每100g卡路里
            )
        except Exception as e:
            print(f"DeepSeek 调用失败: {e}")
            # 模拟返回
            analysis = self._mock_analysis(dish_names, allergies_list)

        # Step 4: 生成推荐和警告
        dishes = []
        recommendations = []
        warnings = []

        def _norm(n: str) -> str:
            return "".join((n or "").split())

        norm_map = {_norm(k): v for k, v in (analysis or {}).items() if isinstance(k, str) and isinstance(v, dict)}

        for name in dish_names:
            dish_data = norm_map.get(_norm(name), {})
            
            # 获取卡路里,如果为None则使用智能估算
            calories = dish_data.get("calories")
            if calories is None or calories == 0:
                calories = self._estimate_calories_by_name(name)
                print(f"⚠️ {name} 卡路里为空,使用智能估算: {calories}千卡")
            
            # 构建营养估算信息
            nutrition = None
            calories_per_100g = dish_data.get("calories_per_100g")
            if calories_per_100g:
                nutrition = NutritionEstimate(
                    calories_per_100g=calories_per_100g,
                    macros_g=dish_data.get("macros_g", {}),
                )
            elif calories:
                # 如果没有100g数据,根据总卡路里估算
                nutrition = NutritionEstimate(
                    calories_per_100g=int(calories / 2),  # 假设一份约200g
                    macros_g=dish_data.get("macros_g", {}),
                )
            
            dish = DishInfo(
                name=name,
                price=dish_prices.get(name),
                ingredients=dish_data.get("ingredients", []),
                allergens=dish_data.get("allergens", []),
                estimated_calories=calories,  # 使用处理后的卡路里
                nutrition=nutrition,
                tags=dish_data.get("tags", []),
                recommendation_score=dish_data.get("score", 0.5),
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

        # Step 5: 根据模式生成推荐
        recommendations = self._generate_recommendations(
            dishes=dishes,
            mode=recommendation_mode,
            user_tags=user_tags,
            preferences=preferences_list,
            daily_status=daily_status,
            target_calories=target_calories,
            meal_budget=meal_budget,
        )
        
        # Step 6: 生成预算和热量摘要
        budget_summary = None
        if meal_budget:
            budget_summary = self._calculate_budget_summary(
                recommendations=recommendations,
                budget=meal_budget,
            )
        
        calorie_summary = None
        if target_calories:
            calorie_summary = self._calculate_calorie_summary(
                recommendations=recommendations,
                target=target_calories,
            )
        
        # Step 7: 生成推荐原因
        recommendation_reason = self._generate_recommendation_reason(
            mode=recommendation_mode,
            daily_status=daily_status,
            preferences=preferences_list,
        )

        return {
            "dishes": dishes,
            "recommendations": recommendations[:5],
            "warnings": warnings,
            "recommendation_reason": recommendation_reason,
            "budget_summary": budget_summary,
            "calorie_summary": calorie_summary,
            "dishes_json": json.dumps([d.model_dump() for d in dishes], ensure_ascii=False),
            "recommendations_json": json.dumps([r.model_dump() for r in recommendations], ensure_ascii=False),
            "warnings_json": json.dumps([w.model_dump() for w in warnings], ensure_ascii=False),
        }

    def _mock_analysis(self, dish_names: List[str], allergies: Optional[List[str]]) -> Dict:
        """
模拟分析结果（用于开发测试）
带有更多常见菜品的卡路里数据
"""
        # 基础菜品卡路里数据库
        mock_data = {
            # 肉类
            "宫保鸡丁": {"ingredients": ["鸡肉", "花生"], "allergens": ["花生"], "calories": 380, "calories_per_100g": 190, "macros_g": {"protein": 22, "carbs": 15, "fat": 26}, "tags": ["高蛋白"], "score": 0.7},
            "红烧肉": {"ingredients": ["猪肉"], "allergens": [], "calories": 550, "calories_per_100g": 275, "macros_g": {"protein": 18, "carbs": 12, "fat": 45}, "tags": ["高脂"], "score": 0.5},
            "糖醋里脊": {"ingredients": ["猪肉"], "allergens": [], "calories": 420, "calories_per_100g": 210, "macros_g": {"protein": 20, "carbs": 28, "fat": 24}, "tags": ["高糖"], "score": 0.6},
            "水煮肉片": {"ingredients": ["猪肉", "辣椒"], "allergens": [], "calories": 480, "calories_per_100g": 240, "macros_g": {"protein": 24, "carbs": 8, "fat": 38}, "tags": ["辣", "高蛋白"], "score": 0.65},
            "回锅肉": {"ingredients": ["猪肉", "青椒"], "allergens": [], "calories": 520, "calories_per_100g": 260, "macros_g": {"protein": 22, "carbs": 15, "fat": 40}, "tags": ["川菜"], "score": 0.6},
            "鱼香肉丝": {"ingredients": ["猪肉"], "allergens": [], "calories": 350, "calories_per_100g": 175, "macros_g": {"protein": 18, "carbs": 22, "fat": 20}, "tags": ["川菜"], "score": 0.7},
            
            # 海鲜类
            "清蒸鲈鱼": {"ingredients": ["鲈鱼"], "allergens": ["海鲜"], "calories": 200, "calories_per_100g": 100, "macros_g": {"protein": 24, "carbs": 0, "fat": 8}, "tags": ["低脂", "高蛋白"], "score": 0.9},
            "水煮鱼": {"ingredients": ["鱼肉", "辣椒"], "allergens": ["海鲜"], "calories": 320, "calories_per_100g": 160, "macros_g": {"protein": 26, "carbs": 5, "fat": 22}, "tags": ["辣", "高蛋白"], "score": 0.75},
            "麻辣香锅": {"ingredients": ["多种食材"], "allergens": ["海鲜"], "calories": 650, "calories_per_100g": 325, "macros_g": {"protein": 28, "carbs": 35, "fat": 42}, "tags": ["辣", "高热量"], "score": 0.5},
            
            # 豆制品
            "麻婆豆腐": {"ingredients": ["豆腐", "牛肉末"], "allergens": ["豆类"], "calories": 220, "calories_per_100g": 110, "macros_g": {"protein": 14, "carbs": 10, "fat": 14}, "tags": ["高蛋白"], "score": 0.8},
            "家常豆腐": {"ingredients": ["豆腐"], "allergens": ["豆类"], "calories": 180, "calories_per_100g": 90, "macros_g": {"protein": 12, "carbs": 8, "fat": 12}, "tags": ["素食友好"], "score": 0.8},
            
            # 蔬菜类
            "蒜蓉西兰花": {"ingredients": ["西兰花", "大蒜"], "allergens": [], "calories": 80, "calories_per_100g": 40, "macros_g": {"protein": 4, "carbs": 8, "fat": 3}, "tags": ["素食", "低脂"], "score": 0.95},
            "清炒时蔬": {"ingredients": ["蔬菜"], "allergens": [], "calories": 60, "calories_per_100g": 30, "macros_g": {"protein": 2, "carbs": 8, "fat": 2}, "tags": ["素食", "低脂"], "score": 0.95},
            "西红柿炒蛋": {"ingredients": ["西红柿", "鸡蛋"], "allergens": ["蛋类"], "calories": 180, "calories_per_100g": 90, "macros_g": {"protein": 10, "carbs": 12, "fat": 10}, "tags": ["家常"], "score": 0.85},
            "地三鲜": {"ingredients": ["茄子", "土豆", "青椒"], "allergens": [], "calories": 280, "calories_per_100g": 140, "macros_g": {"protein": 4, "carbs": 35, "fat": 15}, "tags": ["素食"], "score": 0.7},
            
            # 主食类
            "米饭": {"ingredients": ["大米"], "allergens": [], "calories": 150, "calories_per_100g": 116, "macros_g": {"protein": 3, "carbs": 34, "fat": 0.3}, "tags": ["主食"], "score": 0.8},
            "炒饭": {"ingredients": ["米饭", "蛋", "蔬菜"], "allergens": ["蛋类"], "calories": 280, "calories_per_100g": 140, "macros_g": {"protein": 8, "carbs": 42, "fat": 10}, "tags": ["主食"], "score": 0.7},
            "面条": {"ingredients": ["面粉"], "allergens": ["麸质"], "calories": 300, "calories_per_100g": 150, "macros_g": {"protein": 10, "carbs": 58, "fat": 2}, "tags": ["主食"], "score": 0.75},
            "馒头": {"ingredients": ["面粉"], "allergens": ["麸质"], "calories": 220, "calories_per_100g": 220, "macros_g": {"protein": 7, "carbs": 47, "fat": 1}, "tags": ["主食"], "score": 0.8},
        }

        out: Dict[str, Dict] = {}
        for name in dish_names:
            if name in mock_data:
                out[name] = mock_data[name]
            else:
                # 根据菜品名称智能猜测卡路里
                calories = self._estimate_calories_by_name(name)
                out[name] = {
                    "ingredients": ["待分析"],
                    "allergens": [],
                    "calories": calories,
                    "calories_per_100g": int(calories / 2),
                    "macros_g": {"protein": 10, "carbs": 15, "fat": 12},
                    "tags": [],
                    "score": 0.5,
                }

        return out
    
    def _estimate_calories_by_name(self, dish_name: str) -> int:
        """
        根据菜品名称智能估算卡路里
        """
        name_lower = dish_name.lower()
        
        # 关键词匹配规则
        if any(k in name_lower for k in ["炸", "油炸", "酥", "锅包"]):
            return 550  # 油炸类
        elif any(k in name_lower for k in ["肉", "排骨", "牛", "羊"]):
            return 420  # 肉类
        elif any(k in name_lower for k in ["鱼", "虾", "蟹", "海鲜"]):
            return 250  # 海鲜类
        elif any(k in name_lower for k in ["鸡", "鸭", "鹅"]):
            return 350  # 禽类
        elif any(k in name_lower for k in ["豆腐", "豆"]):
            return 180  # 豆制品
        elif any(k in name_lower for k in ["菜", "笋", "瓜", "茄", "椒", "芹"]):
            return 80   # 蔬菜类
        elif any(k in name_lower for k in ["饭", "面", "粥", "馒头", "包子"]):
            return 200  # 主食类
        elif any(k in name_lower for k in ["汤", "羹"]):
            return 120  # 汤类
        else:
            return 250  # 默认值
    
    def _generate_recommendations(
        self,
        dishes: List[DishInfo],
        mode: str,
        user_tags: Optional[List[str]],
        preferences: Optional[List[str]],
        daily_status: Optional[Dict],
        target_calories: Optional[int],
        meal_budget: Optional[int],
    ) -> List[DishInfo]:
        """
        根据模式生成推荐
        
        Args:
            dishes: 所有菜品
            mode: 推荐模式（explorer/recommended/balanced）
            user_tags: 用户标签
            preferences: 用户偏好
            daily_status: 当天状态
            target_calories: 目标卡路里
            meal_budget: 预算
            
        Returns:
            推荐菜品列表
        """
        scored_dishes = []
        
        for dish in dishes:
            score = dish.recommendation_score or 0.5
            
            # 根据模式调整分数
            if mode == "explorer":
                # 尝鲜模式：偏好不常见的菜品
                if "创新" in (dish.tags or []) or "特色" in (dish.tags or []):
                    score += 0.2
                if "家常" in (dish.tags or []):
                    score -= 0.1
            elif mode == "recommended":
                # 推荐模式：严格根据用户偏好
                if preferences:
                    for pref in preferences:
                        if pref in (dish.tags or []):
                            score += 0.15
                if user_tags:
                    for tag in user_tags:
                        if tag in (dish.tags or []):
                            score += 0.15
            else:  # balanced
                # 平衡模式：综合考虑
                if preferences:
                    for pref in preferences:
                        if pref in (dish.tags or []):
                            score += 0.1
                if user_tags:
                    for tag in user_tags:
                        if tag in (dish.tags or []):
                            score += 0.1
            
            # 根据当天状态调整
            if daily_status and daily_status.get("status_list"):
                status_list = daily_status["status_list"]
                
                if "生病" in status_list:
                    # 生病时推荐清淡易消化的
                    if any(tag in (dish.tags or []) for tag in ["清淡", "易消化", "低脂"]):
                        score += 0.2
                
                if "训练日" in status_list:
                    # 训练日推荐高蛋白
                    if "高蛋白" in (dish.tags or []):
                        score += 0.25
                
                if "熬夜" in status_list or "工作繁忙" in status_list:
                    # 熬夜或工作繁忙推荐补充能量
                    if "高能量" in (dish.tags or []) or "补充体力" in (dish.tags or []):
                        score += 0.2
                
                if "聚餐" in status_list:
                    # 聚餐推荐特色菜
                    if "特色" in (dish.tags or []) or "招牌" in (dish.tags or []):
                        score += 0.15
            
            # 根据卡路里目标调整
            if target_calories and dish.estimated_calories:
                # 单个菜品最好不超过目标的40%
                if dish.estimated_calories <= target_calories * 0.4:
                    score += 0.1
                elif dish.estimated_calories > target_calories * 0.6:
                    score -= 0.2
            
            # 根据预算调整
            if meal_budget and dish.price:
                try:
                    price_value = int(''.join(filter(str.isdigit, dish.price)))
                    # 单个菜品最好不超过预算的50%
                    if price_value <= meal_budget * 0.5:
                        score += 0.05
                    elif price_value > meal_budget * 0.7:
                        score -= 0.15
                except (ValueError, TypeError):
                    pass
            
            scored_dishes.append((dish, score))
        
        # 按分数排序
        scored_dishes.sort(key=lambda x: x[1], reverse=True)
        
        return [dish for dish, score in scored_dishes]
    
    def _calculate_budget_summary(
        self,
        recommendations: List[DishInfo],
        budget: int,
    ) -> Dict:
        """
        计算预算摘要
        
        Args:
            recommendations: 推荐菜品
            budget: 预算
            
        Returns:
            预算摘要
        """
        total_price = 0
        items = []
        
        for dish in recommendations[:5]:
            if dish.price:
                try:
                    price_value = int(''.join(filter(str.isdigit, dish.price)))
                    total_price += price_value
                    items.append({
                        "name": dish.name,
                        "price": price_value,
                    })
                except (ValueError, TypeError):
                    pass
        
        remaining = budget - total_price
        within_budget = remaining >= 0
        
        return {
            "budget": budget,
            "estimated_cost": total_price,
            "remaining": remaining,
            "within_budget": within_budget,
            "message": "预算内" if within_budget else f"超出预算{abs(remaining)}元",
            "items": items,
        }
    
    def _calculate_calorie_summary(
        self,
        recommendations: List[DishInfo],
        target: int,
    ) -> Dict:
        """
        计算卡路里摘要
        
        Args:
            recommendations: 推荐菜品
            target: 目标卡路里
            
        Returns:
            卡路里摘要
        """
        total_calories = 0
        items = []
        
        for dish in recommendations[:5]:
            if dish.estimated_calories:
                total_calories += dish.estimated_calories
                items.append({
                    "name": dish.name,
                    "calories": dish.estimated_calories,
                    "calories_per_100g": dish.nutrition.calories_per_100g if dish.nutrition else None,
                })
        
        remaining = target - total_calories
        within_target = remaining >= 0
        percentage = int((total_calories / target) * 100) if target > 0 else 0
        
        return {
            "target": target,
            "estimated_total": total_calories,
            "remaining": remaining,
            "within_target": within_target,
            "percentage": percentage,
            "message": f"目标内（{percentage}%）" if within_target else f"超出目标{abs(remaining)}千卡",
            "items": items,
        }
    
    def _generate_recommendation_reason(
        self,
        mode: str,
        daily_status: Optional[Dict],
        preferences: Optional[List[str]],
    ) -> str:
        """
        生成推荐原因说明
        
        Args:
            mode: 推荐模式
            daily_status: 当天状态
            preferences: 用户偏好
            
        Returns:
            推荐原因
        """
        reasons = []
        
        # 模式说明
        if mode == "explorer":
            reasons.append("🔍 尝鲜模式：为您推荐特色和创新菜品")
        elif mode == "recommended":
            reasons.append("👤 推荐模式：严格根据您的偏好推荐")
        else:
            reasons.append("⚖️ 平衡模式：综合考虑口味和营养平衡")
        
        # 根据状态添加说明
        if daily_status and daily_status.get("status_list"):
            status_list = daily_status["status_list"]
            
            if "生病" in status_list:
                reasons.append("💊 考虑到您今天身体不适，推荐清淡易消化的菜品")
            
            if "训练日" in status_list:
                reasons.append("💪 训练日菜单：增加高蛋白食物帮助恢复")
            
            if "熬夜" in status_list or "工作繁忙" in status_list:
                reasons.append("⚡ 补充能量：推荐营养丰富的菜品")
            
            if "聚餐" in status_list:
                reasons.append("🎉 聚餐场合：推荐特色招牌菜")
            
            if "考试" in status_list:
                reasons.append("📚 考试期间：推荐补脑健康菜品")
        
        # 根据偏好添加说明
        if preferences:
            pref_str = "、".join(preferences[:3])
            reasons.append(f"✨ 根据您的偏好：{pref_str}")
        
        return "\n".join(reasons)
