"""
智能生活服务助手 - 后端主入口
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from pathlib import Path

from app.core.config import settings
from app.api.v1.api import api_router
from app.db.session import engine
from app.db.base import Base
from app.db.schema_patch import patch_legacy_calorie_columns, patch_legacy_user_columns
from app.services.travel.amap_service import AMapService


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时执行
    # 避免 Windows 控制台默认 GBK 编码导致 Emoji 输出崩溃
    print("启动智能生活服务助手...")
    print(f"应用版本: {settings.APP_VERSION}")
    print(f"调试模式: {settings.DEBUG}")
    _provider = (settings.PRIMARY_LLM_PROVIDER or "doubao").strip()
    _k = ((settings.DOUBAO_API_KEY or settings.DEEPSEEK_API_KEY) or "").strip()
    print(f"PRIMARY_LLM_PROVIDER: {_provider}")
    print(f"PRIMARY_LLM_API_KEY: {'已配置' if _k else '未配置（语音助手意图解析将失败）'}")
    
    # 创建静态文件目录
    static_dir = Path("static")
    static_dir.mkdir(exist_ok=True)
    avatar_dir = static_dir / "avatars"
    avatar_dir.mkdir(exist_ok=True)
    print(f"静态文件目录已创建: {static_dir.absolute()}")
    
    # 创建数据库表
    if settings.DEV_BYPASS_DB:
        print("DEV_BYPASS_DB=True，跳过数据库初始化")
    else:
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            await patch_legacy_user_columns(engine)
            await patch_legacy_calorie_columns(engine)
        except Exception as e:
            print(f"数据库初始化失败: {e}")
            raise
    
    yield
    
    # 关闭时执行
    print("关闭应用...")
    # 关闭 AMapService 共享 HTTP 会话（避免资源泄漏）
    amap = AMapService()
    await amap.close()


# 创建 FastAPI 应用
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="基于多模态AI的智能餐饮与旅游规划助手",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境需要限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Phase 4.1: 启用 GZip 压缩中间件
app.add_middleware(GZipMiddleware, minimum_size=1000)

# 配置静态文件服务
static_dir = Path("static")
if static_dir.exists():
    app.mount("/static", StaticFiles(directory="static"), name="static")

# 注册路由
app.include_router(api_router, prefix="/api/v1")


@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "欢迎使用智能生活服务助手 API",
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
    )
