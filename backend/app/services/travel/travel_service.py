"""
智能出行服务
"""
import asyncio
import json
from datetime import date, timedelta
from typing import Optional, List, Dict
from app.services.user.ai_client import DeepSeekClient, AMapWeatherClient
from app.services.travel.amap_service import AMapService
from app.schemas.travel import (
    DayItinerary, 
    ActivityItem,
    Attraction,
    Location,
    RouteInfo,
    RealTimeWeather,
    MapConfig,
    DayTimeline,
    TimelineItem
)


class TravelService:
    """
旅游规划服务
"""

    def __init__(self, deepseek_client=None):
        self.deepseek_client = deepseek_client or DeepSeekClient()
        self.weather_client = AMapWeatherClient()
        self.amap_service = AMapService()  # 高德地图服务

    async def generate_plan(
        self,
        voice_input: Optional[str] = None,
        text_input: Optional[str] = None,
        destination: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        days: Optional[int] = None,  # 新增:旅游天数参数
        preferences: Optional[List[str]] = None,
        learning_mode: bool = False,
        plan_type: str = "auto",
        attraction_mode: str = "balanced",  # 新增景点推荐模式
        user_context_snippet: Optional[str] = None,  # 用户个性化上下文
    ) -> Dict:
        """
        生成旅游规划

        Args:
            voice_input: 语音转文字输入
            text_input: 文本输入
            destination: 目的地
            start_date: 开始日期
            end_date: 结束日期
            days: 旅游天数(优先级最高)
            preferences: 偏好标签

        Returns:
            旅游规划结果
        """
        # 合并输入
        user_input = voice_input or text_input or ""

        # 如果没有明确的目的地，从输入中提取
        if not destination and user_input:
            destination = await self._extract_destination(user_input)

        # 智能提取旅游天数
        if not days and user_input:
            days = self._extract_days_from_input(user_input)
            print(f"📅 从输入中提取天数: {days}天")
        
        # 如果还是没有天数，默认2天
        if not days:
            days = 2
            
        # 计算开始和结束日期
        if not start_date:
            today = date.today()
            # 默认从下周六开始
            days_until_saturday = (5 - today.weekday()) % 7
            if days_until_saturday == 0:
                days_until_saturday = 7  # 如果今天是周六,则从下周六开始
            start_date = today + timedelta(days=days_until_saturday)
            end_date = start_date + timedelta(days=days - 1)
        elif not end_date:
            # 如果只提供了开始日期,根据天数计算结束日期
            end_date = start_date + timedelta(days=days - 1)
        
        print(f"📅 规划日期: {start_date} 至 {end_date} (共{days}天)")

        # Step 1: 并行获取城市信息和天气预报（Phase 1.1）
        city_info = None
        real_time_weather = None
        weather_forecast = None
        try:
            city_info_task = self.amap_service.get_city_info(destination)
            forecast_task = self.weather_client.get_weather_forecast(
                destination, start_date, end_date
            )
            city_info, weather_forecast = await asyncio.gather(
                city_info_task, forecast_task, return_exceptions=True
            )
            # 处理可能的异常
            if isinstance(city_info, Exception):
                print(f"获取城市信息失败: {city_info}")
                city_info = None
            if isinstance(weather_forecast, Exception):
                print(f"天气查询失败: {weather_forecast}")
                weather_forecast = None
        except Exception as e:
            print(f"获取城市信息和天气预报失败: {e}")
        
        # 利用已获取的 adcode 获取实时天气（Phase 2.2: 避免重复调用 get_city_info）
        try:
            adcode = city_info["adcode"] if city_info else None
            weather_data = await self.amap_service.get_weather(destination, adcode=adcode)
            if weather_data:
                real_time_weather = RealTimeWeather(**weather_data)
        except Exception as e:
            print(f"获取实时天气失败: {e}")
        
        # Step 3: 根据景点推荐模式搜索景点信息
        attractions_raw = []
        try:
            # 使用高德地图服务搜索景点（支持模式选择）
            attractions_raw = await self.amap_service.search_attractions(
                city=destination,
                attraction_mode=attraction_mode,
                user_preferences=preferences,
                limit=15
            )
            print(f"📍 高德API搜索到 {len(attractions_raw)} 个景点:")
            for i, attr in enumerate(attractions_raw[:5], 1):  # 只打印前5个
                print(f"  {i}. {attr.get('name', '未知')} - {attr.get('address', '')}")
        except Exception as e:
            print(f"高德地图搜索景点失败: {e}")
            # 返回空列表，由后续流程处理
            attractions_raw = []

        # Step 4: 根据天气和用户选择生成行程方案
        rain_probability = weather_forecast["overall_rain_probability"] if weather_forecast else 20
        
        # 判断生成方案类型
        should_generate_dual = False
        if plan_type == "both":
            should_generate_dual = True
        elif plan_type == "auto" and 40 <= rain_probability <= 60:
            should_generate_dual = True
        
        sunny_plan = None
        rainy_plan = None
        itinerary = None
        current_plan_type = "sunny"
        
        try:
            if should_generate_dual:
                # Phase 1.2: 并行生成双方案
                sunny_plan, rainy_plan = await asyncio.gather(
                    self._generate_itinerary(
                        destination=destination,
                        start_date=start_date,
                        end_date=end_date,
                        preferences=preferences,
                        user_input=user_input,
                        attractions=attractions_raw,
                        weather_type="sunny",
                        weather_forecast=weather_forecast,
                        user_context_snippet=user_context_snippet,
                    ),
                    self._generate_itinerary(
                        destination=destination,
                        start_date=start_date,
                        end_date=end_date,
                        preferences=preferences,
                        user_input=user_input,
                        attractions=attractions_raw,
                        weather_type="rainy",
                        weather_forecast=weather_forecast,
                        user_context_snippet=user_context_snippet,
                    )
                )
                # 默认展示晴天方案
                itinerary = sunny_plan
                current_plan_type = "sunny"
            elif plan_type == "rainy" or (plan_type == "auto" and rain_probability > 60):
                # 仅生成雨天方案
                itinerary = await self._generate_itinerary(
                    destination=destination,
                    start_date=start_date,
                    end_date=end_date,
                    preferences=preferences,
                    user_input=user_input,
                    attractions=attractions_raw,
                    weather_type="rainy",
                    weather_forecast=weather_forecast,
                    user_context_snippet=user_context_snippet,
                )
                current_plan_type = "rainy"
            else:
                # 仅生成晴天方案
                itinerary = await self._generate_itinerary(
                    destination=destination,
                    start_date=start_date,
                    end_date=end_date,
                    preferences=preferences,
                    user_input=user_input,
                    attractions=attractions_raw,
                    weather_type="sunny",
                    weather_forecast=weather_forecast,
                    user_context_snippet=user_context_snippet,
                )
                current_plan_type = "sunny"
        except Exception as e:
            print(f"DeepSeek 规划失败: {e}")
            itinerary = self._mock_itinerary(destination, start_date, end_date)

        # Step 5: 提取景点信息并规划路线
        attractions_list = []
        route_info = None
        
        try:
            # 从行程中提取景点信息
            attractions_list = self._extract_attractions_from_itinerary(
                itinerary, 
                attractions_raw
            )
            
            # 规划景点游览路线（只有当有多个景点时才规划）
            if len(attractions_list) >= 2:
                route_data = await self.amap_service.plan_scenic_route(
                    city=destination,
                    attractions=[
                        {
                            "name": attr.name,
                            "location": {
                                "longitude": attr.location.longitude,
                                "latitude": attr.location.latitude
                            }
                        }
                        for attr in attractions_list
                        if attr.location.longitude != 0 and attr.location.latitude != 0  # 过滤无效坐标
                    ]
                )
                
                if route_data:
                    route_info = RouteInfo(**route_data)
        except Exception as e:
            print(f"路线规划失败: {e}")
            import traceback
            traceback.print_exc()
        
        # Step 6: 生成地图配置
        map_config = None
        try:
            # 只有当有城市信息或有效景点时才生成地图配置
            if city_info or attractions_list:
                center = None
                if city_info:
                    center = Location(
                        longitude=city_info["center"]["longitude"],
                        latitude=city_info["center"]["latitude"]
                    )
                elif attractions_list:
                    # 使用第一个有效景点作为中心
                    valid_attractions = [a for a in attractions_list if a.location.longitude != 0]
                    if valid_attractions:
                        center = valid_attractions[0].location
                
                if center:
                    map_config = MapConfig(
                        center=center,
                        zoom=12,
                        markers=attractions_list,
                        route=route_info,
                        weather=real_time_weather
                    )
        except Exception as e:
            print(f"生成地图配置失败: {e}")
            import traceback
            traceback.print_exc()
        
        # Step 7: 生成时间轴数据
        timeline = None
        try:
            timeline = self._generate_timeline(itinerary, attractions_list)
        except Exception as e:
            print(f"生成时间轴失败: {e}")
            import traceback
            traceback.print_exc()
        
        # Step 8: 生成天气摘要
        weather_summary = weather_forecast["recommendation"] if weather_forecast else f"{destination}周末天气：晴转多云，气温15-25℃，适合出游"

        # Step 9: 生成学习模式洞察（如果启用）
        learning_insights = None
        if learning_mode:
            learning_insights = await self._generate_learning_insights(
                user_input=user_input,
                destination=destination,
                preferences=preferences,
                itinerary=itinerary,
            )

        result = {
            "title": f"{destination}{'雨天' if current_plan_type == 'rainy' else ''}周末游",
            "destination": destination,
            "itinerary": itinerary,
            "itinerary_json": json.dumps([day.model_dump() for day in itinerary], ensure_ascii=False),
            "weather_summary": weather_summary,
            "weather_json": json.dumps({"summary": weather_summary}, ensure_ascii=False),
            "route_summary": (
                f"总行程约{route_info.total_distance / 1000:.1f}公里，预计{route_info.total_duration / 3600:.1f}小时"
                if route_info and route_info.total_distance > 0
                else f"从当前位置到{destination}，预计行程2小时"
            ),
            "route_json": json.dumps(route_info.model_dump() if route_info else {"summary": "预计2小时"}, ensure_ascii=False),
            "cost_estimate": "预计花费：500-800元/人",
            "tips": [
                "建议提前预订景点门票",
                "携带防晒用品" if current_plan_type == "sunny" else "准备雨具和雨衣",
                "注意交通高峰期"
            ],
            "tickets_json": json.dumps({"links": []}, ensure_ascii=False),
            
            # 天气相关
            "weather_forecast": weather_forecast,
            "has_dual_plan": should_generate_dual,
            "current_plan_type": current_plan_type,
            
            # 新增地图相关
            "map_config": map_config.dict() if map_config else None,
            "attractions": [attr.dict() for attr in attractions_list] if attractions_list else None,
            "route": route_info.dict() if route_info else None,
            "real_time_weather": real_time_weather.dict() if real_time_weather else None,
            
            # 新增时间轴
            "timeline": timeline,
        }
        
        if should_generate_dual:
            result["sunny_plan"] = sunny_plan
            result["rainy_plan"] = rainy_plan
        
        if learning_insights:
            result["learning_insights"] = learning_insights
            result["is_learning_mode"] = True
        
        return result

    def _extract_days_from_input(self, user_input: str) -> int:
        """
        从用户输入中智能提取旅游天数
        
        Examples:
            "去北京玩3天" -> 3
            "五日游" -> 5
            "周末两天" -> 2
            "一周" -> 7
        """
        import re
        
        # 移除空格
        text = user_input.replace(" ", "")
        
        # 匹配模式: 数字+天
        patterns = [
            r'(\d+)[天日]',  # 3天, 5日
            r'([一二三四五六七八九十]+)[天日]',  # 三天, 五日
            r'(\d+)day',  # 3day
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                day_str = match.group(1)
                # 转换中文数字
                chinese_nums = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, 
                              '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
                if day_str in chinese_nums:
                    return chinese_nums[day_str]
                try:
                    return int(day_str)
                except ValueError:
                    pass
        
        # 特殊关键词匹配
        if '周末' in text or '两天' in text:
            return 2
        if '三日游' in text or '3日游' in text:
            return 3
        if '四日游' in text or '4日游' in text:
            return 4
        if '五日游' in text or '5日游' in text:
            return 5
        if '一周' in text or '七天' in text:
            return 7
        
        # 默认返回2天
        return 2
    
    async def _extract_destination(self, user_input: str) -> str:
        """
从用户输入中提取目的地
"""
        messages = [
            {
                "role": "user",
                "content": f"从以下文字中提取旅游目的地城市名称，只返回城市名：\n\n{user_input}"
            }
        ]
        try:
            result = await self.deepseek_client.chat_completion(messages, temperature=0.3, max_tokens=50)
            return result.strip()
        except Exception:
            return "苏州"  # 默认值

    async def _generate_itinerary(
        self,
        destination: str,
        start_date: date,
        end_date: date,
        preferences: Optional[List[str]],
        user_input: str,
        attractions: List[Dict],
        weather_type: str = "sunny",
        weather_forecast: Optional[Dict] = None,
        user_context_snippet: Optional[str] = None,
    ) -> List[DayItinerary]:
        """
生成详细行程
"""
        days = (end_date - start_date).days + 1

        attractions_text = "\n".join([
            f"- {attr.get('title', 'unknown')}: {attr.get('content', '')[:100]}"
            for attr in attractions[:5]
        ]) if attractions else "请根据常识推荐"

        # 生成天气约束提示
        weather_constraint = self._generate_weather_constraint(weather_type, weather_forecast)

        # 用户个性化上下文
        context_block = ""
        if user_context_snippet:
            context_block = f"\n{user_context_snippet}\n"

        prompt = f"""
请为用户生成 {destination} 的 {days} 天旅游行程规划。
{context_block}
用户需求：{user_input}
偏好：{', '.join(preferences) if preferences else '常规游览'}
景点参考：
{attractions_text}

{weather_constraint}

【重要原则】：
1. 用户的想法和偏好是第一优先级，必须充分尊重
2. 天气因素是第二优先级，需要合理考虑并给出建议
3. 我们的默认建议是第三优先级，作为补充参考

如果用户明确表达想去某个地方或做某事，即使天气不太适合，也应该：
- 优先安排用户想要的活动
- 同时给出天气相关的实用建议和注意事项
- 提供应对措施（如带雨具、调整时间等）
- 温和地建议备选方案，但不强制改变用户计划

请生成详细的日程安排，包括：
- 每天的活动时间、地点、描述
- 考虑合理的游览时间和休息
- 提供实用建议

请以 JSON 格式返回，格式如下：
{{
    "days": [
        {{
            "date": "{start_date}",
            "day_title": "第一天：...",
            "activities": [
                {{
                    "time": "09:00",
                    "title": "活动名称",
                    "description": "活动描述",
                    "location": "地点",
                    "duration": "2小时"
                }}
            ]
        }}
    ]
}}
"""

        messages = [{"role": "user", "content": prompt}]
        response = await self.deepseek_client.chat_completion(messages, temperature=0.7, max_tokens=2000)

        # 解析 JSON（增强异常处理）
        import re
        try:
            # 尝试使用非贪婪匹配提取JSON
            json_match = re.search(r'\{.*?\}(?=\s*$|\s*\n\s*```)', response, re.DOTALL)
            if not json_match:
                # 如果非贪婪失败，尝试贪婪匹配
                json_match = re.search(r'\{.*\}', response, re.DOTALL)
            
            if json_match:
                try:
                    data = json.loads(json_match.group())
                    itinerary = []
                    
                    for day_data in data.get("days", []):
                        try:
                            activities = [
                                ActivityItem(**act) for act in day_data.get("activities", [])
                            ]
                            itinerary.append(DayItinerary(
                                date=day_data.get("date", str(start_date)),
                                day_title=day_data.get("day_title", f"第{len(itinerary) + 1}天"),
                                activities=activities,
                                weather="晴"
                            ))
                        except Exception as e:
                            print(f"解析单日行程失败: {e}")
                            continue
                    
                    if itinerary:
                        return itinerary
                    
                except json.JSONDecodeError as e:
                    print(f"JSON解析失败: {e}, 原文: {json_match.group()[:200]}")
        
        except Exception as e:
            print(f"正则匹配失败: {e}")
        
        # 解析失败，返回模拟数据
        print(f"使用模拟数据，AI响应: {response[:200]}")
        return self._mock_itinerary(destination, start_date, end_date)

    def _generate_weather_constraint(self, weather_type: str, weather_forecast: Optional[Dict]) -> str:
        """生成天气约束提示"""
        if not weather_forecast:
            return "天气条件：请根据常规天气情况规划。"
        
        rain_prob = weather_forecast.get("overall_rain_probability", 20)
        forecast_days = weather_forecast.get("forecast_days", [])
        
        if weather_type == "rainy":
            weather_info = "\n".join([
                f"- {day['date']}: {day['weather_type']}，降雨概率{day['rain_probability']}%"
                for day in forecast_days
            ])
            
            return f"""
【天气条件】（降雨概率：{rain_prob}%）
{weather_info}

【天气建议】（作为参考，不强制执行）：
由于有较大降雨概率，建议：
- 优先推荐室内景点（博物馆、美术馆、购物中心、特色书店等）
- 选择交通便利、有遮蔽的场所
- 如果用户想去户外景点，安排时要考虑：
  · 提醒携带雨具
  · 选择有避雨设施的景点
  · 预留灵活调整时间
  · 提供室内备选方案
- 推荐适合雨天的特色体验（温泉、茶馆、手工体验等）
- 适当增加室内休息和用餐时间

注意：用户的意愿最重要，如果用户坚持户外活动，应给出实用的应对建议而非阻止。
"""
        else:  # sunny
            weather_info = "\n".join([
                f"- {day['date']}: {day['weather_type']}，温度{day['temperature_range']}"
                for day in forecast_days
            ])
            
            return f"""
【天气条件】（降雨概率：{rain_prob}%）
{weather_info}

【天气建议】（作为参考，不强制执行）：
天气适合户外活动，建议：
- 优先安排户外景点（公园、山水、古镇、风景区等）
- 可安排徒步、拍照、野餐等活动
- 考虑防晒和补水需求
- 午间气温较高时可安排室内活动或休息
- 如遇小概率降雨，提供备选方案

注意：仍需尊重用户想要的室内活动偏好，不要强制安排户外。
"""

    def _mock_itinerary(self, destination: str, start_date: date, end_date: date) -> List[DayItinerary]:
        """
模拟行程数据
"""
        return [
            DayItinerary(
                date=str(start_date),
                day_title=f"第一天：{destination}古城探索",
                activities=[
                    ActivityItem(
                        time="09:00",
                        title="拙政园",
                        description="游览江南四大名园之一",
                        location=f"{destination}拙政园",
                        duration="2小时",
                        ticket_link="https://example.com/ticket"
                    ),
                    ActivityItem(
                        time="12:00",
                        title="午餐：观前街美食",
                        description="品尝当地特色小吃",
                        location="观前街",
                        duration="1.5小时"
                    ),
                    ActivityItem(
                        time="14:00",
                        title="苏州博物馆",
                        description="了解苏州历史文化",
                        location="苏州博物馆",
                        duration="2小时"
                    ),
                    ActivityItem(
                        time="17:00",
                        title="平江路古街",
                        description="漫步古街，感受水乡风情",
                        location="平江路",
                        duration="2小时"
                    ),
                ],
                weather="晴 15-25℃"
            ),
            DayItinerary(
                date=str(end_date) if end_date else str(start_date + timedelta(days=1)),
                day_title=f"第二天：{destination}园林之旅",
                activities=[
                    ActivityItem(
                        time="09:00",
                        title="虎丘",
                        description="游览苏州地标景点",
                        location="虎丘山",
                        duration="2.5小时"
                    ),
                    ActivityItem(
                        time="12:00",
                        title="午餐：山塘街",
                        description="在古街品尝美食",
                        location="山塘街",
                        duration="1.5小时"
                    ),
                    ActivityItem(
                        time="14:00",
                        title="留园",
                        description="欣赏园林艺术",
                        location="留园",
                        duration="2小时"
                    ),
                    ActivityItem(
                        time="17:00",
                        title="返程",
                        description="结束愉快的旅程",
                        duration="2小时"
                    ),
                ],
                weather="多云 16-24℃"
            )
        ]

    async def _generate_learning_insights(
        self,
        user_input: str,
        destination: str,
        preferences: Optional[List[str]],
        itinerary: List[DayItinerary],
    ) -> Dict:
        """生成学习模式洞察（AI增强版）"""
        # 1. 分析并匹配决策标签（规则匹配，免费）
        decision_tags = self._analyze_decision_tags(user_input, preferences, itinerary)
        
        # Phase 1.4: 并行执行三个 AI 增强步骤（彼此独立）
        reasoning_steps, key_factors, alternatives = await asyncio.gather(
            self._generate_reasoning_steps(
                destination=destination,
                preferences=preferences, 
                decision_tags=decision_tags,
                user_input=user_input,
                itinerary=itinerary
            ),
            self._extract_key_factors_ai(
                user_input=user_input,
                destination=destination,
                preferences=preferences, 
                decision_tags=decision_tags,
                itinerary=itinerary
            ),
            self._generate_alternatives_ai(
                user_input=user_input,
                decision_tags=decision_tags, 
                destination=destination,
                itinerary=itinerary
            )
        )
        
        return {
            "decision_tags": decision_tags,
            "reasoning_steps": reasoning_steps,
            "key_factors": key_factors,
            "alternatives": alternatives,
        }

    def _analyze_decision_tags(
        self,
        user_input: str,
        preferences: Optional[List[str]],
        itinerary: List[DayItinerary]
    ) -> List[str]:
        """分析并匹配决策标签（基于关键词规则）"""
        tags = []
        
        # 关键词映射
        keywords_map = {
            "family_friendly": ["亲子", "孩子", "儿童", "小朋友", "宝宝", "小孩"],
            "low_intensity": ["不累", "轻松", "休闲", "慢节奏", "老人", "不要太累"],
            "food_focused": ["美食", "吃", "小吃", "餐厅", "特色菜", "美食家"],
            "culture_rich": ["历史", "文化", "博物馆", "古迹", "传统", "人文"],
            "nature_oriented": ["自然", "山", "湖", "公园", "风景", "户外"],
            "photo_spot": ["拍照", "打卡", "网红", "ins", "照片"],
            "budget_friendly": ["省钱", "便宜", "经济", "实惠", "穷游"],
            "time_efficient": ["时间紧", "快速", "高效", "一日游"],
            "elderly_friendly": ["老人", "父母", "长辈", "爷爷", "奶奶"],
        }
        
        # 合并输入文本
        input_text = (user_input or "") + " " + " ".join(preferences or [])
        input_lower = input_text.lower()
        
        # 匹配标签
        for tag, keywords in keywords_map.items():
            if any(kw in input_lower for kw in keywords):
                tags.append(tag)
        
        # 默认添加天气规避标签
        if "weather_aware" not in tags:
            tags.append("weather_aware")
        
        # 限制最多5个标签
        return tags[:5]

    async def _generate_reasoning_steps(
        self,
        destination: str,
        preferences: Optional[List[str]],
        decision_tags: List[str],
        user_input: str,
        itinerary: List[DayItinerary]
    ) -> List[str]:
        """生成推理步骤（AI增强版）"""
        steps = [
            f"📍 确定目的地：{destination}",
            f"👥 识别用户需求：{'、'.join(preferences) if preferences else '常规游览'}",
        ]
        
        # 提取行程摘要（用于AI分析）
        itinerary_summary = self._extract_itinerary_summary(itinerary)
        
        # 使用AI生成个性化的推理解释
        try:
            ai_explanation = await self._ai_generate_reasoning(
                user_input=user_input,
                destination=destination,
                preferences=preferences,
                decision_tags=decision_tags,
                itinerary_summary=itinerary_summary
            )
            
            if ai_explanation:
                # 将AI生成的推理步骤添加进来
                steps.extend(ai_explanation)
        except Exception as e:
            print(f"AI推理生成失败，使用备用模板: {e}")
            # 失败时使用固定模板作为备用
            steps.extend(self._generate_fallback_steps(decision_tags))
        
        steps.append("✅ 生成完整行程，包含时间、地点、活动细节")
        
        return steps
    
    def _extract_itinerary_summary(self, itinerary: List[DayItinerary]) -> str:
        """提取行程摘要"""
        summary_parts = []
        for day in itinerary:
            activities = [act.title for act in day.activities[:3]]  # 只取前3个
            summary_parts.append(f"{day.day_title}：{', '.join(activities)}")
        return "；".join(summary_parts)
    
    async def _ai_generate_reasoning(
        self,
        user_input: str,
        destination: str,
        preferences: Optional[List[str]],
        decision_tags: List[str],
        itinerary_summary: str
    ) -> List[str]:
        """使用AI生成个性化推理步骤"""
        # 标签说明（用于AI理解）
        tag_descriptions = {
            "family_friendly": "亲子友好",
            "low_intensity": "低强度/轻松",
            "weather_aware": "天气规避",
            "food_focused": "美食导向",
            "culture_rich": "文化深度",
            "nature_oriented": "自然风光",
            "photo_spot": "打卡拍照",
            "budget_friendly": "经济实惠",
            "time_efficient": "时间高效",
            "elderly_friendly": "长辈友好",
        }
        
        tags_str = "、".join([tag_descriptions.get(tag, tag) for tag in decision_tags])
        
        prompt = f"""你是一个旅游规划专家。请根据以下信息，用简洁的语言解释规划思路（3-5条，每条1-2句话）。

用户需求：{user_input}
目的地：{destination}
考虑因素：{tags_str}
生成的行程：{itinerary_summary}

要求：
1. 针对具体情况，不要泛泛而谈
2. 解释为什么这样安排（如时间、景点选择等）
3. 体现对用户需求的理解
4. 每条以emoji开头（如🎯、🚶、⛈️、🍜等）
5. 总共100字以内

格式示例：
🎯 考虑到5岁孩子的注意力特点，选择了互动性强的拙政园，时间控制在2小时
🚶 安排了午休时间，避免连续游览造成疲劳"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = await self.deepseek_client.chat_completion(
                messages, 
                temperature=0.7, 
                max_tokens=200  # 限制长度，控制成本
            )
            
            # 解析AI返回的步骤（按行分割）
            steps = [line.strip() for line in response.strip().split('\n') if line.strip()]
            return steps[:5]  # 最多5条
            
        except Exception as e:
            print(f"AI调用失败: {e}")
            return []
    
    def _generate_fallback_steps(self, decision_tags: List[str]) -> List[str]:
        """生成备用推理步骤（当AI失败时使用）"""
        tag_steps = {
            "family_friendly": "🎯 优先筛选亲子友好景点（互动性、安全性、休息设施）",
            "low_intensity": "🚶 调整游览强度，预留充足休息时间",
            "weather_aware": "⛈️ 分析天气预报，室内外活动合理搭配",
            "food_focused": "🍜 规划美食路线，推荐特色餐厅和当地小吃",
            "culture_rich": "🏛️ 深度游览历史文化景点",
            "budget_friendly": "💰 优先推荐性价比高的景点",
        }
        
        steps = []
        for tag in decision_tags:
            if tag in tag_steps:
                steps.append(tag_steps[tag])
        
        return steps[:4]

    async def _extract_key_factors_ai(
        self,
        user_input: str,
        destination: str,
        preferences: Optional[List[str]],
        decision_tags: List[str],
        itinerary: List[DayItinerary]
    ) -> Dict[str, str]:
        """提取关键决策因素（AI增强版）"""
        itinerary_summary = self._extract_itinerary_summary(itinerary)
        
        prompt = f"""根据以下旅游规划信息，提取3个关键决策因素。

用户需求：{user_input}
目的地：{destination}
行程安排：{itinerary_summary}

要求：
1. 只返回3个因素，格式：因素名称|具体说明
2. 要具体，不要泛泛而谈
3. 每条说明15字以内

示例格式：
人群类型|亲子家庭（5岁儿童）
时间安排|每景点2小时，含休息
预算控制|人均500元/天"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = await self.deepseek_client.chat_completion(
                messages, 
                temperature=0.5, 
                max_tokens=100
            )
            
            # 解析AI返回（格式：因素名|说明）
            factors = {}
            for line in response.strip().split('\n'):
                if '|' in line:
                    key, value = line.split('|', 1)
                    factors[key.strip()] = value.strip()
            
            return factors if factors else self._extract_key_factors_fallback(user_input, decision_tags)
            
        except Exception as e:
            print(f"AI提取因素失败: {e}")
            return self._extract_key_factors_fallback(user_input, decision_tags)
    
    def _extract_key_factors_fallback(
        self,
        user_input: str,
        decision_tags: List[str]
    ) -> Dict[str, str]:
        """提取关键决策因素（备用方案）"""
        factors = {}
        text = user_input or ""
        
        if any(kw in text for kw in ["孩子", "亲子", "儿童"]):
            factors["人群类型"] = "亲子家庭"
        elif any(kw in text for kw in ["老人", "父母", "长辈"]):
            factors["人群类型"] = "家庭出游（含长辈）"
        else:
            factors["人群类型"] = "朋友/个人出游"
        
        if "low_intensity" in decision_tags:
            factors["时间安排"] = "控制游览强度，预留休息"
        elif "time_efficient" in decision_tags:
            factors["时间安排"] = "优化路线，提高效率"
        
        if "weather_aware" in decision_tags:
            factors["天气考虑"] = "室内外活动搭配"
        
        return factors

    async def _generate_alternatives_ai(
        self,
        user_input: str,
        decision_tags: List[str],
        destination: str,
        itinerary: List[DayItinerary]
    ) -> List[str]:
        """生成备选方案（AI增强版）"""
        itinerary_summary = self._extract_itinerary_summary(itinerary)
        
        prompt = f"""根据以下旅游规划，提供3个实用的备选方案建议。

用户需求：{user_input}
目的地：{destination}
计划行程：{itinerary_summary}

要求：
1. 每条建议针对可能出现的具体情况
2. 提供可行的替代方案
3. 每条20字以内
4. 实用、具体

示例：
雨天可改游苏州博物馆和诚品书店
孩子疲劳可缩短拙政园游览，增加午休
用餐可就近选择观前街小吃街"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = await self.deepseek_client.chat_completion(
                messages, 
                temperature=0.7, 
                max_tokens=120
            )
            
            # 解析AI返回的建议（按行分割）
            alternatives = [
                line.strip() 
                for line in response.strip().split('\n') 
                if line.strip() and not line.startswith('#')
            ]
            
            return alternatives[:3] if alternatives else self._generate_alternatives_fallback(decision_tags, destination)
            
        except Exception as e:
            print(f"AI生成备选方案失败: {e}")
            return self._generate_alternatives_fallback(decision_tags, destination)
    
    def _generate_alternatives_fallback(
        self,
        decision_tags: List[str],
        destination: str
    ) -> List[str]:
        """生成备选方案（备用方案）"""
        alternatives = []
        
        if "weather_aware" in decision_tags:
            alternatives.append("雨天可改游室内场馆")
        
        if "low_intensity" in decision_tags:
            alternatives.append("可根据体力调整景点停留时间")
        
        if "family_friendly" in decision_tags:
            alternatives.append("孩子疲劳可增加休息或游乐场")
        
        alternatives.append(f"出发前确认{destination}景点开放情况")
        
        return alternatives[:3]
    
    def _extract_attractions_from_itinerary(
        self,
        itinerary: List[DayItinerary],
        attractions_raw: List[Dict]
    ) -> List[Attraction]:
        """
        从行程中提取景点信息并匹配坐标
        
        Args:
            itinerary: 生成的行程列表
            attractions_raw: 原始景点数据
            
        Returns:
            景点列表（包含坐标信息）
        """
        attractions_map = {}
        
        # 建立景点名称到详细信息的映射
        for attr_raw in attractions_raw:
            if isinstance(attr_raw, dict) and "name" in attr_raw:
                attractions_map[attr_raw["name"]] = attr_raw
        
        attractions_list = []
        visit_order = 1
        
        # 遍历行程提取景点
        for day in itinerary:
            for activity in day.activities:
                # 判断是否为景点活动（排除用餐、交通等）
                if self._is_attraction_activity(activity.title):
                    # 尝试匹配已知景点 - 改进匹配逻辑
                    matched_attr = None
                    best_match_score = 0
                    
                    # 清理活动标题,去除"游览"、"参观"等前缀
                    clean_title = activity.title
                    for prefix in ["游览", "参观", "探访", "前往", "打卡"]:
                        clean_title = clean_title.replace(prefix, "")
                    clean_title = clean_title.strip()
                    
                    # 尝试匹配景点
                    for attr_name, attr_data in attractions_map.items():
                        # 计算匹配度
                        match_score = 0
                        
                        # 完全匹配
                        if attr_name == clean_title or clean_title == attr_name:
                            match_score = 100
                        # 互相包含
                        elif attr_name in clean_title:
                            match_score = 80
                        elif clean_title in attr_name:
                            match_score = 70
                        # 关键词匹配（去除"景区"、"风景区"等后缀）
                        else:
                            attr_core = attr_name.replace("景区", "").replace("风景区", "").replace("旅游区", "").strip()
                            title_core = clean_title.replace("景区", "").replace("风景区", "").replace("旅游区", "").strip()
                            if attr_core in title_core or title_core in attr_core:
                                match_score = 60
                        
                        if match_score > best_match_score:
                            best_match_score = match_score
                            matched_attr = attr_data
                    
                    print(f"🔍 活动匹配: '{activity.title}' -> '{matched_attr.get('name') if matched_attr else '未匹配'}' (得分: {best_match_score})")
                    
                    if matched_attr and best_match_score >= 60:
                        # 使用已知景点数据
                        location = matched_attr.get("location", {})
                        
                        # 确保字段类型正确（避免空列表等非字符串类型）
                        def safe_str(value, default=""):
                            """安全地将值转换为字符串"""
                            if value is None or value == [] or value == {}:
                                return default
                            return str(value) if not isinstance(value, str) else value
                        
                        attractions_list.append(Attraction(
                            id=matched_attr.get("id"),
                            name=activity.title,
                            location=Location(
                                longitude=location.get("longitude", 0),
                                latitude=location.get("latitude", 0)
                            ),
                            address=safe_str(matched_attr.get("address")),
                            type=safe_str(matched_attr.get("type")),
                            rating=safe_str(matched_attr.get("rating")),
                            cost=safe_str(matched_attr.get("cost")),
                            tel=safe_str(matched_attr.get("tel")),
                            visit_order=visit_order,
                            visit_time=activity.time,
                            duration=activity.duration
                        ))
                        visit_order += 1
        
        return attractions_list
    
    def _is_attraction_activity(self, title: str) -> bool:
        """判断活动是否为景点活动"""
        # 排除用餐、交通、休息等非景点活动
        exclude_keywords = [
            "午餐", "晚餐", "早餐", "用餐", "美食",
            "返程", "出发", "前往", "交通",
            "休息", "入住", "退房", "酒店"
        ]
        
        for keyword in exclude_keywords:
            if keyword in title:
                return False
        
        return True
    
    def _generate_timeline(
        self,
        itinerary: List[DayItinerary],
        attractions: List[Attraction]
    ) -> List[DayTimeline]:
        """
        生成可视化时间轴数据
        
        Args:
            itinerary: 行程列表
            attractions: 景点列表
            
        Returns:
            时间轴数据列表
        """
        timeline_list = []
        
        # 建立景点名称到ID的映射
        attraction_map = {attr.name: attr.id for attr in attractions}
        
        for day in itinerary:
            timeline_items = []
            
            for activity in day.activities:
                # 判断活动类型
                icon_type = self._get_activity_icon_type(activity.title)
                
                # 查找关联的景点ID
                attraction_id = None
                for attr_name, attr_id in attraction_map.items():
                    if attr_name in activity.title or activity.title in attr_name:
                        attraction_id = attr_id
                        break
                
                timeline_items.append(TimelineItem(
                    time=activity.time,
                    title=activity.title,
                    description=activity.description,
                    location=activity.location,
                    duration=activity.duration,
                    icon_type=icon_type,
                    attraction_id=attraction_id
                ))
            
            timeline_list.append(DayTimeline(
                date=day.date,
                day_title=day.day_title,
                items=timeline_items
            ))
        
        return timeline_list
    
    def _get_activity_icon_type(self, title: str) -> str:
        """
        根据活动标题判断图标类型
        
        Args:
            title: 活动标题
            
        Returns:
            图标类型：activity/meal/transport/rest
        """
        if any(keyword in title for keyword in ["午餐", "晚餐", "早餐", "用餐", "美食", "小吃"]):
            return "meal"
        elif any(keyword in title for keyword in ["返程", "出发", "前往", "交通", "乘车", "步行"]):
            return "transport"
        elif any(keyword in title for keyword in ["休息", "入住", "退房", "酒店", "民宿"]):
            return "rest"
        else:
            return "activity"
