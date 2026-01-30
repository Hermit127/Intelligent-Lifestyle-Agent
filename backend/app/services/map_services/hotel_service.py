"""
酒店推荐服务
基于旅游规划结果，推荐合适的酒店
"""
from typing import List, Dict, Tuple, Optional
from app.services.travel.amap_service import AMapService
from app.schemas.map_services import (
    Hotel,
    HotelRecommendationRequest,
    HotelRecommendationResponse,
    Location
)


class HotelRecommendationService:
    """酒店推荐服务类"""
    
    def __init__(self):
        self.amap_service = AMapService()
    
    async def recommend_hotels(
        self,
        request: HotelRecommendationRequest
    ) -> HotelRecommendationResponse:
        """
        推荐酒店主流程
        
        1. 从旅游规划数据中提取核心活动区域
        2. 确定推荐中心点
        3. 搜索周边酒店
        4. 根据用户偏好排序和过滤
        5. 生成推荐理由
        """
        # 1. 提取核心活动区域中心点
        center_location, center_name = await self._extract_center_location(
            destination=request.destination,
            itinerary=request.itinerary
        )
        
        if not center_location:
            return HotelRecommendationResponse(
                success=False,
                center_location=Location(longitude=0, latitude=0),
                center_name=request.destination,
                hotels=[],
                total_count=0,
                search_radius=0,
                recommendation_summary="无法确定推荐位置"
            )
        
        # 3. 搜索周边酒店
        hotels_data = await self.amap_service.search_hotels(
            location=center_location,
            radius=request.radius,
            preferences=request.user_preferences,
            min_rating=request.min_rating,
            max_price=request.max_price,
            sort_by="comprehensive",
            limit=request.limit * 2
        )
        
        # 4. 根据偏好排序
        ranked_hotels = self._rank_hotels(
            hotels=hotels_data,
            preferences=request.user_preferences,
            limit=request.limit
        )
        
        # 5. 生成推荐理由
        for hotel in ranked_hotels:
            hotel.recommendation_reason = self._generate_recommendation_reason(
                hotel=hotel,
                preferences=request.user_preferences
            )
        
        # 6. 生成推荐摘要
        summary = self._generate_summary(
            center_name=center_name,
            hotels=ranked_hotels,
            preferences=request.user_preferences
        )
        
        return HotelRecommendationResponse(
            success=True,
            center_location=Location(
                longitude=center_location[0],
                latitude=center_location[1]
            ),
            center_name=center_name,
            hotels=ranked_hotels,
            total_count=len(ranked_hotels),
            search_radius=request.radius,
            recommendation_summary=summary
        )
    
    async def _extract_center_location(
        self,
        destination: str,
        itinerary: List[Dict]
    ) -> Tuple[Optional[Tuple[float, float]], str]:
        """
        从旅游规划数据中提取核心活动区域中心点
        
        策略：
        1. 从行程中提取所有活动的坐标
        2. 计算这些坐标的平均值作为中心点
        3. 如果没有坐标，使用城市中心
        
        Returns:
            (中心点坐标, 中心点名称)
        """
        # 尝试从行程中提取景点坐标
        locations = []
        location_names = []
        
        print(f"开始提取酒店推荐中心点，目的地: {destination}")
        print(f"行程数据: {itinerary}")
        
        for day in itinerary:
            activities = day.get("activities", [])
            for activity in activities:
                coords = activity.get("location_coords")
                if coords:
                    lon = coords.get("longitude")
                    lat = coords.get("latitude")
                    if lon and lat and lon != 0 and lat != 0:
                        locations.append((lon, lat))
                        location_names.append(activity.get("title", ""))
                        print(f"  找到活动: {activity.get('title')} - ({lon}, {lat})")
        
        # 如果找到了景点坐标，计算中心点
        if locations:
            avg_lon = sum(loc[0] for loc in locations) / len(locations)
            avg_lat = sum(loc[1] for loc in locations) / len(locations)
            center_name = f"{destination}核心区域"
            if location_names:
                center_name = f"{location_names[0]}周边"
            print(f"✅ 计算出中心点: ({avg_lon}, {avg_lat}), 名称: {center_name}")
            return (avg_lon, avg_lat), center_name
        
        # 否则使用城市中心
        print(f"⚠️ 未找到活动坐标，使用城市中心")
        city_info = await self.amap_service.get_city_info(destination)
        if city_info:
            center_coords = (
                city_info["center"]["longitude"],
                city_info["center"]["latitude"]
            )
            print(f"✅ 城市中心: {center_coords}")
            return center_coords, f"{destination}市中心"
        
        print(f"❌ 无法获取城市信息")
        return None, destination
    
    def _rank_hotels(
        self,
        hotels: List[Dict],
        preferences: Optional[List[str]],
        limit: int
    ) -> List[Hotel]:
        """
        根据用户偏好对酒店进行排序
        
        排序因素：
        1. 评分（越高越好）
        2. 距离（越近越好）
        3. 偏好匹配度
        """
        scored_hotels = []
        
        for h in hotels:
            score = 0.0
            
            # 评分分数（满分5分，转换为50分）
            if h.get("rating_float", 0) > 0:
                score += h["rating_float"] * 10
            
            # 距离分数（5km内，越近分数越高）
            distance_km = h["distance"] / 1000.0
            if distance_km <= 1:
                score += 30
            elif distance_km <= 2:
                score += 20
            elif distance_km <= 3:
                score += 15
            elif distance_km <= 5:
                score += 10
            
            # 偏好匹配分数
            if preferences:
                for pref in preferences:
                    if "性价比" in pref or "经济" in pref:
                        # 偏好性价比：价格适中且评分高的加分
                        if h.get("cost_int", 0) < 300 and h.get("rating_float", 0) >= 4.0:
                            score += 15
                    elif "交通" in pref or "便利" in pref:
                        # 偏好交通便利：距离近的加分
                        if distance_km <= 2:
                            score += 15
                    elif "家庭" in pref or "亲子" in pref:
                        # 家庭出行：名称中包含相关关键词的加分
                        if any(kw in h["name"] for kw in ["亲子", "家庭", "套房"]):
                            score += 15
                    elif "商务" in pref:
                        if "商务" in h["name"] or "酒店" in h["name"]:
                            score += 15
            
            hotel = Hotel(
                id=h["id"],
                name=h["name"],
                address=h["address"],
                location=Location(
                    longitude=h["location"]["longitude"],
                    latitude=h["location"]["latitude"]
                ),
                distance=h["distance"],
                rating=h.get("rating"),
                rating_float=h.get("rating_float", 0.0),
                cost=h.get("cost"),
                cost_int=h.get("cost_int", 0),
                tel=h.get("tel"),
                business_area=h.get("business_area"),
                recommendation_score=score
            )
            
            scored_hotels.append(hotel)
        
        # 按分数降序排序
        scored_hotels.sort(key=lambda x: x.recommendation_score, reverse=True)
        
        return scored_hotels[:limit]
    
    def _generate_recommendation_reason(
        self,
        hotel: Hotel,
        preferences: Optional[List[str]]
    ) -> str:
        """
        生成推荐理由
        
        Args:
            hotel: 酒店信息
            preferences: 用户偏好
            
        Returns:
            推荐理由文本
        """
        reasons = []
        
        # 评分优势
        if hotel.rating_float >= 4.5:
            reasons.append(f"高分好评{hotel.rating}分")
        elif hotel.rating_float >= 4.0:
            reasons.append(f"评分良好{hotel.rating}分")
        
        # 距离优势
        distance_km = hotel.distance / 1000.0
        if distance_km < 1:
            reasons.append(f"位置绝佳，距核心区仅{distance_km:.1f}公里")
        elif distance_km < 2:
            reasons.append(f"位置便利，距核心区{distance_km:.1f}公里")
        elif distance_km < 3:
            reasons.append(f"距核心区{distance_km:.1f}公里")
        
        # 价格信息
        if hotel.cost:
            reasons.append(f"参考价{hotel.cost}元/晚")
        
        # 偏好匹配
        if preferences:
            for pref in preferences:
                if "性价比" in pref and hotel.cost_int < 300 and hotel.rating_float >= 4.0:
                    reasons.append("性价比高")
                    break
                elif "交通" in pref and distance_km <= 2:
                    reasons.append("交通便利")
                    break
                elif "家庭" in pref or "亲子" in pref:
                    if any(kw in hotel.name for kw in ["亲子", "家庭", "套房"]):
                        reasons.append("适合家庭出行")
                        break
        
        # 商圈信息
        if hotel.business_area:
            reasons.append(f"位于{hotel.business_area}")
        
        return "；".join(reasons) if reasons else "综合推荐"
    
    def _generate_summary(
        self,
        center_name: str,
        hotels: List[Hotel],
        preferences: Optional[List[str]]
    ) -> str:
        """
        生成推荐摘要
        
        Args:
            center_name: 中心点名称
            hotels: 推荐酒店列表
            preferences: 用户偏好
            
        Returns:
            摘要文本
        """
        if not hotels:
            return f"抱歉，在{center_name}未找到符合条件的酒店"
        
        summary_parts = [f"为您推荐{len(hotels)}家{center_name}的酒店"]
        
        # 平均评分
        avg_rating = sum(h.rating_float for h in hotels if h.rating_float > 0) / len(hotels)
        if avg_rating > 0:
            summary_parts.append(f"平均评分{avg_rating:.1f}分")
        
        # 价格范围
        costs = [h.cost_int for h in hotels if h.cost_int > 0]
        if costs:
            min_cost = min(costs)
            max_cost = max(costs)
            summary_parts.append(f"价格{min_cost}-{max_cost}元/晚")
        
        # 偏好说明
        if preferences:
            pref_text = "、".join(preferences[:2])
            summary_parts.append(f"符合您的{pref_text}需求")
        
        return "，".join(summary_parts)
