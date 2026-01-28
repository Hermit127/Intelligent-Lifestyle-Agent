"""
旅游规划相关 Schema
"""
from datetime import datetime, date
from typing import Optional, List, Dict
from pydantic import BaseModel


# ===== 地图相关 =====
class Location(BaseModel):
    """位置坐标"""
    longitude: float  # 经度
    latitude: float  # 纬度


class Attraction(BaseModel):
    """景点信息"""
    id: Optional[str] = None
    name: str
    location: Location
    address: Optional[str] = None
    type: Optional[str] = None
    rating: Optional[str] = None
    cost: Optional[str] = None
    tel: Optional[str] = None
    visit_order: Optional[int] = None  # 游览顺序
    visit_time: Optional[str] = None  # 建议游览时间
    duration: Optional[str] = None  # 建议停留时长


class RoutePolyline(BaseModel):
    """路线折线点"""
    longitude: float
    latitude: float


class RouteSegment(BaseModel):
    """路线段"""
    from_index: int
    to_index: int
    from_name: str
    to_name: str
    distance: int  # 米
    duration: int  # 秒
    polyline: List[RoutePolyline]


class RouteInfo(BaseModel):
    """路线规划信息"""
    routes: List[RouteSegment]
    total_distance: int  # 总距离（米）
    total_duration: int  # 总时长（秒）
    attraction_order: List[str]  # 景点游览顺序


class RealTimeWeather(BaseModel):
    """实时天气信息"""
    city: str
    weather: str  # 天气现象（如"晴"、"多云"、"小雨"）
    temperature: str  # 温度
    humidity: Optional[str] = None  # 湿度
    wind_direction: Optional[str] = None  # 风向
    wind_power: Optional[str] = None  # 风力
    report_time: Optional[str] = None  # 发布时间
    rain_probability: Optional[int] = None  # 降雨概率（如果有）


class MapConfig(BaseModel):
    """地图配置"""
    center: Location  # 地图中心点
    zoom: int = 12  # 缩放级别
    markers: List[Attraction] = []  # 标记点
    route: Optional[RouteInfo] = None  # 路线信息
    weather: Optional[RealTimeWeather] = None  # 实时天气


class TimelineItem(BaseModel):
    """时间轴项"""
    time: str  # "09:00"
    title: str
    description: Optional[str] = None
    location: Optional[str] = None
    duration: Optional[str] = None  # "2小时"
    icon_type: str = "activity"  # activity/meal/transport/rest
    attraction_id: Optional[str] = None  # 关联的景点ID


class DayTimeline(BaseModel):
    """单日时间轴"""
    date: str
    day_title: str
    items: List[TimelineItem]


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
    # 新增地图相关字段
    location_coords: Optional[Location] = None  # 位置坐标
    attraction_id: Optional[str] = None  # 景点ID


class DayItinerary(BaseModel):
    """单日行程"""
    date: str  # "2025-12-21"
    day_title: str  # "第一天：苏州古城探索"
    activities: List[ActivityItem]
    weather: Optional[str] = None


class WeatherDayInfo(BaseModel):
    """单日天气信息"""
    date: str
    weather_type: str
    temperature_range: str
    rain_probability: int
    wind_level: str


class WeatherForecast(BaseModel):
    """天气预报"""
    destination: str
    forecast_days: List[WeatherDayInfo]
    overall_rain_probability: int
    recommendation: str
    has_rainy_days: bool


class TravelPlanRequest(BaseModel):
    """旅游规划请求"""
    voice_input: Optional[str] = None  # 语音转文字后的输入
    text_input: Optional[str] = None  # 直接文字输入
    destination: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    days: Optional[int] = None  # 旅游天数(优先级高于日期计算)
    preferences: Optional[List[str]] = None  # 亲子游、美食、文化等
    plan_type: Optional[str] = "auto"  # auto/sunny/rainy/both
    # 新增景点推荐模式
    attraction_mode: Optional[str] = "balanced"  # explorer/normal/balanced
    # explorer: 尝鲜模式（新景点、小众景点）
    # normal: 普通模式（根据用户偏好）
    # balanced: 平衡模式（一部分新景点一部分偏好景点）


class LearningInsights(BaseModel):
    """学习模式的洞察信息"""
    decision_tags: List[str] = []
    reasoning_steps: List[str] = []
    key_factors: Dict[str, str] = {}
    alternatives: List[str] = []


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
    
    # 天气相关
    weather_forecast: Optional[WeatherForecast] = None
    has_dual_plan: bool = False
    sunny_plan: Optional[List[DayItinerary]] = None
    rainy_plan: Optional[List[DayItinerary]] = None
    current_plan_type: str = "sunny"  # sunny/rainy
    
    # 学习模式相关
    learning_insights: Optional[LearningInsights] = None
    is_learning_mode: bool = False
    
    # 新增地图相关
    map_config: Optional[MapConfig] = None  # 地图配置
    attractions: Optional[List[Attraction]] = None  # 景点列表
    route: Optional[RouteInfo] = None  # 路线规划
    real_time_weather: Optional[RealTimeWeather] = None  # 实时天气
    
    # 新增时间轴
    timeline: Optional[List[DayTimeline]] = None  # 时间轴数据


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
