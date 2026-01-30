"""
餐厅推荐服务
基于用户自然语言输入，解析饮食意图并推荐合适的餐厅
"""
import json
from typing import List, Dict, Tuple
from openai import AsyncOpenAI
from app.core.config import settings
from app.services.travel.amap_service import AMapService
from app.schemas.map_services import (
    DiningIntent,
    Restaurant,
    RestaurantRecommendationRequest,
    RestaurantRecommendationResponse,
    Location
)


class RestaurantRecommendationService:
    """餐厅推荐服务类"""
    
    def __init__(self):
        self.amap_service = AMapService()
        # 使用DeepSeek进行意图理解
        self.ai_client = AsyncOpenAI(
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_API_BASE
        )
    
    async def recommend_restaurants(
        self,
        request: RestaurantRecommendationRequest
    ) -> RestaurantRecommendationResponse:
        """
        推荐餐厅主流程
        
        1. 解析用户意图
        2. 构造搜索参数
        3. 搜索餐厅
        4. 排序和过滤
        5. 生成推荐理由
        """
        print(f"🔍 开始餐厅推荐: 用户输入='{request.user_input}', 位置=({request.user_location.longitude}, {request.user_location.latitude})")
        
        # 1. 解析用户意图
        intent = await self._parse_dining_intent(request.user_input)
        print(f"🤖 AI解析意图: cuisine_type={intent.cuisine_type}, keywords={intent.keywords}, budget={intent.budget_range}")
        
        # 2. 构造搜索参数并搜索
        restaurants = await self._search_restaurants_by_intent(
            intent=intent,
            location=(request.user_location.longitude, request.user_location.latitude),
            radius=request.radius,
            limit=request.limit * 2  # 多搜索一些，用于后续筛选
        )
        
        print(f"📊 搜索到 {len(restaurants)} 个餐厅")
        
        # 3. 综合排序和过滤
        ranked_restaurants = self._rank_restaurants(
            restaurants=restaurants,
            intent=intent,
            limit=request.limit
        )
        
        print(f"⭐ 排序后返回 {len(ranked_restaurants)} 个餐厅")
        
        # 4. 生成推荐理由
        for restaurant in ranked_restaurants:
            restaurant.recommendation_reason = self._generate_recommendation_reason(
                restaurant=restaurant,
                intent=intent
            )
        
        # 5. 生成推荐摘要
        summary = self._generate_summary(intent, ranked_restaurants)
        
        return RestaurantRecommendationResponse(
            success=True,
            intent=intent,
            restaurants=ranked_restaurants,
            total_count=len(ranked_restaurants),
            search_radius=request.radius,
            recommendation_summary=summary
        )
    
    async def _parse_dining_intent(self, user_input: str) -> DiningIntent:
        """
        使用AI解析用户的饮食意图
        
        Args:
            user_input: 用户自然语言输入
            
        Returns:
            解析后的意图对象
        """
        prompt = f"""你是一个饮食意图分析专家。请分析用户的饮食需求，提取关键信息。

用户输入：{user_input}

请提取以下信息（以JSON格式返回）：
1. cuisine_type: 菜系类型（如"川菜"、"火锅"、"日料"等，如果未提及则为null）
2. keywords: 关键词列表（如["辣"、"海鲜"]，如果没有则为空数组）
3. taste_preference: 口味偏好（"light"清淡/"heavy"重口/"normal"普通，如果未提及则为null）
4. budget_range: 预算范围（"low"人均50以下/"medium"50-150/"high"150以上，如果未提及则为null）
5. party_size: 用餐人数（如果提到"多人"、"聚餐"等，估计一个数字，否则为null）
6. meal_time: 用餐时间（"breakfast"/"lunch"/"dinner"，如果未提及则为null）
7. special_requirements: 特殊需求列表（如["包间"、"停车场"]，如果没有则为空数组）

只返回JSON，不要其他解释。"""

        try:
            response = await self.ai_client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "你是一个专业的饮食意图分析助手，只返回JSON格式的结果。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            content = response.choices[0].message.content.strip()
            
            # 提取JSON（可能包含markdown代码块）
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            intent_data = json.loads(content)
            return DiningIntent(**intent_data)
            
        except Exception as e:
            print(f"解析用户意图失败: {e}")
            # 返回默认意图
            return DiningIntent(keywords=[user_input])
    
    async def _search_restaurants_by_intent(
        self,
        intent: DiningIntent,
        location: Tuple[float, float],
        radius: int,
        limit: int
    ) -> List[Dict]:
        """
        根据意图构造搜索参数并搜索餐厅
        
        Args:
            intent: 解析的用户意图
            location: 用户位置
            radius: 搜索半径
            limit: 结果数量
            
        Returns:
            餐厅列表
        """
        # 构造搜索关键词
        keywords = []
        if intent.cuisine_type:
            keywords.append(intent.cuisine_type)
        if intent.keywords:
            keywords.extend(intent.keywords)
        
        keyword_str = " ".join(keywords) if keywords else None
        
        # 构造价格范围
        max_price = None
        if intent.budget_range == "low":
            max_price = 50
        elif intent.budget_range == "medium":
            max_price = 150
        # high 不限制
        
        # 搜索餐厅
        restaurants = await self.amap_service.search_restaurants(
            location=location,
            radius=radius,
            keywords=keyword_str,
            max_price=max_price,
            sort_by="comprehensive",  # 综合排序
            limit=limit
        )
        
        return restaurants
    
    def _rank_restaurants(
        self,
        restaurants: List[Dict],
        intent: DiningIntent,
        limit: int
    ) -> List[Restaurant]:
        """
        根据意图对餐厅进行综合排序
        
        排序因素：
        1. 距离（越近越好）
        2. 评分（越高越好）
        3. 营业状态（营业中优先）
        4. 匹配度（与用户意图的匹配程度）
        """
        scored_restaurants = []
        
        for r in restaurants:
            score = 0.0
            
            # 距离分数（5km内，越近分数越高）
            distance_km = r["distance"] / 1000.0
            if distance_km <= 0.5:
                score += 40
            elif distance_km <= 1:
                score += 30
            elif distance_km <= 2:
                score += 20
            elif distance_km <= 3:
                score += 10
            
            # 评分分数（满分5分，转换为40分）
            if r.get("rating_float", 0) > 0:
                score += r["rating_float"] * 8
            
            # 营业状态分数
            if r.get("open_status", {}).get("is_open", False):
                score += 20
            
            # 价格匹配度
            if intent.budget_range:
                cost = r.get("cost_int", 0)
                if intent.budget_range == "low" and cost <= 50:
                    score += 10
                elif intent.budget_range == "medium" and 50 <= cost <= 150:
                    score += 10
                elif intent.budget_range == "high" and cost > 150:
                    score += 10
            
            restaurant = Restaurant(
                id=r["id"],
                name=r["name"],
                address=r["address"],
                location=Location(
                    longitude=r["location"]["longitude"],
                    latitude=r["location"]["latitude"]
                ),
                distance=r["distance"],
                rating=r.get("rating"),
                rating_float=r.get("rating_float", 0.0),
                cost=r.get("cost"),
                cost_int=r.get("cost_int", 0),
                tel=r.get("tel"),
                cuisine_type=intent.cuisine_type,
                business_area=r.get("business_area"),
                open_status=r.get("open_status"),
                recommendation_score=score
            )
            
            scored_restaurants.append(restaurant)
        
        # 按分数降序排序
        scored_restaurants.sort(key=lambda x: x.recommendation_score, reverse=True)
        
        return scored_restaurants[:limit]
    
    def _generate_recommendation_reason(
        self,
        restaurant: Restaurant,
        intent: DiningIntent
    ) -> str:
        """
        生成推荐理由
        
        Args:
            restaurant: 餐厅信息
            intent: 用户意图
            
        Returns:
            推荐理由文本
        """
        reasons = []
        
        # 距离优势
        distance_km = restaurant.distance / 1000.0
        if distance_km < 0.5:
            reasons.append(f"距离很近，仅{int(restaurant.distance)}米")
        elif distance_km < 1:
            reasons.append(f"步行可达，约{distance_km:.1f}公里")
        
        # 评分优势
        if restaurant.rating_float >= 4.5:
            reasons.append(f"高分好评{restaurant.rating}分")
        elif restaurant.rating_float >= 4.0:
            reasons.append(f"评分不错{restaurant.rating}分")
        
        # 价格信息
        if restaurant.cost:
            reasons.append(f"人均{restaurant.cost}元")
        
        # 营业状态
        if restaurant.open_status and restaurant.open_status.get("is_open"):
            reasons.append("营业中")
        
        # 菜系匹配
        if intent.cuisine_type:
            reasons.append(f"符合您要的{intent.cuisine_type}")
        
        return "；".join(reasons) if reasons else "综合推荐"
    
    def _generate_summary(
        self,
        intent: DiningIntent,
        restaurants: List[Restaurant]
    ) -> str:
        """
        生成推荐摘要
        
        Args:
            intent: 用户意图
            restaurants: 推荐餐厅列表
            
        Returns:
            摘要文本
        """
        if not restaurants:
            return "抱歉，未找到符合条件的餐厅"
        
        summary_parts = [f"为您找到{len(restaurants)}家餐厅"]
        
        if intent.cuisine_type:
            summary_parts.append(f"主打{intent.cuisine_type}")
        
        if intent.budget_range:
            budget_text = {"low": "经济实惠", "medium": "中等消费", "high": "高端消费"}
            summary_parts.append(budget_text.get(intent.budget_range, ""))
        
        # 距离信息
        avg_distance = sum(r.distance for r in restaurants[:3]) / min(3, len(restaurants))
        summary_parts.append(f"平均距离{int(avg_distance)}米")
        
        return "，".join(summary_parts)
