"""
智能生活服务助手 - 后端主入口
"""
import time as _time

import psutil
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from loguru import logger
from pathlib import Path
from prometheus_fastapi_instrumentator import Instrumentator
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.logging_config import setup_logging
from app.api.v1.api import api_router
from app.db.session import engine
from app.db.base import Base
from app.db.schema_patch import patch_legacy_calorie_columns, patch_legacy_user_columns
from app.services.travel.amap_service import AMapService

_startup_time: float = _time.time()


# ---------------------------------------------------------------------------
# Phase 1: HTTP request timing middleware
# ---------------------------------------------------------------------------
class TimingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = _time.perf_counter()
        response: Response = await call_next(request)
        duration_ms = round((_time.perf_counter() - start) * 1000, 2)
        response.headers["X-Process-Time"] = str(duration_ms)
        logger.info(
            "http.request method={} path={} status={} duration_ms={}",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global _startup_time
    _startup_time = _time.time()

    setup_logging()

    logger.info("启动智能生活服务助手...")
    logger.info("应用版本: {}", settings.APP_VERSION)
    logger.info("调试模式: {}", settings.DEBUG)
    _provider = (settings.PRIMARY_LLM_PROVIDER or "doubao").strip()
    _k = ((settings.DOUBAO_API_KEY or settings.DEEPSEEK_API_KEY) or "").strip()
    logger.info("PRIMARY_LLM_PROVIDER: {}", _provider)
    logger.info(
        "PRIMARY_LLM_API_KEY: {}",
        "已配置" if _k else "未配置（语音助手意图解析将失败）",
    )

    static_dir = Path("static")
    static_dir.mkdir(exist_ok=True)
    avatar_dir = static_dir / "avatars"
    avatar_dir.mkdir(exist_ok=True)
    logger.info("静态文件目录已创建: {}", static_dir.absolute())

    if settings.DEV_BYPASS_DB:
        logger.info("DEV_BYPASS_DB=True，跳过数据库初始化")
    else:
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            await patch_legacy_user_columns(engine)
            await patch_legacy_calorie_columns(engine)
        except Exception as e:
            logger.error("数据库初始化失败: {}", e)
            raise

    yield

    logger.info("关闭应用...")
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

# Phase 1: 请求计时中间件（最先执行 = 最后注册）
app.add_middleware(TimingMiddleware)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境需要限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)

# 配置静态文件服务
static_dir = Path("static")
if static_dir.exists():
    app.mount("/static", StaticFiles(directory="static"), name="static")

# 注册路由
app.include_router(api_router, prefix="/api/v1")

# Phase 3: Prometheus auto-instrumentation (must be after routes, before startup)
Instrumentator(
    should_group_status_codes=True,
    should_ignore_untemplated=True,
    excluded_handlers=["/metrics", "/health", "/docs", "/redoc", "/openapi.json"],
).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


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
    """健康检查（含 DB / Redis 连通性 & 进程资源）"""
    import redis.asyncio as aioredis
    from sqlalchemy import text

    checks: dict = {}

    # --- DB ---
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc}"

    # --- Redis ---
    try:
        r = aioredis.from_url(settings.REDIS_URL, socket_connect_timeout=2)
        await r.ping()
        await r.aclose()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {exc}"

    # --- Process resources ---
    proc = psutil.Process()
    mem = proc.memory_info()
    uptime_s = round(_time.time() - _startup_time, 1)

    overall = "healthy" if all(v == "ok" for v in checks.values()) else "degraded"

    return {
        "status": overall,
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "checks": checks,
        "process": {
            "memory_rss_mb": round(mem.rss / 1024 / 1024, 1),
            "memory_vms_mb": round(mem.vms / 1024 / 1024, 1),
            "cpu_percent": proc.cpu_percent(interval=0),
            "uptime_seconds": uptime_s,
        },
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
    )
