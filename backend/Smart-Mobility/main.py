"""
智能出行助手 - 主程序入口
集成AI搜索、天气查询、路线规划和票务功能
"""
import os
from contextlib import asynccontextmanager
from typing import Dict, Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# 加载环境变量
try:
    from dotenv import load_dotenv
    load_dotenv()
    print("✓ 环境变量加载成功")
except ImportError:
    print("提示: 未安装 python-dotenv，使用系统环境变量")

# 检查数据库可用性
try:
    from db import init_db, test_connection
    HAS_DB = True
    print("✓ 数据库模块导入成功")
except ImportError as e:
    print(f"✗ 无法导入数据库模块: {e}")
    HAS_DB = False

# 检查API路由可用性
try:
    from api.search import router as search_router
    HAS_SEARCH_API = True
    print("✓ 搜索API模块导入成功")
except ImportError as e:
    print(f"✗ 无法导入搜索API模块: {e}")
    HAS_SEARCH_API = False

# 检查AI服务配置
ALIYUN_API_KEY = os.getenv("ALIYUN_API_KEY")
HAS_AI_SERVICE = bool(ALIYUN_API_KEY)
if HAS_AI_SERVICE:
    print("✓ 阿里云AI服务已配置")
else:
    print("⚠ 未配置阿里云AI服务（某些功能可能受限）")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时初始化
    print("🚀 启动智能出行助手...")
    
    if HAS_DB:
        # 初始化数据库
        print("🔧 初始化数据库...")
        if init_db():
            print("✓ 数据库初始化成功")
        else:
            print("✗ 数据库初始化失败")
            
        # 测试数据库连接
        if test_connection():
            print("✓ 数据库连接测试成功")
        else:
            print("⚠ 数据库连接测试失败，某些功能可能不可用")
    
    print("✅ 服务启动完成")
    yield
    
    # 关闭时清理
    print("🛑 服务正在关闭...")

# 创建FastAPI应用
app = FastAPI(
    title="智能出行助手 API",
    description="集成AI搜索的智能出行助手服务，支持天气查询、路线规划、票务购买等功能",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
if HAS_SEARCH_API:
    app.include_router(search_router)
    print("✓ 搜索API路由已注册")

# 中间件 - 添加请求处理时间头
@app.middleware("http")
async def add_process_time_header(request, call_next):
    """添加请求处理时间头"""
    import time
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response

# API端点
@app.get("/")
async def root() -> Dict[str, Any]:
    """服务根端点"""
    return {
        "service": "智能出行助手",
        "version": "2.0.0",
        "status": "running",
        "modules": {
            "database": "enabled" if HAS_DB else "disabled",
            "ai_service": "enabled" if HAS_AI_SERVICE else "disabled",
            "search_api": "enabled" if HAS_SEARCH_API else "disabled"
        },
        "endpoints": {
            "api_docs": "/docs",
            "openapi_spec": "/openapi.json",
            "health_check": "/health",
            "api_info": "/api/info",
            "search": {
                "smart_search": "POST /api/search/smart",
                "search_history": "GET /api/search/history",
                "clear_history": "POST /api/search/clear-history"
            }
        }
    }

@app.get("/health")
async def health_check() -> Dict[str, Any]:
    """健康检查端点"""
    from datetime import datetime
    
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "smart_mobility_api",
        "checks": {}
    }
    
    # 数据库健康检查
    if HAS_DB:
        try:
            from db import get_db
            from sqlalchemy.orm import Session
            import tempfile
            
            # 创建一个临时会话测试连接
            with tempfile.NamedTemporaryFile() as tmp:
                health_status["checks"]["database"] = {
                    "status": "healthy" if test_connection() else "unhealthy",
                    "message": "Database connection test"
                }
        except Exception as e:
            health_status["checks"]["database"] = {
                "status": "unhealthy",
                "message": f"Database error: {str(e)}"
            }
    else:
        health_status["checks"]["database"] = {
            "status": "not_configured",
            "message": "Database module not available"
        }
    
    # 检查所有健康状态
    all_healthy = all(
        check["status"] in ["healthy", "not_configured"] 
        for check in health_status["checks"].values()
    )
    
    if not all_healthy:
        health_status["status"] = "degraded"
    
    return health_status

