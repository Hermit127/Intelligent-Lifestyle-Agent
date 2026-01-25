"""
行程表服务模块
处理行程表的保存、获取和删除
"""
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from datetime import datetime
import json
import logging

from models import Itinerary
from .ali_ai_service import AliAIService

logger = logging.getLogger(__name__)

class ItineraryService:
    """行程表服务类"""
    
    def __init__(self, db: Session, ai_service: Optional[AliAIService] = None):
        self.db = db
        self.ai_service = ai_service
    
    async def generate_itinerary(self, query: str, user_id: Optional[int] = None, 
                                context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        生成行程表
        
        Args:
            query: 用户查询
            user_id: 用户ID
            context: 上下文信息
            
        Returns:
            生成的行程表
        """
        if not self.ai_service:
            raise ValueError("AI服务不可用，无法生成行程表")
        
        # 构建行程生成提示词
        system_prompt = """
        你是一个专业的行程规划师。请根据用户需求规划详细的行程表。
        
        请以JSON格式返回，包含以下结构：
        {
            "title": "行程标题",
            "description": "行程描述",
            "days": [
                {
                    "day": 1,
                    "date": "YYYY-MM-DD",
                    "activities": [
                        {
                            "begin_time": "HH:MM",
                            "end_time": "HH:MM",
                            "activity": "活动描述",
                            "location": "地点",
                            "notes": "备注信息"
                        }
                    ]
                }
            ]
        }
        
        请确保：
        1. 时间安排合理
        2. 地点之间交通时间充足
        3. 包含用餐、休息时间
        4. 活动描述具体详细
        """
        
        user_prompt = f"请帮我规划行程：{query}\n"
        if context:
            user_prompt += f"上下文信息：{json.dumps(context)}\n"
        
        # 调用AI生成行程
        response = await self.ai_service.generate_text(
            prompt=user_prompt,
            system_prompt=system_prompt
        )
        
        try:
            if response:
                # 尝试提取JSON
                json_start = response.find('{')
                json_end = response.rfind('}') + 1
                if json_start != -1 and json_end != 0:
                    json_str = response[json_start:json_end]
                    itinerary_data = json.loads(json_str)
                    
                    # 添加元数据
                    itinerary_data["generated_at"] = datetime.utcnow().isoformat()
                    itinerary_data["query"] = query
                    itinerary_data["user_id"] = user_id
                    
                    return {
                        "success": True,
                        "data": itinerary_data,
                        "raw_response": response
                    }
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"解析行程表失败: {e}")
        
        # 如果无法解析为JSON，返回原始响应
        return {
            "success": True,
            "data": {
                "title": "生成的行程",
                "description": response or "无法生成行程",
                "days": [],
                "raw_response": response,
                "query": query
            },
            "message": "生成成功"
        }
    
    def save_itinerary(self, user_id: int, itinerary_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        保存行程表到数据库
        
        Args:
            user_id: 用户ID
            itinerary_data: 行程数据
            
        Returns:
            保存结果
        """
        try:
            # 先删除用户现有的行程表（实现覆盖功能）
            deleted_count = self.db.query(Itinerary).filter(
                Itinerary.user_id == user_id
            ).delete()
            
            logger.info(f"已删除用户 {user_id} 的 {deleted_count} 条行程记录")
            
            saved_activities = []
            days = itinerary_data.get("days", [])
            
            for day_info in days:
                day_num = day_info.get("day", 1)
                activities = day_info.get("activities", [])
                
                for activity in activities:
                    # 解析时间
                    begin_time_str = activity.get("begin_time", "09:00")
                    end_time_str = activity.get("end_time", "10:00")
                    date_str = day_info.get("date", datetime.now().strftime("%Y-%m-%d"))
                    
                    # 合并日期和时间
                    begin_datetime = datetime.strptime(
                        f"{date_str} {begin_time_str}", "%Y-%m-%d %H:%M"
                    )
                    end_datetime = datetime.strptime(
                        f"{date_str} {end_time_str}", "%Y-%m-%d %H:%M"
                    )
                    
                    # 创建行程记录
                    itinerary = Itinerary(
                        user_id=user_id,
                        begin_time=begin_datetime,
                        end_time=end_datetime,
                        activity=activity.get("activity", "未指定活动"),
                        location=activity.get("location", "未指定地点")
                    )
                    
                    self.db.add(itinerary)
                    saved_activities.append({
                        "activity": itinerary.activity,
                        "location": itinerary.location,
                        "begin_time": begin_time_str,
                        "end_time": end_time_str,
                        "date": date_str
                    })
            
            self.db.commit()
            
            return {
                "success": True,
                "message": f"已保存 {len(saved_activities)} 个行程项目",
                "deleted_previous": deleted_count,
                "saved_count": len(saved_activities),
                "data": {
                    "title": itinerary_data.get("title", "我的行程"),
                    "description": itinerary_data.get("description", ""),
                    "activities": saved_activities
                }
            }
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"保存行程表失败: {e}")
            raise
    
    def get_user_itinerary(self, user_id: int) -> List[Dict[str, Any]]:
        """
        获取用户的行程表
        
        Args:
            user_id: 用户ID
            
        Returns:
            用户的行程表
        """
        try:
            itineraries = self.db.query(Itinerary).filter(
                Itinerary.user_id == user_id
            ).order_by(Itinerary.begin_time.asc()).all()
            
            # 按日期分组
            grouped_by_date = {}
            for itinerary in itineraries:
                date_key = itinerary.begin_time.strftime("%Y-%m-%d")
                if date_key not in grouped_by_date:
                    grouped_by_date[date_key] = {
                        "date": date_key,
                        "activities": []
                    }
                
                grouped_by_date[date_key]["activities"].append({
                    "id": itinerary.id,
                    "begin_time": itinerary.begin_time.strftime("%H:%M"),
                    "end_time": itinerary.end_time.strftime("%H:%M"),
                    "activity": itinerary.activity,
                    "location": itinerary.location
                })
            
            # 转换为列表并排序
            result = list(grouped_by_date.values())
            result.sort(key=lambda x: x["date"])
            
            return result
            
        except Exception as e:
            logger.error(f"获取行程表失败: {e}")
            return []
    
    def delete_user_itinerary(self, user_id: int) -> Dict[str, Any]:
        """
        删除用户的行程表
        
        Args:
            user_id: 用户ID
            
        Returns:
            删除结果
        """
        try:
            deleted_count = self.db.query(Itinerary).filter(
                Itinerary.user_id == user_id
            ).delete()
            
            self.db.commit()
            
            return {
                "success": True,
                "message": f"已删除用户 {user_id} 的 {deleted_count} 条行程记录",
                "deleted_count": deleted_count
            }
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"删除行程表失败: {e}")
            raise