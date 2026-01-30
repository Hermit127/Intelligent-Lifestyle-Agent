"""Pydantic Schemas"""
from app.schemas.user import (
    UserRegister,
    UserLogin,
    Token,
    UserProfile,
    UserProfileUpdate,
    TokenBalance,
    TokenRecordSchema,
    SignInResponse,
)
from app.schemas.dining import (
    DishInfo,
    AllergyWarning,
    MenuRecognitionRequest,
    MenuRecognitionResponse,
    MenuAnalysisHistory,
)
from app.schemas.travel import (
    ActivityItem,
    DayItinerary,
    TravelPlanRequest,
    TravelPlanResponse,
    TravelPlanHistory,
)
from app.schemas.map_services import (
    Location,
    Restaurant,
    RestaurantRecommendationRequest,
    RestaurantRecommendationResponse,
    Hotel,
    HotelRecommendationRequest,
    HotelRecommendationResponse,
    RoutePlanRequest,
    RoutePlanResponse,
    EmergencyServiceRequest,
    EmergencyServiceResponse,
)

__all__ = [
    # User
    "UserRegister",
    "UserLogin",
    "Token",
    "UserProfile",
    "UserProfileUpdate",
    "TokenBalance",
    "TokenRecordSchema",
    "SignInResponse",
    # Dining
    "DishInfo",
    "AllergyWarning",
    "MenuRecognitionRequest",
    "MenuRecognitionResponse",
    "MenuAnalysisHistory",
    # Travel
    "ActivityItem",
    "DayItinerary",
    "TravelPlanRequest",
    "TravelPlanResponse",
    "TravelPlanHistory",
    # Map Services
    "Location",
    "Restaurant",
    "RestaurantRecommendationRequest",
    "RestaurantRecommendationResponse",
    "Hotel",
    "HotelRecommendationRequest",
    "HotelRecommendationResponse",
    "RoutePlanRequest",
    "RoutePlanResponse",
    "EmergencyServiceRequest",
    "EmergencyServiceResponse",
]
