"""
卡路里计算器服务
"""
from datetime import date
from typing import Dict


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
        activity_level: str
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
        
        return {
            "bmr": bmr,
            "tdee": tdee,
            "bmi": bmi,
            "bmi_category": bmi_category,
            "recommended_calories": recommended_calories,
            "activity_description": activity_description,
        }
