"""
高德地图服务
处理地图、POI搜索、路线规划等功能
"""
import aiohttp
from typing import Optional, List, Dict, Tuple
# datetime imports handled by typing
from app.core.config import settings


class AMapService:
    """高德地图服务类"""
    
    def __init__(self):
        self.api_key = settings.AMAP_API_KEY
        self.base_url = "https://restapi.amap.com/v3"
        self.base_url_v5 = "https://restapi.amap.com/v5"
        
        # 检查API密钥是否配置
        if not self.api_key:
            print("警告: 高德地图API密钥未配置，地图相关功能将不可用")
            print("请在.env文件中配置: AMAP_API_KEY=your_key")
        
    async def get_city_info(self, city_name: str) -> Optional[Dict]:
        """
        获取城市信息（用于获取城市中心坐标和adcode）
        
        Args:
            city_name: 城市名称
            
        Returns:
            城市信息字典，包含中心坐标、adcode等
        """
        if not self.api_key:
            print("高德地图API密钥未配置，跳过城市信息查询")
            return None
            
        url = f"{self.base_url}/config/district"
        params = {
            "key": self.api_key,
            "keywords": city_name,
            "subdistrict": 0,
            "extensions": "base"
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    data = await response.json()
                    
                    if data.get("status") == "1" and data.get("districts"):
                        district = data["districts"][0]
                        center = district.get("center", "").split(",")
                        
                        if len(center) == 2:
                            return {
                                "city_name": district.get("name"),
                                "adcode": district.get("adcode"),
                                "center": {
                                    "longitude": float(center[0]),
                                    "latitude": float(center[1])
                                },
                                "level": district.get("level")
                            }
        except Exception as e:
            print(f"获取城市信息失败: {e}")
            
        return None
    
    async def search_pois(
        self, 
        city: str, 
        keywords: str,
        poi_type: Optional[str] = None,
        limit: int = 20
    ) -> List[Dict]:
        """
        搜索POI（景点）
        
        Args:
            city: 城市名称
            keywords: 搜索关键词
            poi_type: POI类型（如"风景名胜"）
            limit: 返回结果数量限制
            
        Returns:
            POI列表
        """
        if not self.api_key:
            return []
            
        url = f"{self.base_url}/place/text"
        params = {
            "key": self.api_key,
            "keywords": keywords,
            "city": city,
            "offset": min(limit, 25),  # 高德单次最多25条
            "extensions": "all"
        }
        
        if poi_type:
            params["types"] = poi_type
        
        pois = []
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    data = await response.json()
                    
                    if data.get("status") == "1" and data.get("pois"):
                        for poi in data["pois"][:limit]:
                            location = poi.get("location", "").split(",")
                            
                            if len(location) == 2:
                                pois.append({
                                    "id": poi.get("id"),
                                    "name": poi.get("name"),
                                    "type": poi.get("type"),
                                    "address": poi.get("address", ""),
                                    "location": {
                                        "longitude": float(location[0]),
                                        "latitude": float(location[1])
                                    },
                                    "tel": poi.get("tel", ""),
                                    "rating": poi.get("biz_ext", {}).get("rating", ""),
                                    "cost": poi.get("biz_ext", {}).get("cost", "")
                                })
        except Exception as e:
            print(f"搜索POI失败: {e}")
            
        return pois
    
    async def search_attractions(
        self,
        city: str,
        attraction_mode: str = "balanced",
        user_preferences: Optional[List[str]] = None,
        limit: int = 15
    ) -> List[Dict]:
        """
        根据模式搜索景点
        
        Args:
            city: 城市名称
            attraction_mode: 景点推荐模式
                - "explorer": 尝鲜模式（新景点、小众景点）
                - "normal": 普通模式（根据用户偏好）
                - "balanced": 平衡模式（一部分新景点一部分偏好景点）
            user_preferences: 用户偏好标签
            limit: 返回结果数量
            
        Returns:
            景点列表
        """
        attractions = []
        
        if attraction_mode == "explorer":
            # 尝鲜模式：搜索小众景点、新景点
            keywords_list = [
                "小众景点", "网红打卡", "特色景点", 
                "创意园区", "艺术空间", "文创园"
            ]
            
            for keyword in keywords_list[:3]:  # 限制搜索次数
                pois = await self.search_pois(
                    city=city,
                    keywords=keyword,
                    poi_type="风景名胜;旅游景点",
                    limit=5
                )
                attractions.extend(pois)
                
        elif attraction_mode == "normal":
            # 普通模式：根据用户偏好推荐
            if user_preferences:
                # 将用户偏好映射到搜索关键词
                preference_keywords = self._map_preferences_to_keywords(user_preferences)
                
                for keyword in preference_keywords[:3]:
                    pois = await self.search_pois(
                        city=city,
                        keywords=keyword,
                        poi_type="风景名胜;旅游景点",
                        limit=5
                    )
                    attractions.extend(pois)
            else:
                # 没有偏好时搜索热门景点
                pois = await self.search_pois(
                    city=city,
                    keywords="景点",
                    poi_type="风景名胜",
                    limit=limit
                )
                attractions.extend(pois)
                
        else:  # balanced
            # 平衡模式：一半热门，一半小众
            # 1. 搜索热门景点
            popular_pois = await self.search_pois(
                city=city,
                keywords="必去景点",
                poi_type="风景名胜",
                limit=limit // 2
            )
            attractions.extend(popular_pois)
            
            # 2. 搜索小众景点
            niche_pois = await self.search_pois(
                city=city,
                keywords="小众景点",
                poi_type="风景名胜;旅游景点",
                limit=limit // 2
            )
            attractions.extend(niche_pois)
        
        # 去重（基于POI ID）
        seen_ids = set()
        unique_attractions = []
        for attraction in attractions:
            if attraction["id"] not in seen_ids:
                seen_ids.add(attraction["id"])
                unique_attractions.append(attraction)
        
        return unique_attractions[:limit]
    
    def _map_preferences_to_keywords(self, preferences: List[str]) -> List[str]:
        """将用户偏好映射到搜索关键词"""
        mapping = {
            "历史": "历史古迹",
            "文化": "文化景点",
            "自然": "自然风光",
            "美食": "美食街",
            "购物": "商业街",
            "亲子": "亲子乐园",
            "摄影": "摄影胜地",
            "艺术": "艺术馆",
            "建筑": "特色建筑"
        }
        
        keywords = []
        for pref in preferences:
            for key, value in mapping.items():
                if key in pref:
                    keywords.append(value)
                    break
            else:
                keywords.append(pref)
        
        return keywords
    
    async def get_weather(self, city: str) -> Optional[Dict]:
        """
        获取实时天气
        
        Args:
            city: 城市名称（需要先获取adcode）
            
        Returns:
            天气信息字典
        """
        if not self.api_key:
            return None
            
        # 先获取城市adcode
        city_info = await self.get_city_info(city)
        if not city_info:
            return None
        
        url = f"{self.base_url}/weather/weatherInfo"
        params = {
            "key": self.api_key,
            "city": city_info["adcode"],
            "extensions": "base"  # base=实时，all=预报
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    data = await response.json()
                    
                    if data.get("status") == "1" and data.get("lives"):
                        live = data["lives"][0]
                        
                        return {
                            "province": live.get("province"),
                            "city": live.get("city"),
                            "weather": live.get("weather"),
                            "temperature": live.get("temperature"),
                            "wind_direction": live.get("winddirection"),
                            "wind_power": live.get("windpower"),
                            "humidity": live.get("humidity"),
                            "report_time": live.get("reporttime")
                        }
        except Exception as e:
            print(f"获取天气失败: {e}")
            
        return None
    
    async def calculate_route(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        waypoints: Optional[List[Tuple[float, float]]] = None,
        strategy: int = 10
    ) -> Optional[Dict]:
        """
        计算驾车路线
        
        Args:
            origin: 起点坐标 (longitude, latitude)
            destination: 终点坐标 (longitude, latitude)
            waypoints: 途经点列表
            strategy: 路线策略
                - 0: 速度优先（时间）
                - 2: 距离优先
                - 10: 不走高速
                
        Returns:
            路线信息字典
        """
        if not self.api_key:
            return None
            
        url = f"{self.base_url}/direction/driving"
        
        origin_str = f"{origin[0]},{origin[1]}"
        destination_str = f"{destination[0]},{destination[1]}"
        
        params = {
            "key": self.api_key,
            "origin": origin_str,
            "destination": destination_str,
            "strategy": strategy,
            "extensions": "all"
        }
        
        if waypoints:
            waypoints_str = ";".join([f"{wp[0]},{wp[1]}" for wp in waypoints])
            params["waypoints"] = waypoints_str
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=15)) as response:
                    data = await response.json()
                    
                    if data.get("status") == "1" and data.get("route"):
                        route = data["route"]
                        paths = route.get("paths", [])
                        
                        if paths:
                            path = paths[0]  # 取第一条路线
                            steps = path.get("steps", [])
                            
                            # 提取路径坐标点
                            polyline_points = []
                            for step in steps:
                                polyline = step.get("polyline", "")
                                if polyline:
                                    points = polyline.split(";")
                                    for point in points:
                                        coords = point.split(",")
                                        if len(coords) == 2:
                                            polyline_points.append({
                                                "longitude": float(coords[0]),
                                                "latitude": float(coords[1])
                                            })
                            
                            return {
                                "distance": int(path.get("distance", 0)),  # 米
                                "duration": int(path.get("duration", 0)),  # 秒
                                "traffic_lights": int(path.get("traffic_lights", 0)),
                                "tolls": int(path.get("tolls", 0)),
                                "polyline": polyline_points,
                                "steps": [
                                    {
                                        "instruction": step.get("instruction"),
                                        "distance": int(step.get("distance", 0)),
                                        "duration": int(step.get("duration", 0))
                                    }
                                    for step in steps
                                ]
                            }
        except Exception as e:
            print(f"路线规划失败: {e}")
            
        return None
    
    async def plan_scenic_route(
        self,
        city: str,
        attractions: List[Dict],
        start_location: Optional[Tuple[float, float]] = None
    ) -> Dict:
        """
        规划景点游览路线（按顺序）
        
        Args:
            city: 城市名称
            attractions: 景点列表（需包含location字段）
            start_location: 起点位置，如果为None则从第一个景点开始
            
        Returns:
            包含路线信息的字典
        """
        if not attractions:
            return {"routes": [], "total_distance": 0, "total_duration": 0}
        
        # 如果没有起点，使用城市中心或第一个景点
        if not start_location:
            city_info = await self.get_city_info(city)
            if city_info:
                start_location = (
                    city_info["center"]["longitude"],
                    city_info["center"]["latitude"]
                )
            else:
                # 使用第一个景点作为起点
                first_attraction = attractions[0]
                start_location = (
                    first_attraction["location"]["longitude"],
                    first_attraction["location"]["latitude"]
                )
        
        routes = []
        total_distance = 0
        total_duration = 0
        
        current_location = start_location
        
        # 依次规划到每个景点的路线
        for i, attraction in enumerate(attractions):
            dest_location = (
                attraction["location"]["longitude"],
                attraction["location"]["latitude"]
            )
            
            route = await self.calculate_route(
                origin=current_location,
                destination=dest_location,
                strategy=2  # 距离优先
            )
            
            if route:
                # 智能推荐交通方式
                transport_mode = self._recommend_transport(route["distance"], route["duration"])
                
                routes.append({
                    "from_index": i,
                    "to_index": i + 1,
                    "from_name": "起点" if i == 0 else attractions[i - 1]["name"],
                    "to_name": attraction["name"],
                    "distance": route["distance"],
                    "duration": route["duration"],
                    "polyline": route["polyline"],
                    "transport_mode": transport_mode  # 新增:推荐交通方式
                })
                
                total_distance += route["distance"]
                total_duration += route["duration"]
            
            current_location = dest_location
        
        return {
            "routes": routes,
            "total_distance": total_distance,
            "total_duration": total_duration,
            "attraction_order": [attr["name"] for attr in attractions]
        }
    
    def _recommend_transport(self, distance: int, duration: int) -> Dict[str, str]:
        """
        根据距离和时间智能推荐交通方式
        
        Args:
            distance: 距离(米)
            duration: 时间(秒)
            
        Returns:
            交通方式信息字典
        """
        km = distance / 1000.0
        
        # 根据距离智能推荐
        if km <= 0.5:
            # 500米以内:步行
            return {
                "mode": "walk",
                "icon": "🚶",
                "name": "步行",
                "description": f"约{int(duration/60)}分钟"
            }
        elif km <= 1.5:
            # 0.5-1.5公里:步行或共享单车
            return {
                "mode": "bike",
                "icon": "🚴",
                "name": "骑行",
                "description": f"建议骑行或步行,约{int(duration/60)}分钟"
            }
        elif km <= 3.0:
            # 1.5-3公里:地铁或公交优先
            return {
                "mode": "transit",
                "icon": "🚇",
                "name": "地铁/公交",
                "description": f"约{int(duration/60)}分钟"
            }
        elif km <= 8.0:
            # 3-8公里:地铁或打车
            return {
                "mode": "taxi",
                "icon": "🚕",
                "name": "打车",
                "description": f"约{int(duration/60)}分钟,预计{int(km * 2.5)}元"
            }
        else:
            # 8公里以上:打车或地铁
            return {
                "mode": "taxi",
                "icon": "🚕",
                "name": "打车/地铁",
                "description": f"约{int(duration/60)}分钟,打车预计{int(km * 2.5)}元"
            }

