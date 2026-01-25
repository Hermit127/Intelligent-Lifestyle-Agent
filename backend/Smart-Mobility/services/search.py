"""
搜索服务模块
集成AI搜索和传统搜索
"""
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from datetime import datetime
import logging

from models import Search_Input, Weather, Route, Ticket
from .ali_ai_service import AliAIService, AliAIConfig

logger = logging.getLogger(__name__)

class SearchService:
    """搜索服务类"""
    
    def __init__(self, db: Session, ai_service: Optional[AliAIService] = None):
        self.db = db
        self.ai_service = ai_service
    
    async def smart_search(self, query: str, user_id: Optional[int] = None, 
                          context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        智能搜索主方法
        
        Args:
            query: 搜索查询
            user_id: 用户ID
            context: 上下文信息
            
        Returns:
            搜索结果
        """
        # 保存搜索记录
        search_record = Search_Input(
            user_id=user_id,
            search_input=query,
            search_time=datetime.utcnow()
        )
        
        result = {}
        
        # 调用AI分析查询
        if self.ai_service:
            ai_result = await self.ai_service.smart_mobility_search(query, context)
            search_record.search_type = ai_result.get("intent", "general")
            search_record.ai_response = str(ai_result)
            result["ai_analysis"] = ai_result
            
            # 根据意图执行相应搜索
            intent = ai_result.get("intent", "")
            if "weather" in intent.lower():
                result["weather_data"] = await self._search_weather(query, ai_result)
            elif "route" in intent.lower() or "路线" in query or "导航" in query:
                result["route_data"] = await self._search_route(query, ai_result)
            elif "ticket" in intent.lower() or "票" in query or "门票" in query:
                result["ticket_data"] = await self._search_ticket(query, ai_result)
        else:
            # 没有AI服务时，使用传统搜索
            search_record.search_type = "traditional"
        
        # 保存到数据库
        try:
            self.db.add(search_record)
            self.db.commit()
        except Exception as e:
            logger.error(f"保存搜索记录失败: {e}")
            self.db.rollback()
        
        return result
    
    async def _search_weather(self, query: str, ai_analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """搜索天气"""
        try:
            # 从AI分析结果中提取城市信息
            extracted = ai_analysis.get("extracted_info", {})
            city = extracted.get("city", "")
            
            if not city:
                # 尝试从查询中提取城市名（简单实现）
                import re
                patterns = [r'(.+?)的天气', r'天气(.+?)$', r'(.+?)天气']
                for pattern in patterns:
                    match = re.search(pattern, query)
                    if match:
                        city = match.group(1)
                        break
            
            if city:
                # 查询数据库
                weathers = self.db.query(Weather).filter(
                    Weather.city.like(f"%{city}%")
                ).order_by(Weather.date.desc()).limit(5).all()
                
                return [
                    {
                        "city": w.city,
                        "weather": w.weather,
                        "temperature": f"{w.min_temperature}~{w.max_temperature}°C",
                        "humidity": f"{w.humidity}%",
                        "wind": f"{w.wind_speed}m/s {w.wind_direction}",
                        "date": w.date.isoformat()
                    }
                    for w in weathers
                ]
        except Exception as e:
            logger.error(f"搜索天气失败: {e}")
        
        return []
    
    async def _search_route(self, query: str, ai_analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """搜索路线"""
        try:
            # 从AI分析结果中提取起点和终点
            extracted = ai_analysis.get("extracted_info", {})
            start = extracted.get("start_location", "")
            end = extracted.get("end_location", "")
            
            if start and end:
                routes = self.db.query(Route).filter(
                    Route.start_location.like(f"%{start}%"),
                    Route.end_location.like(f"%{end}%")
                ).all()
            else:
                # 如果没有提取到，查询所有相关路线
                routes = self.db.query(Route).filter(
                    Route.start_location.like(f"%{query}%") | 
                    Route.end_location.like(f"%{query}%")
                ).limit(10).all()
            
            return [
                {
                    "id": r.id,
                    "start": r.start_location,
                    "end": r.end_location,
                    "distance": f"{r.distance_km}km",
                    "estimated_time": f"{r.estimated_time_min}分钟",
                    "mode": r.transportation_mode
                }
                for r in routes
            ]
        except Exception as e:
            logger.error(f"搜索路线失败: {e}")
        
        return []
    
    async def _search_ticket(self, query: str, ai_analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """搜索票务"""
        try:
            extracted = ai_analysis.get("extracted_info", {})
            attraction = extracted.get("attraction", "")
            
            if not attraction:
                # 尝试从查询中提取景点名
                import re
                patterns = [r'(.+?)门票', r'(.+?)的票', r'买(.+?)的票']
                for pattern in patterns:
                    match = re.search(pattern, query)
                    if match:
                        attraction = match.group(1)
                        break
            
            if attraction:
                tickets = self.db.query(Ticket).filter(
                    Ticket.attraction_name.like(f"%{attraction}%")
                ).order_by(Ticket.date.asc()).limit(10).all()
            else:
                tickets = self.db.query(Ticket).filter(
                    Ticket.attraction_name.like(f"%{query}%")
                ).limit(10).all()
            
            return [
                {
                    "id": t.id,
                    "attraction": t.attraction_name,
                    "price": t.price,
                    "remaining": t.remaining_amount,
                    "link": t.link,
                    "date": t.date.isoformat()
                }
                for t in tickets
            ]
        except Exception as e:
            logger.error(f"搜索票务失败: {e}")
        
        return []
    
    def get_search_history(self, user_id: Optional[int] = None, limit: int = 20) -> List[Dict[str, Any]]:
        """获取搜索历史"""
        query = self.db.query(Search_Input)
        
        if user_id:
            query = query.filter(Search_Input.user_id == user_id)
        
        history = query.order_by(Search_Input.search_time.desc()).limit(limit).all()
        
        return [
            {
                "id": h.id,
                "query": h.search_input,
                "time": h.search_time.isoformat(),
                "type": h.search_type,
                "user_id": h.user_id
            }
            for h in history
        ]