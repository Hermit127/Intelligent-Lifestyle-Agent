"""
餐厅推荐服务
基于用户自然语言输入，解析饮食意图并推荐合适的餐厅
"""
import json
from typing import List, Dict, Tuple, Optional, Any
from openai import AsyncOpenAI
from app.core.config import settings
from app.services.context.weather_context_service import WeatherContext, WeatherContextService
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

    CUISINE_SYNONYMS = {
        "火锅": ["火锅", "串串", "麻辣烫", "冒菜", "涮"],
        "日料": ["日料", "寿司", "刺身", "居酒屋", "拉面"],
        "川菜": ["川菜", "川味", "麻辣", "水煮", "回锅"],
        "粤菜": ["粤菜", "广式", "烧腊", "点心"],
        "烧烤": ["烧烤", "烤串", "烤肉", "BBQ"],
        "西餐": ["西餐", "牛排", "意面", "披萨"],
    }

    MEAL_EXCLUDE_TERMS = ["奶茶", "果茶", "饮品", "甜品", "咖啡", "蛋糕", "冰淇淋"]
    VALID_BUDGET = {"low", "medium", "high"}
    VALID_TASTE = {"light", "heavy", "normal"}
    VALID_MEAL_TIME = {"breakfast", "lunch", "dinner"}
    
    def __init__(self):
        self.amap_service = AMapService()
        # 使用主力模型（默认豆包）进行意图理解
        self.ai_client = AsyncOpenAI(
            api_key=settings.DOUBAO_API_KEY or settings.DEEPSEEK_API_KEY,
            base_url=settings.DOUBAO_API_BASE or settings.DEEPSEEK_API_BASE,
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

        # 接收前端结构化约束，覆盖或补充模型解析结果
        if request.explicit_cuisine_type:
            intent.cuisine_type = request.explicit_cuisine_type.strip()
        if request.must_match_keywords:
            base_terms = self._normalize_terms(intent.core_terms)
            intent.core_terms = self._dedupe_terms(base_terms + self._normalize_terms(request.must_match_keywords))
        if request.exclude_keywords:
            base_excludes = self._normalize_terms(intent.exclude_terms)
            intent.exclude_terms = self._dedupe_terms(base_excludes + self._normalize_terms(request.exclude_keywords))

        print(f"🤖 AI解析意图: cuisine_type={intent.cuisine_type}, keywords={intent.keywords}, budget={intent.budget_range}")
        weather_context = await self._build_weather_context(
            request.user_location.longitude,
            request.user_location.latitude,
        )
        
        # 2. 构造搜索参数并搜索
        restaurants = await self._search_restaurants_by_intent(
            intent=intent,
            location=(request.user_location.longitude, request.user_location.latitude),
            radius=request.radius,
            limit=request.limit * 2  # 多搜索一些，用于后续筛选
        )
        
        print(f"📊 搜索到 {len(restaurants)} 个餐厅")

        # 3. 严格过滤（排序前）
        filtered_restaurants, filter_stats = self._apply_hard_filters(
            restaurants=restaurants,
            intent=intent,
            strict_filtering=request.strict_filtering,
        )

        print(f"🧹 严格过滤后剩余 {len(filtered_restaurants)} 个餐厅")
        
        # 4. 综合排序
        ranked_restaurants = self._rank_restaurants(
            restaurants=filtered_restaurants,
            intent=intent,
            weather_context=weather_context,
            limit=request.limit
        )
        
        print(f"⭐ 排序后返回 {len(ranked_restaurants)} 个餐厅")
        
        # 5. 生成推荐理由
        for restaurant in ranked_restaurants:
            restaurant.recommendation_reason = self._generate_recommendation_reason(
                restaurant=restaurant,
                intent=intent,
                weather_context=weather_context,
            )
        
        # 6. 生成推荐摘要
        summary = self._generate_summary(intent, ranked_restaurants, weather_context)
        comparison_table = self._build_comparison_table(ranked_restaurants)
        attractions = await self.amap_service.search_nearby_attractions(
            location=(request.user_location.longitude, request.user_location.latitude),
            radius=min(max(request.radius, 1500), 5000),
            limit=6,
        )
        
        return RestaurantRecommendationResponse(
            success=True,
            intent=intent,
            restaurants=ranked_restaurants,
            total_count=len(ranked_restaurants),
            search_radius=request.radius,
            recommendation_summary=summary,
            filter_stats=filter_stats,
            comparison_table=comparison_table,
            attractions=attractions,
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
8. core_terms: 严格筛选核心词列表（至少包含菜系词或主需求词）
9. exclude_terms: 明确排除词列表（用户表达“不想要/不要/排除”的内容）
10. confidence: 0到1之间的置信度

重要约束：
- 若用户明确提到菜系（如火锅），core_terms必须包含该词或等价词。
- 若用户需求是正餐类（火锅/川菜/烧烤等），exclude_terms默认加入["奶茶","饮品","甜品"]，除非用户明确要这些。
- 只返回合法JSON对象，不要markdown，不要代码块，不要解释文本。

只返回JSON，不要其他解释。"""

        try:
            response = await self.ai_client.chat.completions.create(
                model=settings.DOUBAO_MODEL or settings.REACT_LLM_MODEL,
                messages=[
                    {"role": "system", "content": "你是一个专业的饮食意图分析助手，只返回JSON格式的结果。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            content = response.choices[0].message.content.strip()
            intent_data = self._extract_json(content)
            normalized = self._normalize_intent_data(intent_data)
            return DiningIntent(**normalized)
            
        except Exception as e:
            print(f"解析用户意图失败: {e}")
            return self._build_rule_based_intent(user_input)
    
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
        if intent.core_terms:
            keywords.extend(intent.core_terms)

        keywords = self._dedupe_terms(keywords)[:6]
        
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
        weather_context: Optional[WeatherContext],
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
            if weather_context and weather_context.is_rainy and distance_km <= 1:
                score += 18 * weather_context.dining_weights.get("nearby_restaurant_boost", 1.0)
            
            # 评分分数（满分5分，转换为40分）
            if r.get("rating_float", 0) > 0:
                score += r["rating_float"] * 8
            
            # 营业状态分数
            if r.get("open_status", {}).get("is_open", False):
                score += 20
            if weather_context and weather_context.is_rainy and r.get("open_status", {}).get("is_open", False):
                score += 8 * weather_context.dining_weights.get("indoor_restaurant_boost", 1.0)
            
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
                recommendation_score=score,
                matched_terms=r.get("matched_terms", []),
                amap_link=r.get("amap_link"),
                image_url=r.get("image_url"),
                photo_urls=r.get("photo_urls", []),
            )
            
            scored_restaurants.append(restaurant)
        
        # 按分数降序排序
        scored_restaurants.sort(key=lambda x: x.recommendation_score, reverse=True)
        
        return scored_restaurants[:limit]

    def _build_comparison_table(self, restaurants: List[Restaurant]) -> List[Dict[str, Any]]:
        """构建货比三家数据，便于前端直接展示对比。"""
        top3 = restaurants[:3]
        if not top3:
            return []

        rows: List[Dict[str, Any]] = []
        for idx, item in enumerate(top3, start=1):
            value_score = round(item.rating_float * 10 - (item.cost_int / 20 if item.cost_int > 0 else 0), 2)
            rows.append({
                "rank": idx,
                "name": item.name,
                "distance": item.distance,
                "rating": item.rating,
                "rating_float": item.rating_float,
                "cost": item.cost,
                "cost_int": item.cost_int,
                "recommendation_score": round(item.recommendation_score, 2),
                "value_score": value_score,
                "amap_link": item.amap_link,
                "image_url": item.image_url,
            })
        return rows
    
    def _generate_recommendation_reason(
        self,
        restaurant: Restaurant,
        intent: DiningIntent,
        weather_context: Optional[WeatherContext] = None,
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
        if weather_context and weather_context.is_rainy and restaurant.distance <= 1000:
            reasons.append("雨天优先就近安排")
        
        # 菜系匹配
        if intent.cuisine_type:
            reasons.append(f"符合您要的{intent.cuisine_type}")

        if restaurant.matched_terms:
            reasons.append(f"命中关键词: {'/'.join(restaurant.matched_terms[:3])}")
        
        return "；".join(reasons) if reasons else "综合推荐"

    def _extract_json(self, content: str) -> Dict[str, Any]:
        """从模型响应中提取JSON对象。"""
        text = (content or "").strip()
        if "```json" in text:
            text = text.split("```json", 1)[1].split("```", 1)[0].strip()
        elif "```" in text:
            text = text.split("```", 1)[1].split("```", 1)[0].strip()
        elif "{" in text and "}" in text:
            text = text[text.find("{"): text.rfind("}") + 1]
        return json.loads(text)

    def _normalize_terms(self, terms: Optional[List[str]]) -> List[str]:
        if not terms:
            return []
        out = []
        for t in terms:
            if t is None:
                continue
            s = str(t).strip()
            if s:
                out.append(s)
        return out

    def _dedupe_terms(self, terms: List[str]) -> List[str]:
        seen = set()
        out = []
        for t in terms:
            key = t.lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(t)
        return out

    def _normalize_intent_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(data, dict):
            raise ValueError("intent data must be object")

        cuisine_type = data.get("cuisine_type")
        if cuisine_type is not None:
            cuisine_type = str(cuisine_type).strip() or None

        keywords = self._normalize_terms(data.get("keywords"))
        core_terms = self._normalize_terms(data.get("core_terms"))
        exclude_terms = self._normalize_terms(data.get("exclude_terms"))

        if not core_terms:
            if cuisine_type:
                core_terms.append(cuisine_type)
            core_terms.extend(keywords[:2])

        taste_preference = data.get("taste_preference")
        if taste_preference is not None:
            taste_preference = str(taste_preference).strip().lower() or None
            if taste_preference not in self.VALID_TASTE:
                taste_preference = None

        budget_range = data.get("budget_range")
        if budget_range is not None:
            budget_range = str(budget_range).strip().lower() or None
            if budget_range not in self.VALID_BUDGET:
                budget_range = None

        meal_time = data.get("meal_time")
        if meal_time is not None:
            meal_time = str(meal_time).strip().lower() or None
            if meal_time not in self.VALID_MEAL_TIME:
                meal_time = None

        party_size = data.get("party_size")
        if isinstance(party_size, str) and party_size.strip().isdigit():
            party_size = int(party_size.strip())
        if not isinstance(party_size, int) or party_size <= 0:
            party_size = None

        confidence = data.get("confidence")
        try:
            confidence = float(confidence)
        except Exception:
            confidence = 0.6
        confidence = min(max(confidence, 0.0), 1.0)

        # 正餐类默认排除饮品/甜品，降低误召回
        if cuisine_type and cuisine_type in {"火锅", "川菜", "粤菜", "烧烤", "西餐", "日料"}:
            exclude_terms = self._dedupe_terms(exclude_terms + self.MEAL_EXCLUDE_TERMS)

        return {
            "cuisine_type": cuisine_type,
            "keywords": self._dedupe_terms(keywords),
            "taste_preference": taste_preference,
            "budget_range": budget_range,
            "party_size": party_size,
            "meal_time": meal_time,
            "special_requirements": self._normalize_terms(data.get("special_requirements")),
            "core_terms": self._dedupe_terms(core_terms),
            "exclude_terms": exclude_terms,
            "confidence": confidence,
        }

    def _build_rule_based_intent(self, user_input: str) -> DiningIntent:
        """当模型解析失败时，使用规则兜底，避免返回过宽泛结果。"""
        text = (user_input or "").strip()
        cuisine_type = None
        core_terms: List[str] = []
        exclude_terms: List[str] = []

        for cuisine, terms in self.CUISINE_SYNONYMS.items():
            if any(term.lower() in text.lower() for term in terms):
                cuisine_type = cuisine
                core_terms.extend(terms[:2])
                break

        if "不要" in text or "不想" in text or "排除" in text:
            for t in self.MEAL_EXCLUDE_TERMS:
                if t in text:
                    exclude_terms.append(t)

        if cuisine_type in {"火锅", "川菜", "粤菜", "烧烤", "西餐", "日料"}:
            exclude_terms = self._dedupe_terms(exclude_terms + self.MEAL_EXCLUDE_TERMS)

        if not core_terms and text:
            core_terms = [text[:8]]

        return DiningIntent(
            cuisine_type=cuisine_type,
            keywords=self._dedupe_terms([cuisine_type] if cuisine_type else []),
            core_terms=self._dedupe_terms(core_terms),
            exclude_terms=self._dedupe_terms(exclude_terms),
            confidence=0.55,
        )

    def _expand_terms(self, terms: List[str]) -> List[str]:
        expanded: List[str] = []
        for term in terms:
            expanded.append(term)
            synonyms = self.CUISINE_SYNONYMS.get(term, [])
            expanded.extend(synonyms)
        return self._dedupe_terms(expanded)

    def _apply_hard_filters(
        self,
        restaurants: List[Dict],
        intent: DiningIntent,
        strict_filtering: bool,
    ) -> Tuple[List[Dict], Dict[str, Any]]:
        if not strict_filtering:
            return restaurants, {
                "strict_filtering": False,
                "before_count": len(restaurants),
                "after_count": len(restaurants),
                "filtered_reasons": {},
            }

        base_terms = self._normalize_terms(intent.core_terms) + self._normalize_terms(intent.keywords)
        if intent.cuisine_type:
            base_terms.append(intent.cuisine_type)
        include_terms = self._expand_terms(self._dedupe_terms(base_terms))
        exclude_terms = self._dedupe_terms(self._normalize_terms(intent.exclude_terms))

        filtered: List[Dict] = []
        reasons: Dict[str, int] = {"exclude_term_hit": 0, "core_term_miss": 0}

        for item in restaurants:
            text = " ".join([
                str(item.get("name", "")),
                str(item.get("type", "")),
                str(item.get("address", "")),
                str(item.get("business_area", "")),
            ]).lower()

            if exclude_terms and any(t.lower() in text for t in exclude_terms):
                reasons["exclude_term_hit"] += 1
                continue

            matched_terms = [t for t in include_terms if t.lower() in text]
            if include_terms and not matched_terms:
                reasons["core_term_miss"] += 1
                continue

            row = dict(item)
            row["matched_terms"] = self._dedupe_terms(matched_terms)
            filtered.append(row)

        return filtered, {
            "strict_filtering": True,
            "before_count": len(restaurants),
            "after_count": len(filtered),
            "filtered_reasons": reasons,
            "include_terms": include_terms,
            "exclude_terms": exclude_terms,
        }
    
    def _generate_summary(
        self,
        intent: DiningIntent,
        restaurants: List[Restaurant],
        weather_context: Optional[WeatherContext] = None,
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
        
        summary = "，".join(summary_parts)
        if weather_context and weather_context.is_rainy:
            summary += "，已按雨天近距离/室内优先加权"
        elif weather_context and weather_context.is_hot:
            summary += "，已按高温场景偏向清淡补水型选择"
        elif weather_context and weather_context.is_cold:
            summary += "，已按低温场景偏向热食和汤品"
        return summary

    async def _build_weather_context(self, longitude: float, latitude: float) -> Optional[WeatherContext]:
        geo = await self.amap_service.reverse_geocode((longitude, latitude))
        if not geo:
            return None
        weather = await self.amap_service.get_weather(
            city=geo.get("city_name") or "",
            adcode=geo.get("adcode"),
        )
        if not weather:
            return None
        return WeatherContextService.build(real_time_weather=weather)
