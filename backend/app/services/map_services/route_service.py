"""
路线规划服务
根据用户位置和目的地，推荐最优出行路线
"""
import asyncio
from typing import List, Tuple, Optional
from app.services.travel.amap_service import AMapService
from app.schemas.map_services import (
    Location,
    RouteDetail,
    RouteRecommendation,
    RoutePlanRequest,
    RoutePlanResponse,
    RoutePoint,
    RouteStep,
    TransitSegment
)


class RoutePlanService:
    """路线规划服务类"""
    
    def __init__(self):
        self.amap_service = AMapService()
    
    async def plan_route(
        self,
        request: RoutePlanRequest
    ) -> RoutePlanResponse:
        """
        规划路线主流程
        
        1. 根据transport_mode确定需要规划的路线类型
        2. 调用高德API获取各类路线
        3. 评估各路线的优劣
        4. 推荐最优路线和备选路线
        """
        origin = (request.origin.longitude, request.origin.latitude)
        destination = (request.destination.longitude, request.destination.latitude)
        
        # 如果指定了出行方式，只规划该方式的路线
        if request.transport_mode and request.transport_mode != "auto":
            route = await self._plan_single_mode(
                origin=origin,
                destination=destination,
                mode=request.transport_mode,
                city=request.city
            )
            
            if route:
                recommendation = RouteRecommendation(
                    mode=request.transport_mode,
                    route=route,
                    recommendation_reason=self._get_mode_description(request.transport_mode),
                    priority=1
                )
                
                return RoutePlanResponse(
                    success=True,
                    origin=request.origin,
                    destination=request.destination,
                    destination_name=request.destination_name,
                    recommended_routes=[recommendation],
                    best_route=recommendation,
                    alternative_routes=[]
                )
            else:
                return RoutePlanResponse(
                    success=False,
                    origin=request.origin,
                    destination=request.destination,
                    destination_name=request.destination_name,
                    recommended_routes=[],
                    best_route=None,
                    alternative_routes=[]
                )
        
        # 自动模式：规划多种出行方式的路线，并推荐最优
        routes = await self._plan_all_modes(
            origin=origin,
            destination=destination,
            city=request.city,
            preferences=request.user_preferences
        )
        
        if not routes:
            return RoutePlanResponse(
                success=False,
                origin=request.origin,
                destination=request.destination,
                destination_name=request.destination_name,
                recommended_routes=[],
                best_route=None,
                alternative_routes=[]
            )
        
        # 按优先级排序
        routes.sort(key=lambda x: x.priority, reverse=True)
        
        return RoutePlanResponse(
            success=True,
            origin=request.origin,
            destination=request.destination,
            destination_name=request.destination_name,
            recommended_routes=routes,
            best_route=routes[0],
            alternative_routes=routes[1:] if len(routes) > 1 else []
        )
    
    async def _plan_single_mode(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        mode: str,
        city: Optional[str] = None
    ) -> Optional[RouteDetail]:
        """
        规划单一出行方式的路线
        
        Args:
            origin: 起点
            destination: 终点
            mode: 出行方式 (walking/bicycling/transit/driving)
            city: 城市名称（公交路线需要）
            
        Returns:
            路线详情
        """
        route_data = None
        
        if mode == "walking":
            route_data = await self.amap_service.calculate_walking_route(origin, destination)
        elif mode == "bicycling":
            route_data = await self.amap_service.calculate_bicycling_route(origin, destination)
        elif mode == "transit":
            if not city:
                return None
            route_data = await self.amap_service.calculate_transit_route(origin, destination, city)
        elif mode == "driving":
            route_data = await self.amap_service.calculate_route(origin, destination)
        
        if not route_data:
            return None
        
        # 转换为RouteDetail对象
        return self._convert_to_route_detail(route_data)
    
    async def _plan_all_modes(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        city: Optional[str] = None,
        preferences: Optional[List[str]] = None
    ) -> List[RouteRecommendation]:
        """
        规划所有可行的出行方式
        
        根据距离智能选择出行方式：
        - 0-1km: 步行
        - 1-3km: 步行、骑行
        - 3-10km: 骑行、公交、驾车
        - 10km+: 公交、驾车
        """
        # 先用驾车路线估算距离
        driving_route = await self.amap_service.calculate_route(origin, destination)
        if not driving_route:
            return []
        
        distance_km = driving_route["distance"] / 1000.0
        
        recommendations = []
        
        # Phase 1.5: 根据距离选择合适的出行方式并并行请求
        if distance_km <= 1:
            # 短距离：推荐步行
            walking_route = await self._plan_single_mode(origin, destination, "walking")
            if walking_route:
                recommendations.append(RouteRecommendation(
                    mode="walking",
                    route=walking_route,
                    recommendation_reason=f"距离很近（{distance_km:.1f}公里），步行即可到达",
                    priority=100
                ))
        
        elif distance_km <= 3:
            # 中短距离：并行请求骑行和步行
            bicycling_task = self._plan_single_mode(origin, destination, "bicycling")
            walking_task = self._plan_single_mode(origin, destination, "walking")
            bicycling_route, walking_route = await asyncio.gather(bicycling_task, walking_task)
            
            if bicycling_route:
                recommendations.append(RouteRecommendation(
                    mode="bicycling",
                    route=bicycling_route,
                    recommendation_reason=f"距离适中（{distance_km:.1f}公里），骑行最方便",
                    priority=100
                ))
            if walking_route:
                recommendations.append(RouteRecommendation(
                    mode="walking",
                    route=walking_route,
                    recommendation_reason="如果不着急，步行也不错",
                    priority=80
                ))
        
        elif distance_km <= 10:
            # 中距离：并行请求公交、骑行（驾车路线已有）
            tasks = []
            task_labels = []
            if city:
                tasks.append(self._plan_single_mode(origin, destination, "transit", city))
                task_labels.append("transit")
            tasks.append(self._plan_single_mode(origin, destination, "bicycling"))
            task_labels.append("bicycling")

            results = await asyncio.gather(*tasks)
            route_map = dict(zip(task_labels, results))

            if route_map.get("transit"):
                recommendations.append(RouteRecommendation(
                    mode="transit",
                    route=route_map["transit"],
                    recommendation_reason=f"距离{distance_km:.1f}公里，建议乘坐公共交通",
                    priority=100
                ))
            
            driving_detail = self._convert_to_route_detail(driving_route)
            recommendations.append(RouteRecommendation(
                mode="driving",
                route=driving_detail,
                recommendation_reason="驾车出行更快捷",
                priority=90
            ))
            
            if route_map.get("bicycling"):
                recommendations.append(RouteRecommendation(
                    mode="bicycling",
                    route=route_map["bicycling"],
                    recommendation_reason="骑行可以欣赏沿途风景",
                    priority=70
                ))
        
        else:
            # 长距离：并行请求公交（驾车路线已有）
            if city:
                transit_route = await self._plan_single_mode(origin, destination, "transit", city)
                if transit_route:
                    recommendations.append(RouteRecommendation(
                        mode="transit",
                        route=transit_route,
                        recommendation_reason=f"距离较远（{distance_km:.1f}公里），建议乘坐地铁或公交",
                        priority=100
                    ))
            
            driving_detail = self._convert_to_route_detail(driving_route)
            recommendations.append(RouteRecommendation(
                mode="driving",
                route=driving_detail,
                recommendation_reason="驾车出行时间更可控",
                priority=90
            ))
        
        # 根据用户偏好调整优先级
        if preferences:
            recommendations = self._adjust_priority_by_preferences(recommendations, preferences)
        
        return recommendations
    
    def _convert_to_route_detail(self, route_data: dict) -> RouteDetail:
        """
        将高德API返回的路线数据转换为RouteDetail对象
        
        Args:
            route_data: 高德API返回的路线数据
            
        Returns:
            RouteDetail对象
        """
        route_type = route_data.get("route_type", "driving")
        
        # 转换polyline
        polyline = None
        if route_data.get("polyline"):
            polyline = [
                RoutePoint(
                    longitude=p["longitude"],
                    latitude=p["latitude"]
                )
                for p in route_data["polyline"]
            ]
        
        # 转换steps
        steps = None
        if route_data.get("steps"):
            steps = [
                RouteStep(
                    instruction=s["instruction"],
                    distance=s["distance"],
                    duration=s["duration"]
                )
                for s in route_data["steps"]
            ]
        
        # 转换segments（公交路线）
        segments = None
        if route_data.get("segments"):
            segments = [
                TransitSegment(
                    instruction=s["instruction"],
                    transit_mode=s["transit_mode"],
                    transit_name=s["transit_name"],
                    distance=s["distance"]
                )
                for s in route_data["segments"]
            ]
        
        return RouteDetail(
            route_type=route_type,
            distance=route_data["distance"],
            duration=route_data["duration"],
            polyline=polyline,
            steps=steps,
            segments=segments,
            walking_distance=route_data.get("walking_distance"),
            cost=route_data.get("cost"),
            traffic_lights=route_data.get("traffic_lights"),
            tolls=route_data.get("tolls")
        )
    
    def _adjust_priority_by_preferences(
        self,
        recommendations: List[RouteRecommendation],
        preferences: List[str]
    ) -> List[RouteRecommendation]:
        """
        根据用户偏好调整路线优先级
        
        Args:
            recommendations: 路线推荐列表
            preferences: 用户偏好
            
        Returns:
            调整后的路线推荐列表
        """
        for rec in recommendations:
            for pref in preferences:
                if "环保" in pref or "健康" in pref:
                    if rec.mode in ["walking", "bicycling"]:
                        rec.priority += 20
                elif "快速" in pref or "时间" in pref:
                    if rec.mode == "driving":
                        rec.priority += 20
                elif "经济" in pref or "省钱" in pref:
                    if rec.mode in ["walking", "bicycling"]:
                        rec.priority += 15
                    elif rec.mode == "transit":
                        rec.priority += 10
                elif "舒适" in pref:
                    if rec.mode == "driving":
                        rec.priority += 15
        
        return recommendations
    
    def _get_mode_description(self, mode: str) -> str:
        """
        获取出行方式的描述
        
        Args:
            mode: 出行方式
            
        Returns:
            描述文本
        """
        descriptions = {
            "walking": "步行出行，健康环保",
            "bicycling": "骑行出行，轻松便捷",
            "transit": "公共交通，经济实惠",
            "driving": "驾车出行，快速舒适"
        }
        return descriptions.get(mode, "推荐路线")
