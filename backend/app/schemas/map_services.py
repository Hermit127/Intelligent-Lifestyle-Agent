"""
地图服务相关 Schema
包含餐厅推荐、酒店推荐、路线规划、紧急服务等
"""
from typing import Optional, List, Dict
from pydantic import BaseModel, Field


# ===== 通用位置定义 =====
class Location(BaseModel):
    """位置坐标"""
    longitude: float  # 经度
    latitude: float  # 纬度


# ===== 餐厅推荐相关 =====
class DiningIntent(BaseModel):
    """饮食意图解析结果"""
    cuisine_type: Optional[str] = None  # 菜系类型（如"川菜"、"火锅"）
    keywords: Optional[List[str]] = None  # 关键词（如"清淡"、"重口味"）
    taste_preference: Optional[str] = None  # 口味偏好（light/heavy/normal）
    budget_range: Optional[str] = None  # 预算范围（low/medium/high）
    party_size: Optional[int] = None  # 用餐人数
    meal_time: Optional[str] = None  # 用餐时间（breakfast/lunch/dinner）
    special_requirements: Optional[List[str]] = None  # 特殊需求（如"包间"、"停车场"）
    core_terms: Optional[List[str]] = None  # 核心匹配词（用于严格过滤）
    exclude_terms: Optional[List[str]] = None  # 排除词（用于严格过滤）
    confidence: Optional[float] = None  # 意图解析置信度（0-1）


class Restaurant(BaseModel):
    """餐厅信息"""
    id: str
    name: str
    address: str
    location: Location
    distance: int  # 距离（米）
    rating: Optional[str] = None  # 评分
    rating_float: float = 0.0  # 评分浮点数
    cost: Optional[str] = None  # 人均消费
    cost_int: int = 0  # 人均消费整数
    tel: Optional[str] = None
    cuisine_type: Optional[str] = None  # 菜系
    business_area: Optional[str] = None  # 商圈
    open_status: Optional[Dict] = None  # 营业状态
    recommendation_score: float = 0.0  # 推荐分数
    recommendation_reason: Optional[str] = None  # 推荐理由
    matched_terms: Optional[List[str]] = None  # 与用户需求命中的词
    amap_link: Optional[str] = None  # 地图定位直达链接
    image_url: Optional[str] = None  # 主图
    photo_urls: Optional[List[str]] = None  # 图片列表


class RestaurantRecommendationRequest(BaseModel):
    """餐厅推荐请求"""
    user_input: str = Field(..., description="用户自然语言输入")
    user_location: Location = Field(..., description="用户当前位置")
    radius: int = Field(3000, description="搜索半径（米）")
    limit: int = Field(10, description="返回结果数量")
    explicit_cuisine_type: Optional[str] = Field(None, description="前端结构化菜系约束，如'火锅'")
    must_match_keywords: Optional[List[str]] = Field(None, description="必须命中的关键词列表")
    exclude_keywords: Optional[List[str]] = Field(None, description="排除关键词列表")
    strict_filtering: bool = Field(True, description="是否启用严格过滤")


class RestaurantRecommendationResponse(BaseModel):
    """餐厅推荐响应"""
    success: bool
    intent: DiningIntent  # 解析的用户意图
    restaurants: List[Restaurant]  # 推荐餐厅列表
    total_count: int  # 总结果数
    search_radius: int  # 实际搜索半径
    recommendation_summary: Optional[str] = None  # 推荐摘要
    filter_stats: Optional[Dict] = None  # 过滤统计（过滤前后数量/剔除原因）
    comparison_table: Optional[List[Dict]] = None  # 货比三家对比表
    attractions: Optional[List[Dict]] = None  # 附近景点评分与信息


# ===== 酒店推荐相关 =====
class Hotel(BaseModel):
    """酒店信息"""
    id: str
    name: str
    address: str
    location: Location
    distance: int  # 距离（米）
    rating: Optional[str] = None
    rating_float: float = 0.0
    cost: Optional[str] = None  # 价格
    cost_int: int = 0
    tel: Optional[str] = None
    business_area: Optional[str] = None
    hotel_type: Optional[str] = None
    star_level: Optional[int] = None
    star_label: Optional[str] = None
    recommendation_score: float = 0.0
    recommendation_reason: Optional[str] = None


class HotelRecommendationRequest(BaseModel):
    """酒店推荐请求"""
    destination: str = Field(..., description="目的地")
    itinerary: List[Dict] = Field(..., description="行程数据")
    user_preferences: Optional[List[str]] = Field(None, description="用户偏好")
    min_rating: Optional[float] = Field(None, description="最低评分")
    max_price: Optional[int] = Field(None, description="最高价格")
    radius: int = Field(5000, description="搜索半径（米）")
    limit: int = Field(3, description="返回结果数量，默认3家")


class HotelRecommendationResponse(BaseModel):
    """酒店推荐响应"""
    success: bool
    center_location: Location  # 推荐中心点（从旅游规划提取）
    center_name: str  # 中心点名称（城市或核心景点）
    hotels: List[Hotel]  # 推荐酒店列表
    total_count: int
    search_radius: int
    recommendation_summary: Optional[str] = None


