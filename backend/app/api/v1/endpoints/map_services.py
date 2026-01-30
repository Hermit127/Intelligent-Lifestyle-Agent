"""
地图服务相关接口
包含餐厅推荐、酒店推荐、路线规划、紧急服务推荐
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas.map_services import (
    RestaurantRecommendationRequest,
    RestaurantRecommendationResponse,
    HotelRecommendationRequest,
    HotelRecommendationResponse,
    RoutePlanRequest,
    RoutePlanResponse,
    EmergencyServiceRequest,
    EmergencyServiceResponse
)
from app.services.map_services.restaurant_service import RestaurantRecommendationService
from app.services.map_services.hotel_service import HotelRecommendationService
from app.services.map_services.route_service import RoutePlanService
from app.services.map_services.emergency_service import EmergencyServiceRecommendationService


router = APIRouter()


@router.post("/restaurants/recommend", response_model=RestaurantRecommendationResponse)
async def recommend_restaurants(
    request: RestaurantRecommendationRequest
):
    """
    智能餐厅推荐
    
    功能说明：
    1. 解析用户自然语言输入，理解饮食意图（菜系、口味、预算等）
    2. 在指定半径范围内搜索符合条件的餐厅
    3. 综合距离、评分、营业状态等因素进行排序
    4. 返回推荐餐厅列表及推荐理由
    
    场景示例：
    - "想吃火锅，预算100左右，最好近一点"
    - "找个清淡的餐厅，适合多人聚餐"
    - "附近有什么好吃的日料"
    """
    try:
        service = RestaurantRecommendationService()
        result = await service.recommend_restaurants(request)
        return result
    except Exception as e:
        print(f"餐厅推荐失败: {e}")
        raise HTTPException(status_code=500, detail=f"餐厅推荐失败: {str(e)}")


@router.post("/hotels/recommend", response_model=HotelRecommendationResponse)
async def recommend_hotels(
    request: HotelRecommendationRequest
):
    """
    智能酒店推荐
    
    功能说明：
    1. 基于用户的旅游规划数据，自动提取核心活动区域
    2. 在核心区域周边推荐合适的酒店
    3. 根据用户偏好（性价比、交通便利、家庭出行等）进行筛选和排序
    4. 返回推荐酒店列表及推荐理由
    
    使用流程：
    1. 用户先完成旅游规划（获得目的地和行程数据）
    2. 调用此接口，传入destination、itinerary和偏好
    3. 系统自动推荐最合适的3家酒店
    
    偏好示例：
    - ["性价比", "交通便利"]
    - ["家庭出行", "高评分"]
    - ["商务", "豪华"]
    """
    try:
        service = HotelRecommendationService()
        result = await service.recommend_hotels(request)
        return result
    except Exception as e:
        print(f"酒店推荐失败: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"酒店推荐失败: {str(e)}")


@router.post("/routes/plan", response_model=RoutePlanResponse)
async def plan_route(
    request: RoutePlanRequest
):
    """
    智能路线规划
    
    功能说明：
    1. 根据起点和终点，规划最优出行路线
    2. 支持多种出行方式：步行、骑行、公共交通、驾车
    3. 自动推荐最适合的出行方式（基于距离、时间、用户偏好）
    4. 返回详细的路线信息，包括距离、时长、路径轨迹等
    
    transport_mode参数说明：
    - "auto": 自动推荐（根据距离智能选择）
    - "walking": 步行
    - "bicycling": 骑行
    - "transit": 公共交通（需要提供city参数）
    - "driving": 驾车
    
    推荐逻辑：
    - 0-1km: 推荐步行
    - 1-3km: 推荐骑行
    - 3-10km: 推荐公交或驾车
    - 10km+: 推荐公交或驾车
    
    使用场景：
    - 用户选定餐厅后，规划前往路线
    - 用户选定酒店后，规划从景点到酒店的路线
    - 用户需要前往任意目的地
    """
    try:
        service = RoutePlanService()
        result = await service.plan_route(request)
        return result
    except Exception as e:
        print(f"路线规划失败: {e}")
        raise HTTPException(status_code=500, detail=f"路线规划失败: {str(e)}")


@router.post("/emergency/recommend", response_model=EmergencyServiceResponse)
async def recommend_emergency_services(
    request: EmergencyServiceRequest
):
    """
    紧急服务推荐
    
    功能说明：
    1. 识别用户的紧急或高需求场景
    2. 自动推荐附近的关键生活服务
    3. 优先推荐营业中的服务点（特别是夜间）
    4. 返回服务点列表及紧急提示
    
    支持的场景：
    - 生病/受伤 → 推荐医院、药店
    - 手机没电 → 推荐便利店
    - 车辆缺油 → 推荐加油站
    - 其他应急需求 → 推荐便利店
    
    场景识别：
    - 系统使用AI自动识别用户描述的场景类型
    - 根据严重程度（high/medium/low）推荐不同服务
    - 夜间时段会优先推荐24小时营业的服务点
    
    输入示例：
    - "我生病了，头疼发烧"
    - "手机快没电了，想买个充电宝"
    - "车快没油了"
    - "半夜肚子饿了，想买点吃的"
    
    时间敏感处理：
    - 系统会根据current_time判断是否夜间（22:00-6:00）
    - 夜间场景会优先推荐24小时营业的服务点
    - 提供紧急提示和联系方式
    """
    try:
        service = EmergencyServiceRecommendationService()
        result = await service.recommend_emergency_services(request)
        return result
    except Exception as e:
        print(f"紧急服务推荐失败: {e}")
        raise HTTPException(status_code=500, detail=f"紧急服务推荐失败: {str(e)}")


# ===== 辅助接口 =====

@router.get("/test")
async def test_map_services():
    """
    测试接口，检查地图服务模块是否正常
    """
    return {
        "success": True,
        "message": "地图服务模块运行正常",
        "available_endpoints": [
            "POST /api/v1/map-services/restaurants/recommend - 餐厅推荐",
            "POST /api/v1/map-services/hotels/recommend - 酒店推荐",
            "POST /api/v1/map-services/routes/plan - 路线规划",
            "POST /api/v1/map-services/emergency/recommend - 紧急服务推荐"
        ]
    }
