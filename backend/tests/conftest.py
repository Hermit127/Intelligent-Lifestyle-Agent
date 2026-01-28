"""
pytest 配置和 fixtures
"""
import asyncio
import os
from pathlib import Path
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

# 加载 backend/.env，供测试使用（含 XF_* 讯飞 API 等）
_env_path = Path(__file__).resolve().parent.parent / ".env"
if _env_path.exists():
    try:
        from dotenv import load_dotenv
        load_dotenv(dotenv_path=_env_path, override=True)
    except ImportError:
        pass

from app.main import app
from app.db.base import Base
from app.db.session import get_db
from app.models.user import User
from app.core.security import get_password_hash, create_access_token


# 测试数据库 URL（使用 PostgreSQL 测试数据库）
# 优先级：
# 1. 环境变量 TEST_DATABASE_URL（如果设置）
# 2. 如果在容器内运行（检测 DATABASE_HOST 环境变量），使用 test_db:5432
# 3. 否则使用 localhost:5433（主机运行，通过端口映射访问）
if os.getenv("TEST_DATABASE_URL"):
    TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
elif os.getenv("DATABASE_HOST") == "test_db":
    # 在容器内运行，使用容器网络
    TEST_DATABASE_URL = "postgresql+asyncpg://lifestyle_user:lifestyle_pass@test_db:5432/lifestyle_agent_test"
else:
    # 在主机运行，使用端口映射
    TEST_DATABASE_URL = "postgresql+asyncpg://lifestyle_user:lifestyle_pass@localhost:5433/lifestyle_agent_test"


@pytest_asyncio.fixture(scope="function")
async def test_engine():
    """创建测试数据库引擎"""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        future=True,
        pool_pre_ping=True,  # 测试连接是否有效
        pool_size=5,
        max_overflow=10,
    )
    
    # 创建所有表
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield engine
    
    # 清理：删除所有表
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_db(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """创建测试数据库会话"""
    async_session = sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session() as session:
        yield session


@pytest_asyncio.fixture(scope="function")
async def client(test_db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """创建测试客户端"""
    
    async def override_get_db():
        yield test_db
    
    # 覆盖依赖注入
    app.dependency_overrides[get_db] = override_get_db
    
    # 使用 ASGITransport 来测试 FastAPI 应用
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as ac:
        yield ac
    
    # 清理
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def test_user(test_db: AsyncSession) -> User:
    """创建测试用户"""
    user = User(
        username="testuser",
        email="test@example.com",
        hashed_password=get_password_hash("password123"),
        token_balance=500,
        nickname="测试用户",
    )
    test_db.add(user)
    await test_db.commit()
    await test_db.refresh(user)
    return user


@pytest_asyncio.fixture
async def auth_token(test_user: User) -> str:
    """创建认证 Token"""
    token = create_access_token(data={"sub": str(test_user.id)})
    return token


@pytest_asyncio.fixture
async def auth_headers(auth_token: str) -> dict:
    """创建认证请求头"""
    return {"Authorization": f"Bearer {auth_token}"}


@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """创建事件循环"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()
