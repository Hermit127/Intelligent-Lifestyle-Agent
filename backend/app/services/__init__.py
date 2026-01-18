"""
服务层

为了保持向后兼容，从子模块重新导出服务类
"""
import sys

# 首先创建 ai_client 模块别名，让 'from app.services.ai_client import ...' 能够工作
from app.services.user import ai_client
sys.modules['app.services.ai_client'] = ai_client

# 然后才能安全地导入 dining_service 和 travel_service（它们依赖 ai_client）
from app.services.dining import dining_service as _dining_service
from app.services.travel import travel_service as _travel_service

# 创建模块别名，使得 'from app.services.dining_service import DiningService' 能够工作
sys.modules['app.services.dining_service'] = _dining_service
sys.modules['app.services.travel_service'] = _travel_service

__all__ = ["ai_client"]
