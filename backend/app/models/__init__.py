"""数据库模型"""
from app.models.user import User, TokenRecord, DailyStatusRecord
from app.models.dining import MenuAnalysis, Dish
from app.models.travel import TravelPlan
from app.models.template import PlanTemplate
from app.models.calorie_tracking import DailyCalorieRecord, MealRecord
from app.models.ai_config import UserAIConfig

__all__ = [
    "User",
    "TokenRecord",
    "DailyStatusRecord",
    "MenuAnalysis",
    "Dish",
    "TravelPlan",
    "PlanTemplate",
    "DailyCalorieRecord",
    "MealRecord",
    "UserAIConfig",
]
