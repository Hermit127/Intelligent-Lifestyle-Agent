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
        """
        if not self.ai_service:
            raise ValueError("AI服务不可用，无法生成行程表")

        # 构建极其严格的行程生成提示词
        system_prompt = """你是一个JSON生成器，必须严格按照以下格式生成JSON数据。
## 强制性指令（必须遵守）：
1. 你只能输出JSON，不能有任何其他文字
2. JSON结构必须完全匹配以下模板，不能有任何偏差
3. 所有键名必须是英文小写，不能使用中文键名

## 模板（必须完全匹配）：
{
    "title": "这里是行程标题",
    "description": "这里是行程描述",
    "days": [
        {
            "day": 1,
            "date": "2024-01-27",
            "activities": [
                {
                    "begin_time": "09:00",
                    "end_time": "12:00",
                    "activity": "这里是活动描述",
                    "location": "这里是地点",
                    "notes": "这里是备注"
                }
            ]
        }
    ]
}

## 禁止事项：
- 禁止使用中文键名（如"上午"、"中午"、"日期"、"day1"、"day2"等）
- 禁止添加任何额外的键
- 禁止修改键名的大小写
- 禁止在JSON外添加任何解释性文字

## 当前任务：
用户请求：规划上海三日游行程

## 必须生成的JSON示例：
{
    "title": "上海三日游经典行程",
    "description": "涵盖上海主要景点的三日游行程安排",
    "days": [
        {
            "day": 1,
            "date": "2024-01-27",
            "activities": [
                {
                    "begin_time": "09:00",
                    "end_time": "12:00",
                    "activity": "参观上海博物馆",
                    "location": "上海博物馆",
                    "notes": "免费参观，建议提前预约"
                },
                {
                    "begin_time": "14:00",
                    "end_time": "17:00",
                    "activity": "游览外滩",
                    "location": "外滩",
                    "notes": "欣赏黄浦江两岸风景"
                }
            ]
        },
        {
            "day": 2,
            "date": "2024-01-28",
            "activities": [
                {
                    "begin_time": "10:00",
                    "end_time": "16:00",
                    "activity": "参观豫园和城隍庙",
                    "location": "豫园景区",
                    "notes": "体验上海传统文化"
                }
            ]
        },
        {
            "day": 3,
            "date": "2024-01-29",
            "activities": [
                {
                    "begin_time": "09:00",
                    "end_time": "17:00",
                    "activity": "上海迪士尼乐园游玩",
                    "location": "上海迪士尼乐园",
                    "notes": "需要提前购票"
                }
            ]
        }
    ]
}

现在，请严格生成完全符合上述示例格式的JSON，不要有任何偏差，不要有任何模板没有包含的信息。"""
    
        # 构建用户提示词
        user_prompt = f"请为以下请求生成行程JSON：{query}\n\n"
    
        if context:
            user_prompt += f"附加信息：{json.dumps(context, ensure_ascii=False)}\n\n"
    
        user_prompt += """请记住：
