"""
高德地图服务
处理地图、POI搜索、路线规划等功能
"""
import asyncio
import time
import aiohttp
import math
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional, List, Dict, Tuple
from urllib.parse import quote

from app.constants.modes import UnifiedMode, normalize_mode
from app.core.config import settings


class AMapService:
    """高德地图服务类"""

    # 类级别缓存：城市信息（进程生命周期内有效）
    _city_info_cache: Dict[str, tuple] = {}
    _CITY_CACHE_TTL = 86400  # 24小时
    # 类级别共享 HTTP 会话（所有实例复用同一个 TCP 连接池）
    _session: Optional[aiohttp.ClientSession] = None

    def __init__(self):
        self.api_key = settings.AMAP_API_KEY
        self.base_url = "https://restapi.amap.com/v3"
        self.base_url_v5 = "https://restapi.amap.com/v5"
        
        # 检查API密钥是否配置
        if not self.api_key:
            print("警告: 高德地图API密钥未配置，地图相关功能将不可用")
            print("请在.env文件中配置: AMAP_API_KEY=your_key")

    @asynccontextmanager
    async def _get_session_ctx(self):
        """获取共享 HTTP 会话（上下文管理器，退出时不关闭）"""
        if AMapService._session is None or AMapService._session.closed:
            AMapService._session = aiohttp.ClientSession()
        yield AMapService._session

    async def close(self):
        """关闭共享 HTTP 会话，应在 FastAPI shutdown 时调用"""
        if AMapService._session and not AMapService._session.closed:
            await AMapService._session.close()
            AMapService._session = None
        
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

        # Phase 5.1: 检查城市信息缓存
        cached = AMapService._city_info_cache.get(city_name)
        if cached:
            value, ts = cached
            if time.time() - ts < AMapService._CITY_CACHE_TTL:
                return value
            del AMapService._city_info_cache[city_name]
            
        url = f"{self.base_url}/config/district"
        params = {
            "key": self.api_key,
            "keywords": city_name,
            "subdistrict": 0,
            "extensions": "base"
        }
        
        try:
            async with self._get_session_ctx() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=1000)) as response:
                    data = await response.json()
                    
                    if data.get("status") == "1" and data.get("districts"):
                        district = data["districts"][0]
                        center = district.get("center", "").split(",")
                        
                        if len(center) == 2:
                            result = {
                                "city_name": district.get("name"),
                                "adcode": district.get("adcode"),
                                "center": {
                                    "longitude": float(center[0]),
                                    "latitude": float(center[1])
                                },
                                "level": district.get("level")
                            }
                            # 缓存结果
                            AMapService._city_info_cache[city_name] = (result, time.time())
                            return result
        except Exception as e:
            print(f"获取城市信息失败: {e}")
            
        return None

    async def reverse_geocode(self, location: Tuple[float, float]) -> Optional[Dict]:
        """Reverse geocode coordinates to city / adcode metadata."""
        if not self.api_key:
            return None

        url = f"{self.base_url}/geocode/regeo"
        params = {
            "key": self.api_key,
            "location": f"{location[0]},{location[1]}",
            "extensions": "base",
        }
        try:
            async with self._get_session_ctx() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=1000)) as response:
                    data = await response.json()
                    regeocode = data.get("regeocode") or {}
                    address_component = regeocode.get("addressComponent") or {}
                    city = address_component.get("city") or address_component.get("province")
                    if isinstance(city, list):
                        city = city[0] if city else None
                    adcode = address_component.get("adcode")
                    if not city and not adcode:
                        return None
                    return {
                        "city_name": city,
                        "adcode": adcode,
                        "formatted_address": regeocode.get("formatted_address"),
                    }
        except Exception as exc:
            print(f"逆地理编码失败: {exc}")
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
            async with self._get_session_ctx() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=1000)) as response:
                    data = await response.json()
                    
                    if data.get("status") == "1" and data.get("pois"):
                        for poi in data["pois"][:limit]:
                            location = poi.get("location", "").split(",")
                            
                            if len(location) == 2:
                                biz_ext = poi.get("biz_ext", {}) if isinstance(poi.get("biz_ext", {}), dict) else {}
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
                                    "rating": biz_ext.get("rating", ""),
                                    "cost": biz_ext.get("cost", ""),
                                    "open_status": self._parse_open_status(biz_ext),
                                    "amap_link": self._build_amap_marker_link(
                                        poi.get("name"),
                                        float(location[0]),
                                        float(location[1]),
                                    ),
                                })
        except Exception as e:
            print(f"搜索POI失败: {e}")
            
        return pois
    
    async def search_attractions(
        self,
        city: str,
        mode: str = UnifiedMode.STANDARD.value,
        user_preferences: Optional[List[str]] = None,
        limit: int = 15
    ) -> List[Dict]:
        """
        根据模式搜索景点
        
        Args:
            city: 城市名称
            mode: 景点推荐模式
                - "conservative": 稳妥模式（热门景点、偏好优先）
                - "standard": 标准模式（热门与个性化混合）
                - "exploratory": 探索模式（小众、新鲜）
            user_preferences: 用户偏好标签
            limit: 返回结果数量
            
        Returns:
            景点列表
        """
        normalized_mode = normalize_mode(mode)
        attractions = []

        if normalized_mode == UnifiedMode.EXPLORATORY:
            # 探索模式：搜索小众景点、新景点（并行）
            keywords_list = [
                "小众景点", "网红打卡", "特色景点", 
                "创意园区", "艺术空间", "文创园"
            ]
            
            results = await asyncio.gather(*[
                self.search_pois(
                    city=city,
                    keywords=keyword,
                    poi_type="风景名胜;旅游景点",
                    limit=5
                )
                for keyword in keywords_list[:3]
            ])
            for pois in results:
                attractions.extend(pois)

        elif normalized_mode == UnifiedMode.CONSERVATIVE:
            # 保守模式：优先热门景点，其次偏好匹配
            if user_preferences:
                preference_keywords = self._map_preferences_to_keywords(user_preferences)
                results = await asyncio.gather(*[
                    self.search_pois(
                        city=city,
                        keywords=keyword,
                        poi_type="风景名胜;旅游景点",
                        limit=5
                    )
                    for keyword in preference_keywords[:3]
                ])
                for pois in results:
                    attractions.extend(pois)
            popular_pois = await self.search_pois(
                city=city,
                keywords="必去景点",
                poi_type="风景名胜",
                limit=limit
            )
            attractions.extend(popular_pois)

        else:  # standard
            # 标准模式：热门与个性化/小众平衡（并行）
            popular_task = self.search_pois(
                city=city,
                keywords="必去景点",
                poi_type="风景名胜",
                limit=max(1, limit // 2),
            )
            secondary_keyword = "小众景点"
            if user_preferences:
                mapped = self._map_preferences_to_keywords(user_preferences)
                if mapped:
                    secondary_keyword = mapped[0]
            secondary_task = self.search_pois(
                city=city,
                keywords=secondary_keyword,
                poi_type="风景名胜;旅游景点",
                limit=max(1, limit // 2),
            )
            popular_pois, niche_pois = await asyncio.gather(popular_task, secondary_task)
            attractions.extend(popular_pois)
            attractions.extend(niche_pois)
        
        # 去重（基于POI ID）
        seen_ids = set()
        unique_attractions = []
        for attraction in attractions:
            if attraction["id"] not in seen_ids:
                seen_ids.add(attraction["id"])
                social = self._estimate_social_hotness(attraction)
                attraction["social_heat_score"] = social["score"]
                attraction["social_source"] = "xhs_heuristic"
                attraction["hot_comment"] = social["comment"]
                attraction["composite_score"] = self._compute_attraction_composite_score(attraction)
                unique_attractions.append(attraction)

        unique_attractions.sort(
            key=lambda item: (
                -float(item.get("composite_score") or 0),
                -float(item.get("rating_float") or 0),
                int(item.get("distance") or 10**9),
            )
        )
        return unique_attractions[:limit]

    @staticmethod
    def _compute_attraction_composite_score(attraction: Dict) -> float:
        rating_score = float(attraction.get("rating_float") or 0) * 20
        social_score = float(attraction.get("social_heat_score") or 0)
        distance_score = max(0.0, 20 - (int(attraction.get("distance") or 9999) / 500))
        return rating_score * 0.62 + social_score * 0.28 + distance_score * 0.10

    @staticmethod
    def _estimate_social_hotness(attraction: Dict) -> Dict[str, object]:
        name = str(attraction.get("name") or "")
        typ = str(attraction.get("type") or "")
        text = f"{name} {typ}".lower()
        rating = float(attraction.get("rating_float") or 0)

        score = 40.0
        if rating >= 4.7:
            score += 30
        elif rating >= 4.4:
            score += 20
        elif rating >= 4.1:
            score += 10

        hot_tokens = ["网红", "打卡", "古镇", "长城", "乐园", "博物馆", "夜景", "胡同", "citywalk", "拍照"]
        if any(token in text for token in hot_tokens):
            score += 15

        if any(token in text for token in ["小众", "展览", "文创", "艺术"]):
            score += 8

        score = max(0.0, min(100.0, score))

        if score >= 82:
            comment = "小红书热门：出片率高，建议错峰前往。"
        elif score >= 68:
            comment = "热门评价：体验稳定，适合首次到访。"
        else:
            comment = "评价偏理性：建议结合当日路线顺路打卡。"

        return {"score": round(score, 1), "comment": comment}
    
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
            pref_text = str(pref or "").strip()
            if not pref_text:
                continue
            # 过滤结构化标签噪声，避免降低 POI 搜索召回率
            if ":" in pref_text:
                pref_text = pref_text.split(":", 1)[-1].strip()
            if pref_text.startswith("必去"):
                pref_text = pref_text.replace("必去", "").strip("：: ")
            if not pref_text:
                continue
            for key, value in mapping.items():
                if key in pref_text:
                    keywords.append(value)
                    break
            else:
                keywords.append(pref_text)
        
        return keywords
    
    async def get_weather(self, city: str, adcode: Optional[str] = None) -> Optional[Dict]:
        """
        获取实时天气
        
        Args:
            city: 城市名称（需要先获取adcode）
            adcode: 城市adcode（可选，传入则跳过get_city_info调用）
            
        Returns:
            天气信息字典
        """
        if not self.api_key:
            return None

        # 如果已传入adcode则直接使用，避免重复调用get_city_info
        if not adcode:
            city_info = await self.get_city_info(city)
            if not city_info:
                return None
            adcode = city_info["adcode"]
        
        url = f"{self.base_url}/weather/weatherInfo"
        params = {
            "key": self.api_key,
            "city": adcode,
            "extensions": "base"  # base=实时，all=预报
        }
        
        try:
            async with self._get_session_ctx() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=1000)) as response:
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
            async with self._get_session_ctx() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=150)) as response:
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
    
    async def search_restaurants(
        self,
        location: Tuple[float, float],
        radius: int = 3000,
        keywords: Optional[str] = None,
        cuisine_type: Optional[str] = None,
        min_rating: Optional[float] = None,
        max_price: Optional[int] = None,
        sort_by: str = "distance",
        limit: int = 20
    ) -> List[Dict]:
        """
        搜索周边餐厅
        
        Args:
            location: 用户位置 (longitude, latitude)
            radius: 搜索半径（米），默认3000米
            keywords: 关键词（如"火锅"、"川菜"）
            cuisine_type: 菜系类型
            min_rating: 最低评分
            max_price: 最高人均消费
            sort_by: 排序方式 (distance/rating/comprehensive)
            limit: 返回结果数量
            
        Returns:
            餐厅列表
        """
        if not self.api_key:
            return []
        
        url = f"{self.base_url}/place/around"
        
        # 构建搜索参数
        search_keywords = []
        if keywords:
            search_keywords.append(keywords)
        if cuisine_type:
            search_keywords.append(cuisine_type)
        
        # 如果没有关键词，默认搜索"餐厅"
        keyword_str = " ".join(search_keywords) if search_keywords else "餐厅"
        
        params = {
            "key": self.api_key,
            "location": f"{location[0]},{location[1]}",
            "keywords": keyword_str,
            "types": "050000|餐饮服务",  # 餐饮服务类型
            "radius": radius,
            "offset": min(limit, 25),
            "extensions": "all",
            "sortrule": "distance"  # 先按距离排序
        }
        
        restaurants = []
        
        print(f"🍽️ 餐厅搜索参数: location={location}, keywords={keyword_str}, radius={radius}")
        
        try:
            async with self._get_session_ctx() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=1000)) as response:
                    data = await response.json()
                    
                    print(f"📍 餐厅搜索响应: status={data.get('status')}, count={data.get('count')}, info={data.get('info')}")
                    if data.get("pois"):
                        print(f"✅ 找到 {len(data['pois'])} 个餐厅POI")
                    else:
                        print(f"❌ 未找到餐厅POI数据，完整响应: {data}")
                    
                    if data.get("status") == "1" and data.get("pois"):
                        for poi in data["pois"]:
                            poi_location = poi.get("location", "").split(",")
                            
                            if len(poi_location) == 2:
                                biz_ext = poi.get("biz_ext", {})
                                rating = biz_ext.get("rating", "")
                                cost = biz_ext.get("cost", "")
                                
                                # 确保rating和cost是字符串类型
                                if isinstance(rating, list):
                                    rating = ""
                                if isinstance(cost, list):
                                    cost = ""
                                
                                # 提取评分和价格
                                try:
                                    rating_float = float(rating) if rating else 0
                                    cost_int = int(cost) if cost else 0
                                except Exception:
                                    rating_float = 0
                                    cost_int = 0
                                
                                # 过滤条件
                                if min_rating and rating_float < min_rating:
                                    continue
                                if max_price and cost_int > max_price:
                                    continue
                                
                                # 确保business_area是字符串
                                business_area = poi.get("business_area", "")
                                if isinstance(business_area, list):
                                    business_area = ""
                                
                                # 确保tel是字符串
                                tel = poi.get("tel", "")
                                if isinstance(tel, list):
                                    tel = ""
                                
                                restaurant = {
                                    "id": poi.get("id"),
                                    "name": poi.get("name"),
                                    "type": poi.get("type"),
                                    "address": poi.get("address", ""),
                                    "location": {
                                        "longitude": float(poi_location[0]),
                                        "latitude": float(poi_location[1])
                                    },
                                    "distance": int(poi.get("distance", 0)),
                                    "tel": tel,
                                    "rating": rating,
                                    "rating_float": rating_float,
                                    "cost": cost,
                                    "cost_int": cost_int,
                                    "business_area": business_area,
                                    "open_status": self._parse_open_status(poi.get("biz_ext", {})),
                                    "amap_link": self._build_amap_marker_link(
                                        poi.get("name"),
                                        float(poi_location[0]),
                                        float(poi_location[1]),
                                    ),
                                    "photo_urls": self._extract_photo_urls(poi),
                                    "image_url": self._extract_first_image(poi),
                                }
                                
                                restaurants.append(restaurant)
        except Exception as e:
            print(f"搜索餐厅失败: {e}")
        
        # 根据排序方式排序
        if sort_by == "rating":
            restaurants.sort(key=lambda x: x["rating_float"], reverse=True)
        elif sort_by == "comprehensive":
            # 综合排序：距离、评分、营业状态
            restaurants.sort(key=lambda x: (
                -x["rating_float"] * 100,  # 评分权重
                -int(x["open_status"].get("is_open", False)) * 1000,  # 营业状态权重
                x["distance"]  # 距离权重
            ))
        
        return restaurants[:limit]

    async def search_nearby_attractions(
        self,
        location: Tuple[float, float],
        radius: int = 3000,
        limit: int = 6,
    ) -> List[Dict]:
        """在指定坐标附近搜索景点，用于餐饮推荐页联动展示。"""
        if not self.api_key:
            return []

        url = f"{self.base_url}/place/around"
        params = {
            "key": self.api_key,
            "location": f"{location[0]},{location[1]}",
            "keywords": "景点",
            "types": "110000|风景名胜",
            "radius": radius,
            "offset": min(limit, 25),
            "extensions": "all",
            "sortrule": "distance",
        }

        attractions: List[Dict] = []
        try:
            async with self._get_session_ctx() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=1000)) as response:
                    data = await response.json()
                    if data.get("status") != "1" or not data.get("pois"):
                        return []

                    for poi in data.get("pois", []):
                        poi_location = str(poi.get("location", "")).split(",")
                        if len(poi_location) != 2:
                            continue

                        biz_ext = poi.get("biz_ext", {}) if isinstance(poi.get("biz_ext", {}), dict) else {}
                        rating_raw = biz_ext.get("rating", "")
                        try:
                            rating_float = float(rating_raw) if rating_raw else 0.0
                        except Exception:
                            rating_float = 0.0

                        attractions.append({
                            "id": poi.get("id"),
                            "name": poi.get("name"),
                            "address": poi.get("address", ""),
                            "distance": int(poi.get("distance", 0)),
                            "rating": rating_raw,
                            "rating_float": rating_float,
                            "location": {
                                "longitude": float(poi_location[0]),
                                "latitude": float(poi_location[1]),
                            },
                            "amap_link": self._build_amap_marker_link(
                                poi.get("name"),
                                float(poi_location[0]),
                                float(poi_location[1]),
                            ),
                            "photo_urls": self._extract_photo_urls(poi),
                            "image_url": self._extract_first_image(poi),
                        })
        except Exception as exc:
            print(f"搜索周边景点失败: {exc}")
            return []

        attractions.sort(key=lambda x: (-x.get("rating_float", 0.0), x.get("distance", 10**9)))
        return attractions[:limit]
    
    async def search_hotels(
        self,
        location: Tuple[float, float],
        radius: int = 5000,
        keywords: Optional[str] = None,
        min_rating: Optional[float] = None,
        max_price: Optional[int] = None,
        preferences: Optional[List[str]] = None,
        sort_by: str = "comprehensive",
        limit: int = 20
    ) -> List[Dict]:
        """
        搜索周边酒店
        
        Args:
            location: 中心位置 (longitude, latitude)
            radius: 搜索半径（米），默认5000米
            keywords: 关键词
            min_rating: 最低评分
            max_price: 最高价格
            preferences: 用户偏好（如"家庭出行"、"商务"、"性价比"）
            sort_by: 排序方式 (distance/rating/comprehensive)
            limit: 返回结果数量
            
        Returns:
            酒店列表
        """
        if not self.api_key:
            return []
        
        url = f"{self.base_url}/place/around"
        
        # 根据偏好调整关键词
        search_keywords = []
        if keywords:
            search_keywords.append(keywords)
        
        if preferences:
            for pref in preferences:
                if "家庭" in pref or "亲子" in pref:
                    search_keywords.append("亲子酒店")
                elif "性价比" in pref or "经济" in pref:
                    search_keywords.append("经济型酒店")
                elif "商务" in pref:
                    search_keywords.append("商务酒店")
                elif "豪华" in pref or "高端" in pref:
                    search_keywords.append("豪华酒店")
        
        keyword_str = " ".join(search_keywords) if search_keywords else "酒店"
        
        params = {
            "key": self.api_key,
            "location": f"{location[0]},{location[1]}",
            "keywords": keyword_str,
            "types": "100000|酒店住宿",
            "radius": radius,
            "offset": min(limit, 25),
            "extensions": "all",
            "sortrule": "distance"
        }
        
        hotels = []
        
        try:
            async with self._get_session_ctx() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=1000)) as response:
                    data = await response.json()
                    
                    if data.get("status") == "1" and data.get("pois"):
                        for poi in data["pois"]:
                            poi_location = poi.get("location", "").split(",")
                            
                            if len(poi_location) == 2:
                                biz_ext = poi.get("biz_ext", {})
                                rating = biz_ext.get("rating", "")
                                cost = biz_ext.get("cost", "")
                                
                                # 确保rating和cost是字符串类型
                                if isinstance(rating, list):
                                    rating = ""
                                if isinstance(cost, list):
                                    cost = ""
                                
                                try:
                                    rating_float = float(rating) if rating else 0
                                    cost_int = int(cost) if cost else 0
                                except Exception:
                                    rating_float = 0
                                    cost_int = 0
                                
                                # 过滤条件
                                if min_rating and rating_float < min_rating:
                                    continue
                                if max_price and cost_int > max_price:
                                    continue
                                
                                # 确保business_area是字符串
                                business_area = poi.get("business_area", "")
                                if isinstance(business_area, list):
                                    business_area = ""
                                
                                # 确保tel是字符串
                                tel = poi.get("tel", "")
                                if isinstance(tel, list):
                                    tel = ""
                                
                                hotel = {
                                    "id": poi.get("id"),
                                    "name": poi.get("name"),
                                    "type": poi.get("type"),
                                    "address": poi.get("address", ""),
                                    "location": {
                                        "longitude": float(poi_location[0]),
                                        "latitude": float(poi_location[1])
                                    },
                                    "distance": int(poi.get("distance", 0)),
                                    "tel": tel,
                                    "rating": rating,
                                    "rating_float": rating_float,
                                    "cost": cost,
                                    "cost_int": cost_int,
                                    "business_area": business_area
                                }
                                
                                hotels.append(hotel)
        except Exception as e:
            print(f"搜索酒店失败: {e}")
        
        # 排序
        if sort_by == "rating":
            hotels.sort(key=lambda x: x["rating_float"], reverse=True)
        elif sort_by == "comprehensive":
            hotels.sort(key=lambda x: (
                -x["rating_float"] * 100,
                x["distance"]
            ))
        
        return hotels[:limit]
    
    async def search_emergency_services(
        self,
        location: Tuple[float, float],
        service_type: str,
        radius: int = 5000,
        only_open: bool = False,
        limit: int = 10,
        current_time: Optional[str] = None,
    ) -> List[Dict]:
        """
        搜索周边紧急服务
        
        Args:
            location: 用户位置 (longitude, latitude)
            service_type: 服务类型 (hospital/pharmacy/convenience_store/gas_station/police_station)
            radius: 搜索半径（米）
            only_open: 只返回营业中的
            limit: 返回结果数量
            
        Returns:
            服务点列表
        """
        if not self.api_key:
            return []
        
        # 映射服务类型到关键词与高德POI类型
        type_mapping = {
            "hospital": {
                "keywords": ["医院", "急诊", "医疗"],
                "types": "090100",
            },
            "pharmacy": {
                "keywords": ["药店", "药房"],
                "types": "090600",
            },
            "convenience_store": {
                "keywords": ["便利店", "超市", "商店"],
                "types": "060100|060200",
            },
            "gas_station": {
                "keywords": ["加油站", "加油"],
                "types": "010300",
            },
            "police_station": {
                "keywords": ["派出所", "公安", "警务"],
                "types": "130501|130503",
            },
        }
        
        if service_type not in type_mapping:
            return []

        profile = type_mapping[service_type]
        keywords = profile["keywords"]
        poi_type = profile["types"]
        
        url = f"{self.base_url}/place/around"

        async def _fetch_around(query_keyword: Optional[str], query_type: Optional[str], fetch_limit: int) -> List[Dict]:
            params = {
                "key": self.api_key,
                "location": f"{location[0]},{location[1]}",
                "radius": radius,
                "offset": min(fetch_limit, 25),
                "extensions": "all",
                "sortrule": "distance",
            }
            if query_keyword:
                params["keywords"] = query_keyword
            if query_type:
                params["types"] = query_type

            async with self._get_session_ctx() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=1000)) as response:
                    data = await response.json()
                    print(
                        f"紧急服务搜索响应: type={service_type}, kw={query_keyword}, types={query_type}, "
                        f"status={data.get('status')}, count={data.get('count')}, info={data.get('info')}"
                    )
                    if data.get("status") != "1":
                        return []
                    return data.get("pois") or []

        def _estimate_distance_meters(from_loc: Tuple[float, float], to_loc: Tuple[float, float]) -> int:
            lon1, lat1 = from_loc
            lon2, lat2 = to_loc
            r = 6371000.0
            d_lat = math.radians(lat2 - lat1)
            d_lon = math.radians(lon2 - lon1)
            a = (
                math.sin(d_lat / 2) ** 2
                + math.cos(math.radians(lat1))
                * math.cos(math.radians(lat2))
                * math.sin(d_lon / 2) ** 2
            )
            c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
            return int(r * c)

        def _to_service(poi: Dict) -> Optional[Dict]:
            poi_location = str(poi.get("location", "")).split(",")
            if len(poi_location) != 2:
                return None
            try:
                lon = float(poi_location[0])
                lat = float(poi_location[1])
            except Exception:
                return None

            open_status = self._parse_open_status(
                poi.get("biz_ext", {}),
                current_time=current_time,
            )
            if only_open and not open_status.get("is_open", False):
                return None

            tel = poi.get("tel", "")
            if isinstance(tel, list):
                tel = ""

            raw_distance = poi.get("distance", 0)
            try:
                distance = int(raw_distance)
            except Exception:
                distance = 0
            if distance <= 0:
                distance = _estimate_distance_meters(location, (lon, lat))

            return {
                "id": str(poi.get("id") or f"{service_type}:{lon:.6f},{lat:.6f}"),
                "name": poi.get("name") or self._default_service_name(service_type),
                "type": poi.get("type"),
                "address": poi.get("address", ""),
                "location": {
                    "longitude": lon,
                    "latitude": lat,
                },
                "distance": distance,
                "tel": tel,
                "open_status": open_status,
                "service_type": service_type,
            }

        services_map: Dict[str, Dict] = {}
        
        try:
            # 1) 精准查询：关键词 + 类型
            # 2) 关键词扩展：仅关键词（不带类型）
            # 3) 类型扩展：仅类型（不带关键词）
            query_rounds: List[Tuple[Optional[str], Optional[str]]] = []
            query_rounds.append((keywords[0], poi_type))
            query_rounds.extend((kw, None) for kw in keywords)
            query_rounds.append((None, poi_type))

            for query_keyword, query_type in query_rounds:
                pois = await _fetch_around(
                    query_keyword=query_keyword,
                    query_type=query_type,
                    fetch_limit=limit * 3,
                )
                for poi in pois:
                    item = _to_service(poi)
                    if not item:
                        continue
                    sid = item["id"]
                    if sid not in services_map or item["distance"] < services_map[sid]["distance"]:
                        services_map[sid] = item
                if len(services_map) >= limit:
                    break

            # 4) 仍无结果：使用文本检索兜底（按城市关键词查）
            if not services_map:
                city_info = await self.reverse_geocode(location)
                city_name = (city_info or {}).get("city_name")
                if city_name:
                    for kw in keywords:
                        pois = await self.search_pois(
                            city=city_name,
                            keywords=kw,
                            poi_type=poi_type,
                            limit=limit,
                        )
                        for poi in pois:
                            item = _to_service(poi)
                            if not item:
                                continue
                            sid = item["id"]
                            if sid not in services_map or item["distance"] < services_map[sid]["distance"]:
                                services_map[sid] = item
                        if len(services_map) >= limit:
                            break
        except Exception as e:
            print(f"搜索紧急服务失败: {e}")
            import traceback
            traceback.print_exc()

        services = list(services_map.values())
        services.sort(key=lambda x: x.get("distance", 999999))
        return services[:limit]

    def _default_service_name(self, service_type: str) -> str:
        names = {
            "hospital": "附近医院",
            "pharmacy": "附近药店",
            "convenience_store": "附近便利店",
            "gas_station": "附近加油站",
            "police_station": "附近警察局",
        }
        return names.get(service_type, "附近服务点")
    
    def _parse_open_status(self, biz_ext: Dict, current_time: Optional[str] = None) -> Dict:
        """
        解析营业状态
        
        Args:
            biz_ext: 商户扩展信息
            
        Returns:
            营业状态字典
        """
        open_time = biz_ext.get("open_time", "")
        
        # 解析营业状态：支持多时间段与跨天区间
        is_open = False
        open_hours = open_time or ""
        is_24h = False
        confidence = "low"

        now_hour = datetime.now().hour
        now_minute = datetime.now().minute
        if current_time and ":" in current_time:
            try:
                token = current_time.split()[0] if " " in current_time else current_time
                parts = token.split(":")
                now_hour = int(parts[0])
                now_minute = int(parts[1]) if len(parts) > 1 else 0
            except Exception:
                pass

        now_total = now_hour * 60 + now_minute

        if open_time:
            normalized = (
                open_time
                .replace("；", ";")
                .replace("，", ",")
                .replace("~", "-")
                .replace("至", "-")
            )
            lower = normalized.lower()
            if "24小时" in normalized or "24h" in lower or "00:00-24:00" in normalized:
                is_open = True
                is_24h = True
                confidence = "high"
            else:
                import re
                ranges = re.findall(r"(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})", normalized)
                if ranges:
                    confidence = "high"
                for start, end in ranges:
                    try:
                        sh, sm = [int(x) for x in start.split(":")]
                        eh, em = [int(x) for x in end.split(":")]
                        s_total = sh * 60 + sm
                        e_total = eh * 60 + em

                        if s_total == e_total:
                            is_open = True
                            break
                        if e_total > s_total:
                            if s_total <= now_total <= e_total:
                                is_open = True
                                break
                        else:
                            # 跨天区间，例如 22:00-02:00
                            if now_total >= s_total or now_total <= e_total:
                                is_open = True
                                break
                    except Exception:
                        continue
        
        return {
            "is_open": is_open,
            "open_hours": open_hours,
            "open_time_detail": open_time,
            "is_24h": is_24h,
            "confidence": confidence,
        }

    @staticmethod
    def _build_amap_marker_link(name: Optional[str], longitude: float, latitude: float) -> Optional[str]:
        if not name or not longitude or not latitude:
            return None
        return (
            "https://uri.amap.com/marker"
            f"?position={longitude},{latitude}&name={quote(str(name))}&src=intelligent-lifestyle-agent"
        )

    @staticmethod
    def _extract_photo_urls(poi: Dict) -> List[str]:
        photos = poi.get("photos")
        if not isinstance(photos, list):
            return []
        urls: List[str] = []
        for item in photos:
            if isinstance(item, dict):
                url = item.get("url")
                if isinstance(url, str) and url.strip():
                    urls.append(url.strip())
        return urls[:5]

    def _extract_first_image(self, poi: Dict) -> Optional[str]:
        urls = self._extract_photo_urls(poi)
        return urls[0] if urls else None
    
    async def calculate_walking_route(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float]
    ) -> Optional[Dict]:
        """
        计算步行路线
        
        Args:
            origin: 起点坐标 (longitude, latitude)
            destination: 终点坐标 (longitude, latitude)
            
        Returns:
            路线信息字典
        """
        if not self.api_key:
            return None
        
        url = f"{self.base_url}/direction/walking"
        params = {
            "key": self.api_key,
            "origin": f"{origin[0]},{origin[1]}",
            "destination": f"{destination[0]},{destination[1]}"
        }
        
        return await self._fetch_route(url, params, "walking")
    
    async def calculate_transit_route(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        city: str,
        strategy: int = 0
    ) -> Optional[Dict]:
        """
        计算公共交通路线
        
        Args:
            origin: 起点坐标
            destination: 终点坐标
            city: 城市名称
            strategy: 策略 (0-最快捷/1-最经济/2-最少换乘/3-最少步行)
            
        Returns:
            路线信息字典
        """
        if not self.api_key:
            return None
        
        url = f"{self.base_url}/direction/transit/integrated"
        params = {
            "key": self.api_key,
            "origin": f"{origin[0]},{origin[1]}",
            "destination": f"{destination[0]},{destination[1]}",
            "city": city,
            "strategy": strategy
        }
        
        return await self._fetch_route(url, params, "transit")
    
    async def calculate_bicycling_route(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float]
    ) -> Optional[Dict]:
        """
        计算骑行路线
        
        Args:
            origin: 起点坐标
            destination: 终点坐标
            
        Returns:
            路线信息字典
        """
        if not self.api_key:
            return None
        
        url = f"{self.base_url_v5}/direction/bicycling"
        params = {
            "key": self.api_key,
            "origin": f"{origin[0]},{origin[1]}",
            "destination": f"{destination[0]},{destination[1]}"
        }
        
        return await self._fetch_route(url, params, "bicycling")
    
    async def _fetch_route(self, url: str, params: Dict, route_type: str) -> Optional[Dict]:
        """
        通用路线获取方法
        
        Args:
            url: API URL
            params: 请求参数
            route_type: 路线类型 (walking/transit/bicycling/driving)
            
        Returns:
            路线信息字典
        """
        try:
            async with self._get_session_ctx() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=150)) as response:
                    data = await response.json()
                    
                    if data.get("status") == "1":
                        if route_type == "walking":
                            return self._parse_walking_route(data)
                        elif route_type == "transit":
                            return self._parse_transit_route(data)
                        elif route_type == "bicycling":
                            return self._parse_bicycling_route(data)
                        elif route_type == "driving":
                            return self._parse_driving_route(data)
        except Exception as e:
            print(f"获取{route_type}路线失败: {e}")
        
        return None
    
    def _parse_walking_route(self, data: Dict) -> Optional[Dict]:
        """解析步行路线"""
        route = data.get("route", {})
        paths = route.get("paths", [])
        
        if paths:
            path = paths[0]
            steps = path.get("steps", [])
            
            polyline_points = []
            for step in steps:
                polyline = step.get("polyline", "")
                if polyline:
                    for point in polyline.split(";"):
                        coords = point.split(",")
                        if len(coords) == 2:
                            polyline_points.append({
                                "longitude": float(coords[0]),
                                "latitude": float(coords[1])
                            })
            
            return {
                "route_type": "walking",
                "distance": int(path.get("distance", 0)),
                "duration": int(path.get("duration", 0)),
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
        
        return None
    
    def _parse_transit_route(self, data: Dict) -> Optional[Dict]:
        """解析公交路线"""
        route = data.get("route", {})
        transits = route.get("transits", [])
        
        if transits:
            transit = transits[0]
            segments = transit.get("segments", [])
            
            return {
                "route_type": "transit",
                "distance": int(transit.get("distance", 0)),
                "duration": int(transit.get("duration", 0)),
                "walking_distance": int(transit.get("walking_distance", 0)),
                "cost": float(transit.get("cost", 0)),
                "segments": [
                    {
                        "instruction": seg.get("instruction", ""),
                        "transit_mode": seg.get("transit", {}).get("type", ""),
                        "transit_name": seg.get("transit", {}).get("name", ""),
                        "distance": int(seg.get("distance", 0))
                    }
                    for seg in segments
                ]
            }
        
        return None
    
    def _parse_bicycling_route(self, data: Dict) -> Optional[Dict]:
        """解析骑行路线"""
        route = data.get("data", {}).get("paths", [])
        
        if route:
            path = route[0]
            steps = path.get("steps", [])
            
            polyline_points = []
            for step in steps:
                polyline = step.get("polyline", "")
                if polyline:
                    for point in polyline.split(";"):
                        coords = point.split(",")
                        if len(coords) == 2:
                            polyline_points.append({
                                "longitude": float(coords[0]),
                                "latitude": float(coords[1])
                            })
            
            return {
                "route_type": "bicycling",
                "distance": int(path.get("distance", 0)),
                "duration": int(path.get("duration", 0)),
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
        
        return None
    
    def _parse_driving_route(self, data: Dict) -> Optional[Dict]:
        """解析驾车路线"""
        route = data.get("route", {})
        paths = route.get("paths", [])
        
        if paths:
            path = paths[0]
            return {
                "route_type": "driving",
                "distance": int(path.get("distance", 0)),
                "duration": int(path.get("duration", 0)),
                "traffic_lights": int(path.get("traffic_lights", 0)),
                "tolls": int(path.get("tolls", 0))
            }
        
        return None