# ===== 路线规划相关 =====
class RoutePoint(BaseModel):
    """路线点"""
    longitude: float
    latitude: float


class RouteStep(BaseModel):
    """路线步骤"""
    instruction: str  # 指引说明
    distance: int  # 距离（米）
    duration: int  # 时长（秒）


class TransitSegment(BaseModel):
    """公交路线段"""
    instruction: str
    transit_mode: str  # 交通方式（地铁/公交）
    transit_name: str  # 线路名称
    distance: int


class RouteDetail(BaseModel):
    """路线详情"""
    route_type: str  # walking/bicycling/transit/driving
    distance: int  # 总距离（米）
    duration: int  # 总时长（秒）
    polyline: Optional[List[RoutePoint]] = None  # 路线轨迹点
    steps: Optional[List[RouteStep]] = None  # 步行/骑行/驾车步骤
    segments: Optional[List[TransitSegment]] = None  # 公交路线段
    walking_distance: Optional[int] = None  # 步行距离（公交路线）
    cost: Optional[float] = None  # 费用（公交路线）
    traffic_lights: Optional[int] = None  # 红绿灯数量（驾车）
    tolls: Optional[int] = None  # 过路费（驾车）


class RouteRecommendation(BaseModel):
    """路线推荐"""
    mode: str  # 出行方式
    route: RouteDetail  # 路线详情
    recommendation_reason: str  # 推荐理由
    priority: int = 0  # 优先级（用于排序）


class RoutePlanRequest(BaseModel):
    """路线规划请求"""
    origin: Location = Field(..., description="起点位置")
    destination: Location = Field(..., description="目的地位置")
    destination_name: Optional[str] = Field(None, description="目的地名称")
    transport_mode: Optional[str] = Field("auto", description="出行方式 (auto/walking/bicycling/transit/driving)")
    city: Optional[str] = Field(None, description="城市名称（公交路线需要）")
    user_preferences: Optional[List[str]] = Field(None, description="用户偏好")


class RoutePlanResponse(BaseModel):
    """路线规划响应"""
    success: bool
    origin: Location
    destination: Location
    destination_name: Optional[str] = None
    recommended_routes: List[RouteRecommendation]  # 推荐路线列表（按优先级排序）
    best_route: RouteRecommendation  # 最优路线
    alternative_routes: List[RouteRecommendation]  # 备选路线


# ===== 紧急服务相关 =====
class EmergencyScenario(BaseModel):
    """紧急场景识别结果"""
    scenario_type: str  # 场景类型
    severity: str  # 严重程度 (high/medium/low)
    service_types: List[str]  # 需要的服务类型
    keywords: List[str]  # 关键词
    time_sensitive: bool = False  # 是否时间敏感
    description: str  # 场景描述
    primary_service_type: Optional[str] = None  # 主服务类型
    forbidden_service_types: Optional[List[str]] = None  # 明确禁止的服务类型
    confidence: Optional[float] = None  # 场景识别置信度（0-1）


class EmergencyService(BaseModel):
    """紧急服务点"""
    id: str
    name: str
    address: str
    location: Location
    distance: int  # 距离（米）
    tel: Optional[str] = None
    service_type: str  # hospital/pharmacy/convenience_store/gas_station/police_station
    open_status: Optional[Dict] = None
    priority_score: float = 0.0  # 优先级分数
    recommendation_reason: Optional[str] = None


class EmergencyRouteStop(BaseModel):
    """紧急路线中的停靠点"""
    service_id: str
    service_name: str
    service_type: str
    address: str
    location: Location


class EmergencyRouteLeg(BaseModel):
    """紧急路线中的分段信息"""
    origin_name: str
    destination_name: str
    distance: int = 0  # 米
    duration: int = 0  # 秒
    strategy: str = "driving"


class EmergencyRoutePlan(BaseModel):
    """多站点紧急服务路线"""
    ordered_service_types: List[str]
    stops: List[EmergencyRouteStop]
    legs: List[EmergencyRouteLeg]
    total_distance: int = 0
    total_duration: int = 0


class EmergencyServiceRequest(BaseModel):
    """紧急服务请求"""
    user_input: str = Field(..., description="用户描述的场景")
    user_location: Location = Field(..., description="用户当前位置")
    current_time: Optional[str] = Field(None, description="当前时间（用于判断营业状态）")
    radius: int = Field(5000, description="搜索半径（米）")
    force_service_types: Optional[List[str]] = Field(None, description="强制服务类型列表")
    exclude_service_types: Optional[List[str]] = Field(None, description="排除服务类型列表")
    strict_filtering: bool = Field(True, description="是否启用严格过滤")


class EmergencyServiceResponse(BaseModel):
    """紧急服务响应"""
    success: bool
    scenario: EmergencyScenario  # 识别的场景
    services: List[EmergencyService]  # 推荐服务点列表
    emergency_tips: List[str]  # 紧急提示
    total_count: int
    search_radius: int
    filter_stats: Optional[Dict] = None  # 过滤统计（过滤前后数量/剔除原因）
    route_plan: Optional[EmergencyRoutePlan] = None  # 多站点推荐路线
