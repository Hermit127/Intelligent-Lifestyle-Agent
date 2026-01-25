"""
餐饮相关 Schema
"""
from datetime import datetime
from typing import Optional, List, Dict
from pydantic import BaseModel, Field
from app.schemas.learning import LearningInsights


class NutritionEstimate(BaseModel):
    """营养学估算（仅供参考）"""

    calories_kcal_range: Optional[List[int]] = None  # [min, max]
    calories_per_100g: Optional[int] = None  # 每100g卡路里
    macros_g: Optional[Dict[str, float]] = None  # protein_g, fat_g, carbs_g
    sugar_g_range: Optional[List[float]] = None
    sodium_mg_range: Optional[List[int]] = None


# ===== 菜品识别 =====
class DishInfo(BaseModel):
    """菜品信息"""
    name: str
    category: Optional[str] = None
    price: Optional[str] = None
    description: Optional[str] = None
    estimated_calories: Optional[float] = None  # 兼容旧字段（kcal/份）
    estimated_calories_range: Optional[List[int]] = None  # [min, max]
    nutrition: Optional[NutritionEstimate] = None
    ingredients: Optional[List[str]] = None
    allergens: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    recommendation_reason: Optional[str] = None
    recommendation_score: Optional[float] = None


class AllergyWarning(BaseModel):
    """过敏警告"""
    dish_name: str
    allergens: List[str]
    severity: str = "high"  # high, medium, low
    highlight: str = "red"  # red/orange/yellow/none
    message: Optional[str] = None


class MenuRecognitionRequest(BaseModel):
    """菜单识别请求"""
    image_base64: str = Field(..., description="Base64编码的图片")
    user_tags: Optional[List[str]] = None  # 用户选择的健康标签
    
    # 新增：推荐模式
    recommendation_mode: str = "balanced"  # explorer/recommended/balanced
    
    # 新增：当天状态
    daily_status: Optional[List[str]] = None  # 如：["生病", "训练日"]
    mood: Optional[str] = None
    energy_level: Optional[int] = None  # 1-10
    
    # 新增：预算和热量管理
    meal_budget: Optional[int] = None  # 本餐预算（元）
    target_calories: Optional[int] = None  # 本餐目标卡路里


class MenuRecognitionResponse(BaseModel):
    """菜单识别响应"""
    success: bool
    dishes: List[DishInfo]
    recommendations: List[DishInfo]
    allergy_warnings: List[AllergyWarning]
    tokens_used: int
    remaining_balance: int
    calorie_disclaimer: str = "热量与营养数据为模型估算，仅供参考。"
    
    # 新增：推荐分析
    recommendation_reason: Optional[str] = None  # 推荐原因说明
    
    # 新增：预算和热量摘要
    budget_summary: Optional[Dict] = None  # 预算分析
    calorie_summary: Optional[Dict] = None  # 卡路里分析
    
    # 学习模式相关
    learning_insights: Optional[LearningInsights] = None
    is_learning_mode: bool = False


# ===== 菜单分析历史 =====
class MenuAnalysisHistory(BaseModel):
    """菜单分析历史"""
    id: int
    dishes: List[DishInfo]
    recommendations: List[DishInfo]
    allergy_warnings: List[AllergyWarning]
    tokens_used: int
    created_at: datetime
    
    class Config:
        from_attributes = True
