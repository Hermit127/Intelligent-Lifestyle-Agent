"""
餐饮相关 Schema
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# ===== 菜品识别 =====
class DishInfo(BaseModel):
    """菜品信息"""
    name: str
    category: Optional[str] = None
    price: Optional[str] = None
    description: Optional[str] = None
    estimated_calories: Optional[float] = None
    ingredients: Optional[List[str]] = None
    allergens: Optional[List[str]] = None
    tags: Optional[List[str]] = None


class AllergyWarning(BaseModel):
    """过敏警告"""
    dish_name: str
    allergens: List[str]
    severity: str = "high"  # high, medium, low


class MenuRecognitionRequest(BaseModel):
    """菜单识别请求"""
    image_base64: str = Field(..., description="Base64编码的图片")
    user_tags: Optional[List[str]] = None  # 用户选择的健康标签


class MenuRecognitionResponse(BaseModel):
    """菜单识别响应"""
    success: bool
    dishes: List[DishInfo]
    recommendations: List[DishInfo]
    allergy_warnings: List[AllergyWarning]
    tokens_used: int
    remaining_balance: int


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
