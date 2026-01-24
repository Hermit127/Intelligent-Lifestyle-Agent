"""数据库模型"""
from app.models.user import User, TokenRecord
from app.models.dining import MenuAnalysis, Dish
from app.models.travel import TravelPlan
from app.models.template import PlanTemplate

__all__ = [
    "User",
    "TokenRecord",
    "MenuAnalysis",
    "Dish",
    "TravelPlan",
    "PlanTemplate",
]
