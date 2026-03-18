"""
API v1 路由聚合
"""
from fastapi import APIRouter
from app.api.v1.endpoints import auth, user, dining, travel, template, health, map_services, voice, ai_config, learning

api_router = APIRouter()

# 注册各模块路由
api_router.include_router(auth.router, prefix="/auth", tags=["认证"])
api_router.include_router(user.router, prefix="/user", tags=["用户"])
api_router.include_router(dining.router, prefix="/dining", tags=["智能餐饮"])
api_router.include_router(travel.router, prefix="/travel", tags=["智能出行"])
api_router.include_router(template.router, prefix="/templates", tags=["模板管理"])
api_router.include_router(health.router, prefix="/health", tags=["健康档案"])
api_router.include_router(map_services.router, prefix="/map-services", tags=["地图服务"])
api_router.include_router(voice.router, prefix="/voice", tags=["语音助手"])
api_router.include_router(ai_config.router, prefix="/ai-config", tags=["AI模型配置"])
api_router.include_router(learning.router, prefix="/learning", tags=["学习模式"])