@app.get("/api/info")
async def api_info() -> Dict[str, Any]:
    """API信息端点"""
    return {
        "name": "Smart Mobility Assistant API",
        "version": "2.0.0",
        "description": "AI-powered mobility assistant with weather, routing, and ticketing services",
        "environment": os.getenv("ENVIRONMENT", "development"),
        "author": "Smart Mobility Team",
        "repository": "https://github.com/your-repo/smart-mobility",
        "contact": {
            "email": "support@smartmobility.example.com"
        },
        "features": {
            "ai_powered_search": HAS_AI_SERVICE,
            "weather_integration": HAS_DB,
            "route_planning": HAS_DB,
            "ticketing": HAS_DB,
            "search_history": HAS_DB and HAS_SEARCH_API
        }
    }

# 备用搜索端点（当主API不可用时）
if not HAS_SEARCH_API:
    @app.post("/api/search/smart")
    async def fallback_smart_search(query: str, user_id: int = None):
        """备用智能搜索端点"""
        import json
        from datetime import datetime
        
        # 简单模拟AI分析
        ai_analysis = {
            "intent": "general",
            "extracted_info": {
                "query": query,
                "timestamp": datetime.utcnow().isoformat()
            },
            "suggestions": f"AI服务当前不可用。您的查询是: {query}",
            "follow_up_questions": [
                "您需要查询天气吗？",
                "您需要路线规划吗？",
                "您需要购买票务吗？"
            ]
        }
        
        return {
            "success": True,
            "query": query,
            "data": {
                "ai_analysis": ai_analysis,
                "message": "此为备用服务模式，AI功能暂不可用"
            },
            "metadata": {
                "service_mode": "fallback",
                "timestamp": datetime.utcnow().isoformat()
            }
        }
    
    @app.get("/api/search/history")
    async def fallback_search_history():
        """备用搜索历史端点"""
        return {
            "success": True,
            "data": [],
            "message": "搜索历史功能当前不可用",
            "count": 0
        }

# 错误处理
@app.exception_handler(500)
async def internal_server_error_handler(request, exc):
    """500错误处理"""
    import traceback
    
    return {
        "success": False,
        "error": "Internal Server Error",
        "message": "服务器内部错误，请稍后重试",
        "request_id": request.headers.get("X-Request-ID", "unknown"),
        "timestamp": datetime.utcnow().isoformat()
    }

if __name__ == "__main__":
    # 服务器配置
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", 8000))
    DEBUG = os.getenv("DEBUG", "true").lower() == "true"
    
    # 启动信息
    print("=" * 60)
    print("🤖 智能出行助手 API 服务")
    print("=" * 60)
    print(f"📡 服务地址: http://{HOST}:{PORT}")
    print(f"📚 API文档: http://127.0.0.1:{PORT}/docs")
    print(f"🔍 OpenAPI: http://{HOST}:{PORT}/openapi.json")
    print(f"🩺 健康检查: http://{HOST}:{PORT}/health")
    print("=" * 60)
    print(f"🏗️  环境: {os.getenv('ENVIRONMENT', 'development')}")
    print(f"🐛 调试模式: {DEBUG}")
    print(f"🗄️  数据库: {'已启用' if HAS_DB else '未启用'}")
    print(f"🤖 AI服务: {'已配置' if HAS_AI_SERVICE else '未配置'}")
    print(f"🔎 搜索API: {'已注册' if HAS_SEARCH_API else '未注册'}")
    print("=" * 60)
    print("按 Ctrl+C 停止服务")
    print("=" * 60)
    
    try:
        # 启动服务器
        # 注意：当reload=True时，必须使用字符串格式
        if DEBUG:
            # 调试模式下使用字符串格式以支持热重载
            uvicorn.run(
                "main:app",  # 改为字符串格式
                host=HOST,
                port=PORT,
                reload=True,
                log_level="info",
                access_log=True,
                workers=1
            )
        else:
            # 生产模式下直接使用app对象
            uvicorn.run(
                app,  # 使用对象格式
                host=HOST,
                port=PORT,
                reload=False,
                log_level="warning",
                access_log=True,
                workers=os.cpu_count()
            )
    except Exception as e:
        print(f"❌ 服务器启动失败: {e}")
        print("可能的原因：")
        print("1. 端口被占用，请尝试其他端口")
        print("2. 缺少依赖包，请运行: pip install -r requirements.txt")
        print("3. 网络权限问题")
        input("按Enter键退出...")