1. 只能输出JSON，不能有任何其他文字
2. 必须使用英文键名（title, description, days, day, date, activities, begin_time, end_time, activity, location, notes）
3. 日期请使用2024-01-27、2024-01-28、2024-01-29
4. 时间请使用24小时制（如09:00、14:30）
5. 确保days数组有3个元素（对应三天）
6. 每个day必须有activities数组，且至少包含1个活动"""

        try:
            logger.info("尝试生成结构化的行程JSON...")
        
            # 调用AI生成行程，使用非常低的temperature以保持输出一致
            response = await self.ai_service.generate_text(
                prompt=user_prompt,
                system_prompt=system_prompt,
                max_tokens=2000,
                temperature=0.01,  # 极低的温度，几乎确定性输出
                top_p=0.1  # 限制token选择
            )
        
            if not response:
                raise ValueError("AI服务返回空响应")
        
            logger.info(f"AI原始响应: {response[:500]}...")
        
            # 清理响应，提取JSON
            cleaned_response = self._clean_ai_response(response)
        
            # 尝试解析JSON
            itinerary_data = json.loads(cleaned_response)
        
            # 验证数据结构
            self._validate_itinerary_structure(itinerary_data)
        
            # 添加元数据
            itinerary_data["generated_at"] = datetime.utcnow().isoformat()
            itinerary_data["query"] = query
            itinerary_data["user_id"] = user_id
        
            return {
                "success": True,
                "data": itinerary_data,
                "message": "行程生成成功",
                "raw_response": response[:300] + "..." if len(response) > 300 else response
            }
        
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析失败: {e}")
            logger.error(f"原始响应: {response[:500] if response else '空响应'}")
            raise ValueError(f"AI返回的数据不是有效的JSON格式")
        
        except ValueError as e:
            logger.error(f"数据验证失败: {e}")
            raise ValueError(f"生成行程表失败: {str(e)}")
        
        except Exception as e:
            logger.error(f"生成行程表时发生未知错误: {e}")
            raise ValueError(f"生成行程表失败: {str(e)}")
    
    def _clean_ai_response(self, response: str) -> str:
        """
        清理AI响应，提取纯JSON
        
        Args:
            response: AI原始响应
            
        Returns:
            清理后的JSON字符串
        """
        # 如果响应已经是有效的JSON，直接返回
        try:
            json.loads(response.strip())
            return response.strip()
        except json.JSONDecodeError:
            pass
        
        # 如果响应以markdown代码块开头
        lines = response.strip().split('\n')
        
        # 检查是否是代码块
        if len(lines) > 1 and lines[0].startswith('```'):
            # 移除代码块标记
            if lines[0] == '```json' or lines[0] == '```':
                lines = lines[1:]
            
            # 检查最后一行是否是代码块结束标记
            if lines[-1] == '```':
                lines = lines[:-1]
            
            cleaned = '\n'.join(lines).strip()
            
            # 再次尝试解析
            try:
                json.loads(cleaned)
                return cleaned
            except json.JSONDecodeError:
                pass
        
        # 尝试找到第一个{和最后一个}
        start_idx = response.find('{')
        end_idx = response.rfind('}') + 1
        
        if start_idx != -1 and end_idx != 0:
            json_str = response[start_idx:end_idx]
            try:
                # 尝试解析找到的JSON字符串
                json.loads(json_str)
                return json_str
            except json.JSONDecodeError:
                # 尝试清理可能的尾部逗号
                json_str = json_str.rstrip(',')
                try:
                    json.loads(json_str)
                    return json_str
                except json.JSONDecodeError:
                    pass
        
        # 如果所有方法都失败，返回原始响应
        return response.strip()
    
    def _validate_itinerary_structure(self, data: Dict[str, Any]) -> None:
        """
        验证行程数据的结构
        
        Args:
            data: 待验证的数据
            
        Raises:
            ValueError: 如果数据结构不符合要求
        """
        required_keys = ["title", "description", "days"]
        for key in required_keys:
            if key not in data:
                raise ValueError(f"缺少必需的键: {key}")
        
        if not isinstance(data["days"], list):
            raise ValueError("days必须是数组")
        
        if len(data["days"]) == 0:
            raise ValueError("days数组不能为空")
        
        for i, day in enumerate(data["days"]):
            if not isinstance(day, dict):
                raise ValueError(f"第{i+1}天的数据必须是对象")
            
            day_required_keys = ["day", "date", "activities"]
            for key in day_required_keys:
                if key not in day:
                    raise ValueError(f"第{i+1}天缺少必需的键: {key}")
            
            if not isinstance(day["activities"], list):
                raise ValueError(f"第{i+1}天的activities必须是数组")
            
            if len(day["activities"]) == 0:
                raise ValueError(f"第{i+1}天的activities数组不能为空")
            
            for j, activity in enumerate(day["activities"]):
                if not isinstance(activity, dict):
                    raise ValueError(f"第{i+1}天第{j+1}个活动必须是对象")
                
                activity_required_keys = ["begin_time", "end_time", "activity", "location", "notes"]
                for key in activity_required_keys:
                    if key not in activity:
                        raise ValueError(f"第{i+1}天第{j+1}个活动缺少必需的键: {key}")
                
                # 验证时间格式
                if not self._is_valid_time_format(activity["begin_time"]):
                    raise ValueError(f"第{i+1}天第{j+1}个活动的begin_time格式无效: {activity['begin_time']}")
                
                if not self._is_valid_time_format(activity["end_time"]):
                    raise ValueError(f"第{i+1}天第{j+1}个活动的end_time格式无效: {activity['end_time']}")
                
                # 验证日期格式
                if not self._is_valid_date_format(day["date"]):
                    raise ValueError(f"第{i+1}天的date格式无效: {day['date']}")
    
    def _is_valid_time_format(self, time_str: str) -> bool:
        """验证时间格式 HH:MM"""
        try:
            if len(time_str) != 5:
                return False
            
            hours, minutes = time_str.split(":")
            hours_int = int(hours)
            minutes_int = int(minutes)
            
            return 0 <= hours_int <= 23 and 0 <= minutes_int <= 59
        except:
            return False
    
    def _is_valid_date_format(self, date_str: str) -> bool:
        """验证日期格式 YYYY-MM-DD"""
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
            return True
        except:
            return False
    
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
            days = itinerary_data.get("data", []).get("days", [])
            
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