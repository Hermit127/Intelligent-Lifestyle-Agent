"""
智能出行服务
"""
import json
from datetime import datetime, date, timedelta
from typing import Optional, List, Dict
from app.services.ai_client import DeepSeekClient, TavilyClient
from app.schemas.travel import DayItinerary, ActivityItem


class TravelService:
    """旅游规划服务"""
    
    def __init__(self):
        self.deepseek_client = DeepSeekClient()
        self.tavily_client = TavilyClient()
    
    async def generate_plan(
        self,
        voice_input: Optional[str] = None,
        text_input: Optional[str] = None,
        destination: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        preferences: Optional[List[str]] = None,
    ) -> Dict:
        """
        生成旅游规划
        
        Args:
            voice_input: 语音转文字输入
            text_input: 文字输入
            destination: 目的地
            start_date: 开始日期
            end_date: 结束日期
            preferences: 偏好标签
        
        Returns:
            旅游规划结果
        """
        # 合并输入
        user_input = voice_input or text_input or ""
        
        # 如果没有明确的目的地，从输入中提取
        if not destination and user_input:
            destination = await self._extract_destination(user_input)
        
        # 如果没有日期，默认周末
        if not start_date:
            today = date.today()
            days_until_saturday = (5 - today.weekday()) % 7
            start_date = today + timedelta(days=days_until_saturday)
            end_date = start_date + timedelta(days=1)
        
        # Step 1: 搜索景点信息
        try:
            attractions = await self.tavily_client.search_attractions(destination)
        except Exception as e:
            print(f"Tavily 搜索失败: {e}")
            attractions = []
        
        # Step 2: 使用 DeepSeek 生成行程
        try:
            itinerary = await self._generate_itinerary(
                destination=destination,
                start_date=start_date,
                end_date=end_date,
                preferences=preferences,
                user_input=user_input,
                attractions=attractions,
            )
        except Exception as e:
            print(f"DeepSeek 规划失败: {e}")
            # 使用模拟数据
            itinerary = self._mock_itinerary(destination, start_date, end_date)
        
        # Step 3: 获取天气信息（模拟）
        weather_summary = f"{destination}周末天气：晴转多云，气温15-25℃，适合出游"
        
        return {
            "title": f"{destination}周末游",
            "destination": destination,
            "itinerary": itinerary,
            "itinerary_json": json.dumps([day.model_dump() for day in itinerary], ensure_ascii=False),
            "weather_summary": weather_summary,
            "weather_json": json.dumps({"summary": weather_summary}, ensure_ascii=False),
            "route_summary": f"从当前位置到{destination}，预计行程2小时",
            "route_json": json.dumps({"summary": "预计2小时"}, ensure_ascii=False),
            "cost_estimate": "预计花费：500-800元/人",
            "tips": [
                "建议提前预订景点门票",
                "携带防晒用品",
                "注意交通高峰期"
            ],
            "tickets_json": json.dumps({"links": []}, ensure_ascii=False),
        }
    
    async def _extract_destination(self, user_input: str) -> str:
        """从用户输入中提取目的地"""
        messages = [
            {
                "role": "user",
                "content": f"从以下文字中提取旅游目的地城市名称，只返回城市名：\n\n{user_input}"
            }
        ]
        try:
            result = await self.deepseek_client.chat_completion(messages, temperature=0.3, max_tokens=50)
            return result.strip()
        except:
            return "苏州"  # 默认值
    
    async def _generate_itinerary(
        self,
        destination: str,
        start_date: date,
        end_date: date,
        preferences: Optional[List[str]],
        user_input: str,
        attractions: List[Dict],
    ) -> List[DayItinerary]:
        """生成详细行程"""
        days = (end_date - start_date).days + 1
        
        attractions_text = "\n".join([
            f"- {attr.get('title', 'unknown')}: {attr.get('content', '')[:100]}"
            for attr in attractions[:5]
        ]) if attractions else "请根据常识推荐"
        
        prompt = f"""请为用户生成 {destination} 的 {days} 天旅游行程规划。

用户需求：{user_input}
偏好：{', '.join(preferences) if preferences else '常规游览'}
景点参考：
{attractions_text}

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
        
        # 解析 JSON
        import re
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            data = json.loads(json_match.group())
            itinerary = []
            for day_data in data.get("days", []):
                activities = [
                    ActivityItem(**act) for act in day_data.get("activities", [])
                ]
                itinerary.append(DayItinerary(
                    date=day_data["date"],
                    day_title=day_data["day_title"],
                    activities=activities,
                    weather="晴"
                ))
            return itinerary
        
        # 解析失败，返回模拟数据
        return self._mock_itinerary(destination, start_date, end_date)
    
    def _mock_itinerary(self, destination: str, start_date: date, end_date: date) -> List[DayItinerary]:
        """模拟行程数据"""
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
