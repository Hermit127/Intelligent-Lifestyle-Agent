"""
旅游规划相关 Schema
"""
from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, Field


# ===== 行程规划 =====
class ActivityItem(BaseModel):
    """活动项"""
    time: str  # "09:00"
    title: str
    description: Optional[str] = None
    location: Optional[str] = None
    duration: Optional[str] = None  # "2小时"
    ticket_link: Optional[str] = None
    map_link: Optional[str] = None


class DayItinerary(BaseModel):
    """单日行程"""
    date: str  # "2025-12-21"
    day_title: str  # "第一天：苏州古城探索"
    activities: List[ActivityItem]
    weather: Optional[str] = None


class TravelPlanRequest(BaseModel):
    """旅游规划请求"""
    voice_input: Optional[str] = None  # 语音转文字后的输入
    text_input: Optional[str] = None  # 直接文字输入
    destination: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    preferences: Optional[List[str]] = None  # 亲子游、美食、文化等


class TravelPlanResponse(BaseModel):
    """旅游规划响应"""
    success: bool
    plan_id: int
    title: str
    destination: str
    itinerary: List[DayItinerary]
    weather_summary: Optional[str] = None
    route_info: Optional[str] = None
    estimated_cost: Optional[str] = None
    tips: Optional[List[str]] = None
    tokens_used: int
    remaining_balance: int


# ===== 行程历史 =====
class TravelPlanHistory(BaseModel):
    """旅游规划历史"""
    id: int
    title: str
    destination: str
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    itinerary: List[DayItinerary]
    tokens_used: int
    is_saved_locally: bool
    created_at: datetime
    
    class Config:
        from_attributes = True
