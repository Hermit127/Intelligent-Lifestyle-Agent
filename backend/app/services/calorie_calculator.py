"""
卡路里计算器服务
"""
import json
import re
from datetime import date
from typing import Any, Dict, List, Optional

from app.services.user.ai_client import DeepSeekClient


class CalorieCalculator:
    """卡路里计算器"""
    
    # 活动水平系数
    ACTIVITY_MULTIPLIERS = {
        "sedentary": 1.2,  # 久坐（很少或没有运动）
        "light": 1.375,  # 轻度活动（每周运动1-3天）
        "moderate": 1.55,  # 中度活动（每周运动3-5天）
        "active": 1.725,  # 高度活动（每周运动6-7天）
        "very_active": 1.9,  # 非常活跃（每天运动，体力劳动）
    }
    
    ACTIVITY_DESCRIPTIONS = {
        "sedentary": "久坐：办公室工作，很少运动",
        "light": "轻度活动：每周运动1-3天",
        "moderate": "中度活动：每周运动3-5天",
        "active": "高度活动：每周运动6-7天",
        "very_active": "非常活跃：每天运动或体力劳动",
    }
    
    @staticmethod
    def calculate_bmr(weight_kg: int, height_cm: int, age: int, gender: str) -> int:
        """
        计算基础代谢率（BMR）- 使用Mifflin-St Jeor公式
        
        Args:
            weight_kg: 体重（公斤）
            height_cm: 身高（厘米）
            age: 年龄
            gender: 性别（male/female）
            
        Returns:
            基础代谢率（千卡/天）
        """
        if gender.lower() == "male":
            bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
        else:  # female
            bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age - 161
        
        return int(bmr)
    
    @staticmethod
    def calculate_tdee(bmr: int, activity_level: str) -> int:
        """
        计算总日消耗（TDEE）
        
        Args:
            bmr: 基础代谢率
            activity_level: 活动水平
            
        Returns:
            总日消耗（千卡/天）
        """
        multiplier = CalorieCalculator.ACTIVITY_MULTIPLIERS.get(activity_level, 1.2)
        return int(bmr * multiplier)
    
    @staticmethod
    def calculate_bmi(weight_kg: int, height_cm: int) -> float:
        """
        计算BMI（身体质量指数）
        
        Args:
            weight_kg: 体重（公斤）
            height_cm: 身高（厘米）
            
        Returns:
            BMI值
        """
        height_m = height_cm / 100
        bmi = weight_kg / (height_m ** 2)
        return round(bmi, 1)
    
    @staticmethod
    def get_bmi_category(bmi: float) -> str:
        """
        获取BMI分类
        
        Args:
            bmi: BMI值
            
        Returns:
            体重分类
        """
        if bmi < 18.5:
            return "偏瘦"
        elif bmi < 24:
            return "正常"
        elif bmi < 28:
            return "偏胖"
        else:
            return "肥胖"
    
    @staticmethod
    def get_recommended_calories(tdee: int) -> Dict[str, int]:
        """
        获取推荐卡路里摄入
        
        Args:
            tdee: 总日消耗
            
        Returns:
            推荐卡路里字典（减重/维持/增重）
        """
        return {
            "weight_loss": int(tdee * 0.8),  # 减重：-20%
            "maintenance": tdee,  # 维持体重
            "weight_gain": int(tdee * 1.1),  # 增重：+10%
        }
    
    @staticmethod
    def calculate_age(birth_date: date) -> int:
        """
        计算年龄
        
        Args:
            birth_date: 出生日期
            
        Returns:
            年龄
        """
        today = date.today()
        age = today.year - birth_date.year
        
        # 检查是否已过生日
        if (today.month, today.day) < (birth_date.month, birth_date.day):
            age -= 1
        
        return age
    
    @staticmethod
    def get_full_profile(
        weight_kg: int,
        height_cm: int,
        gender: str,
        age: int,
        activity_level: str,
        goal: Optional[str] = None,
        health_goals: Optional[List[str]] = None,
        medical_conditions: Optional[List[str]] = None,
        dietary_preferences: Optional[List[str]] = None,
        sleep_hours: Optional[float] = None,
        exercise_days_per_week: Optional[int] = None,
        stress_level: Optional[str] = None,
    ) -> Dict:
        """
        获取完整的健康档案计算结果
        
        Args:
            weight_kg: 体重
            height_cm: 身高
            gender: 性别
            age: 年龄
            activity_level: 活动水平
            
        Returns:
            完整的计算结果
        """
        bmr = CalorieCalculator.calculate_bmr(weight_kg, height_cm, age, gender)
        tdee = CalorieCalculator.calculate_tdee(bmr, activity_level)
        bmi = CalorieCalculator.calculate_bmi(weight_kg, height_cm)
        bmi_category = CalorieCalculator.get_bmi_category(bmi)
        recommended_calories = CalorieCalculator.get_recommended_calories(tdee)
        activity_description = CalorieCalculator.ACTIVITY_DESCRIPTIONS.get(
            activity_level, "未知活动水平"
        )
        body_fat_estimate = CalorieCalculator.calculate_body_fat_estimate(
            bmi=bmi,
            age=age,
            gender=gender,
        )
        ideal_weight_range = CalorieCalculator.calculate_ideal_weight_range(height_cm)
        nutrition_targets = CalorieCalculator.get_daily_nutrition_targets(
            weight_kg=weight_kg,
            tdee=tdee,
            goal=goal,
        )
        lifestyle_targets = CalorieCalculator.get_lifestyle_targets(
            age=age,
            activity_level=activity_level,
            goal=goal,
            sleep_hours=sleep_hours,
            exercise_days_per_week=exercise_days_per_week,
            stress_level=stress_level,
        )
        recommended_macros = CalorieCalculator.get_macro_plan(
            tdee=tdee,
            weight_kg=weight_kg,
        )
        
        return {
            "bmr": bmr,
            "tdee": tdee,
            "bmi": bmi,
            "bmi_category": bmi_category,
            "recommended_calories": recommended_calories,
            "activity_description": activity_description,
            "body_fat_estimate": body_fat_estimate,
            "ideal_weight_range": ideal_weight_range,
            "nutrition_targets": nutrition_targets,
            "lifestyle_targets": lifestyle_targets,
            "recommended_macros": recommended_macros,
            "ai_summary": None,
            "ai_suggestions": CalorieCalculator._default_suggestions(
                bmi_category=bmi_category,
                goal=goal,
                health_goals=health_goals,
                medical_conditions=medical_conditions,
                dietary_preferences=dietary_preferences,
            ),
        }

    @staticmethod
    def calculate_body_fat_estimate(bmi: float, age: int, gender: str) -> float:
        sex = 1 if str(gender).lower() == "male" else 0
        value = 1.2 * bmi + 0.23 * age - 10.8 * sex - 5.4
        return round(max(5.0, min(value, 55.0)), 1)

    @staticmethod
    def calculate_ideal_weight_range(height_cm: int) -> Dict[str, float]:
        height_m = height_cm / 100
        low = 18.5 * (height_m ** 2)
        high = 23.9 * (height_m ** 2)
        return {
            "min_kg": round(low, 1),
            "max_kg": round(high, 1),
        }

    @staticmethod
    def get_daily_nutrition_targets(weight_kg: int, tdee: int, goal: Optional[str]) -> Dict[str, float]:
        goal_key = (goal or "maintenance").strip().lower()
        protein_per_kg = 1.8 if goal_key == "weight_loss" else 1.6 if goal_key == "maintenance" else 1.9
        protein_g = round(weight_kg * protein_per_kg, 1)

        fat_ratio = 0.27 if goal_key == "weight_loss" else 0.30
        fat_g = round((tdee * fat_ratio) / 9, 1)

        carbs_kcal = tdee - (protein_g * 4 + fat_g * 9)
        carbs_g = round(max(0.0, carbs_kcal / 4), 1)

        return {
            "protein_g": protein_g,
            "carbs_g": carbs_g,
            "fat_g": fat_g,
            "fiber_g": round(max(25.0, tdee / 1000 * 14), 1),
            "sodium_mg": 2000.0,
            "sugar_g": 50.0,
            "water_ml": float(max(1600, int(weight_kg * 35))),
        }

    @staticmethod
    def get_lifestyle_targets(
        age: int,
        activity_level: str,
        goal: Optional[str],
        sleep_hours: Optional[float],
        exercise_days_per_week: Optional[int],
        stress_level: Optional[str],
    ) -> Dict[str, Any]:
        sleep_target = "8-10h" if age <= 17 else "7-9h" if age <= 64 else "7-8h"

        goal_key = (goal or "maintenance").strip().lower()
        weekly_exercise = 180 if goal_key == "weight_loss" else 150 if goal_key == "maintenance" else 210
        if activity_level in ("sedentary", "light"):
            steps = 9000
        elif activity_level == "moderate":
            steps = 8000
        else:
            steps = 7000

        if (stress_level or "").lower() == "high":
            sleep_target = "8-9h"

        return {
            "sleep_hours_target": sleep_target,
            "exercise_minutes_per_week": weekly_exercise,
            "steps_per_day": steps,
            "current_sleep_hours": sleep_hours,
            "current_exercise_days_per_week": exercise_days_per_week,
        }

    @staticmethod
    def get_macro_plan(tdee: int, weight_kg: int) -> Dict[str, Dict[str, float]]:
        goals = {
            "weight_loss": int(tdee * 0.8),
            "maintenance": tdee,
            "weight_gain": int(tdee * 1.1),
        }

        def _calc(target_kcal: int, protein_factor: float, fat_ratio: float) -> Dict[str, float]:
            protein = round(weight_kg * protein_factor, 1)
            fat = round((target_kcal * fat_ratio) / 9, 1)
            carbs = round(max(0.0, (target_kcal - protein * 4 - fat * 9) / 4), 1)
            return {
                "calories": float(target_kcal),
                "protein_g": protein,
                "carbs_g": carbs,
                "fat_g": fat,
            }

        return {
            "weight_loss": _calc(goals["weight_loss"], 1.8, 0.27),
            "maintenance": _calc(goals["maintenance"], 1.6, 0.30),
            "weight_gain": _calc(goals["weight_gain"], 1.9, 0.28),
        }

    @staticmethod
    def _default_suggestions(
        *,
        bmi_category: str,
        goal: Optional[str],
        health_goals: Optional[List[str]],
        medical_conditions: Optional[List[str]],
        dietary_preferences: Optional[List[str]],
    ) -> List[str]:
        tips: List[str] = []
        if bmi_category in ("偏胖", "肥胖"):
            tips.append("优先控制精制糖和夜宵频率，每周保持至少150分钟中等强度运动。")
        if bmi_category == "偏瘦":
            tips.append("在保证蛋白质的前提下增加优质碳水，训练后补充加餐。")
        if (goal or "").lower() == "weight_loss":
            tips.append("建议每天热量赤字控制在300-500kcal，避免过度节食导致代谢下降。")
        if health_goals and any("控糖" in item for item in health_goals):
            tips.append("主食建议粗细搭配，优先低GI食物并分散到三餐。")
        if medical_conditions:
            tips.append("存在基础疾病时请优先遵医嘱，以下建议仅供日常管理参考。")
        if dietary_preferences and any("低盐" in item for item in dietary_preferences):
            tips.append("建议日钠控制在2g以内，外卖优先选择少盐并减少汤汁摄入。")
        if not tips:
            tips.append("优先保证规律作息、充足饮水和稳定运动频率。")
        return tips[:5]

    @staticmethod
    def _extract_json_object(text: str) -> Optional[Dict[str, Any]]:
        content = (text or "").strip()
        if not content:
            return None
        try:
            parsed = json.loads(content)
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            pass

        match = re.search(r"\{[\s\S]*\}", content)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None

    @staticmethod
    async def enrich_with_ai_guidance(
        profile: Dict[str, Any],
        request_payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        """调用主力LLM生成更全面的健康建议，失败时回退到规则建议。"""
        client = DeepSeekClient()

        prompt = {
            "task": "根据用户健康计算结果给出可执行健康建议",
            "requirements": [
                "输出中文",
                "给出营养重点(蛋白质/碳水/脂肪/纤维/钠/糖)",
                "给出睡眠建议和运动建议",
                "给出3-6条清晰建议",
                "必须是JSON，字段: summary,suggestions",
            ],
            "input": {
                "request": request_payload,
                "profile": {
                    "bmi": profile.get("bmi"),
                    "bmi_category": profile.get("bmi_category"),
                    "tdee": profile.get("tdee"),
                    "nutrition_targets": profile.get("nutrition_targets"),
                    "lifestyle_targets": profile.get("lifestyle_targets"),
                },
            },
            "example": {
                "summary": "总体健康建议摘要",
                "suggestions": ["建议1", "建议2", "建议3"],
            },
        }

        try:
            response = await client.chat_completion(
                messages=[
                    {"role": "system", "content": "你是专业营养与运动健康顾问。"},
                    {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
                ],
                temperature=0.3,
                max_tokens=450,
            )
            parsed = CalorieCalculator._extract_json_object(response)
            if parsed:
                summary = str(parsed.get("summary") or "").strip()
                suggestions = parsed.get("suggestions") or []
                if isinstance(suggestions, list):
                    profile["ai_suggestions"] = [str(item).strip() for item in suggestions if str(item).strip()]
                if summary:
                    profile["ai_summary"] = summary
        except Exception:
            pass

        if not profile.get("ai_summary"):
            profile["ai_summary"] = "已基于你的身体指标、活动水平和目标生成健康建议，请优先保持稳定作息、合理饮食与规律运动。"
        if not profile.get("ai_suggestions"):
            profile["ai_suggestions"] = CalorieCalculator._default_suggestions(
                bmi_category=str(profile.get("bmi_category") or ""),
                goal=request_payload.get("goal"),
                health_goals=request_payload.get("health_goals") or [],
                medical_conditions=request_payload.get("medical_conditions") or [],
                dietary_preferences=request_payload.get("dietary_preferences") or [],
            )

        return profile
