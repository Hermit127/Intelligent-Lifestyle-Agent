"""
餐饮相关 Schema
"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.constants.modes import UnifiedMode
from app.schemas.common.planning import PlanningPayload
from app.schemas.common.reasoning import ReasoningPayload
from app.schemas.learning import LearningInsights


class NutritionEstimate(BaseModel):
    """营养学估算（仅供参考）"""

    calories_kcal_range: Optional[List[int]] = None  # [min, max]
    calories_per_100g: Optional[int] = None  # 每100g卡路里
    macros_g: Optional[Dict[str, float]] = None  # protein_g, fat_g, carbs_g
    sugar_g_range: Optional[List[float]] = None
    sodium_mg_range: Optional[List[int]] = None
    fiber_g: Optional[float] = None


class RecommendationScoreBreakdown(BaseModel):
    taste_score: float = 0
    health_score: float = 0
    calorie_fit_score: float = 0
    budget_fit_score: float = 0
    diversity_score: float = 0
    novelty_score: float = 0
    safety_score: float = 0
    total_score: float = 0


class DishExplanation(BaseModel):
    why_recommended: Optional[str] = None
    health_considerations: List[str] = Field(default_factory=list)
    why_not_higher_ranked: Optional[str] = None
    better_alternative_if_any: Optional[str] = None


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
    score_breakdown: Optional[RecommendationScoreBreakdown] = None
    explanation: Optional[DishExplanation] = None
    why_recommended: Optional[str] = None
    health_considerations: List[str] = Field(default_factory=list)
    why_not_higher_ranked: Optional[str] = None
    better_alternative_if_any: Optional[str] = None
    filtered_out: bool = False
    filter_reasons: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AllergyWarning(BaseModel):
    """过敏警告"""
    dish_name: str
    allergens: List[str]
    severity: str = "high"  # high, medium, low
    highlight: str = "red"  # red/orange/yellow/none
    message: Optional[str] = None
    blocked: bool = False
    rule_type: Optional[str] = None


class MenuRecognitionRequest(BaseModel):
    """菜单识别请求"""
    image_base64: str = Field(..., description="Base64编码的图片")
    user_tags: Optional[List[str]] = None  # 用户选择的健康标签

    # 统一模式
    mode: Optional[str] = "standard"  # conservative/standard/exploratory
    recommendation_mode: Optional[str] = None  # 兼容旧参数：explorer/recommended/balanced

    # 新增：当天状态
    daily_status: Optional[List[str]] = None  # 如：["生病", "训练日"]
    mood: Optional[str] = None
    energy_level: Optional[int] = None  # 1-10

    # 新增：预算和热量管理
    meal_budget: Optional[int] = None  # 本餐预算（元）
    target_calories: Optional[int] = None  # 本餐目标卡路里
    forbidden_items: Optional[List[str]] = None
    weather_context: Optional[Dict[str, Any]] = None


class MenuRecognitionResponse(BaseModel):
    """菜单识别响应"""
    protocol_version: str = "v1"
    success: bool
    mode: UnifiedMode
    planning: PlanningPayload
    reasoning: ReasoningPayload
    dishes: List[DishInfo]
    recommendations: List[DishInfo]
    allergy_warnings: List[AllergyWarning]
    blocked_dishes: List[DishInfo] = Field(default_factory=list)
    tokens_used: int
    remaining_balance: int
    calorie_disclaimer: str = "热量与营养数据为模型估算，仅供参考。"

    # 兼容旧字段
    recommendation_reason: Optional[str] = None  # 推荐原因说明

    budget_summary: Optional[Dict] = None  # 预算分析
    calorie_summary: Optional[Dict] = None  # 卡路里分析
    nutrition_constraints: Optional[Dict[str, Any]] = None
    meal_logging_preview: Optional[Dict[str, Any]] = None

    learning_insights: Optional[LearningInsights] = None
    is_learning_mode: bool = False


class FoodPhotoAnalysisRequest(BaseModel):
    """食物实拍分析请求"""

    image_base64: str = Field(..., description="Base64编码的食物图片")
    question: Optional[str] = Field(
        default="请估计这道食物的主要成分、营养来源和合理价格",
        description="用户追加问题",
    )
    currency: str = Field(default="CNY", description="价格币种，默认人民币")


class FoodPhotoItemEstimate(BaseModel):
    """单个食物项估计"""

    food_name: str
    estimated_ingredients: List[str] = Field(default_factory=list)
    nutrition_sources: Dict[str, List[str]] = Field(default_factory=dict)
    estimated_price_range: List[float] = Field(default_factory=list)  # [min, max]
    currency: str = "CNY"
    confidence: float = 0.0
    notes: Optional[str] = None


class FoodPhotoAnalysisResponse(BaseModel):
    """食物实拍分析响应"""

    success: bool
    question: Optional[str] = None
    items: List[FoodPhotoItemEstimate] = Field(default_factory=list)
    scene_summary: Optional[str] = None
    tokens_used: int
    remaining_balance: int
    disclaimer: str = "该结果由视觉模型估算，仅供参考，实际成分与价格请以商家信息为准。"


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
