# db.py
# 数据库配置 - 使用 PostgreSQL
import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker, scoped_session, declarative_base
from sqlalchemy.pool import QueuePool
from contextlib import contextmanager
from typing import Generator
from dotenv import load_dotenv
import logging

# 加载环境变量
load_dotenv()

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# PostgreSQL 数据库配置
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "")
POSTGRES_DATABASE = os.getenv("POSTGRES_DATABASE", "smart_mobility")

# 构建 PostgreSQL 连接URL
# 使用 psycopg2 驱动
DB_URL = f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DATABASE}"

# 连接池配置（保持原样）
POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))
MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "10"))
POOL_TIMEOUT = int(os.getenv("DB_POOL_TIMEOUT", "30"))
POOL_RECYCLE = int(os.getenv("DB_POOL_RECYCLE", "3600"))

# 创建数据库引擎 - PostgreSQL
engine = None
SessionFactory = None
ScopedSession = None

def create_engine_with_db(db_name=None):
    """创建数据库引擎"""
    global engine, SessionFactory, ScopedSession
    
    # 如果没有指定数据库名，使用配置的数据库名
    if db_name is None:
        db_name = POSTGRES_DATABASE
    
    # PostgreSQL 连接字符串
    db_url = f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{db_name}"
    
    try:
        engine = create_engine(
            db_url,
            poolclass=QueuePool,
            pool_size=POOL_SIZE,
            max_overflow=MAX_OVERFLOW,
            pool_timeout=POOL_TIMEOUT,
            pool_recycle=POOL_RECYCLE,
            pool_pre_ping=True,
            echo=os.getenv("DB_ECHO", "false").lower() == "true",
            future=True,
        )
        
        logger.info(f"PostgreSQL数据库引擎创建成功: {POSTGRES_HOST}:{POSTGRES_PORT}/{db_name}")
        
        # 创建会话工厂
        SessionFactory = sessionmaker(
            bind=engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
            class_=Session,
        )
        
        # 创建scoped session（线程安全）
        ScopedSession = scoped_session(SessionFactory)
        
        return engine
        
    except Exception as e:
        logger.error(f"创建PostgreSQL数据库引擎失败: {e}")
        raise

# 初始化创建引擎
create_engine_with_db()

# 定义数据库模型基类
Base = declarative_base()

def init_db():
    """初始化数据库，创建所有表"""
    try:
        # 首先创建数据库（如果不存在）
        # PostgreSQL 需要不同的方法
        admin_url = f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/postgres"
        admin_engine = create_engine(admin_url)
        
        with admin_engine.connect() as conn:
            # 检查数据库是否存在
            result = conn.execute(text(f"SELECT 1 FROM pg_database WHERE datname = '{POSTGRES_DATABASE}'"))
            exists = result.fetchone()
            
            if not exists:
                # 创建数据库
                conn.execute(text(f"CREATE DATABASE {POSTGRES_DATABASE}"))
                logger.info(f"数据库 '{POSTGRES_DATABASE}' 创建成功")
            else:
                logger.info(f"数据库 '{POSTGRES_DATABASE}' 已存在")
        
        admin_engine.dispose()
        
        # 重新创建引擎指向具体数据库
        create_engine_with_db(POSTGRES_DATABASE)
        
        # 导入所有模型，确保它们被注册到Base.metadata
        from models import Search_Input, Weather, Route, Ticket
        
        # 创建所有表
        Base.metadata.create_all(bind=engine)
        logger.info("数据库表创建/更新成功")
        
        # 检查表是否存在
        from sqlalchemy import inspect
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        logger.info(f"当前数据库中的表: {tables}")
        
        return True
    except Exception as e:
        logger.error(f"初始化数据库失败: {e}")
        return False

def test_connection():
    """测试数据库连接"""
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            value = result.scalar()
            if value == 1:
                logger.info("PostgreSQL数据库连接测试成功")
                return True
            else:
                logger.error(f"数据库连接测试返回异常值: {value}")
                return False
    except Exception as e:
        logger.error(f"PostgreSQL数据库连接测试失败: {e}")
        logger.error(f"请检查PostgreSQL服务是否运行，以及配置是否正确: {POSTGRES_HOST}:{POSTGRES_PORT}")
        return False

def get_db() -> Generator[Session, None, None]:
    """
    获取数据库会话（依赖注入）
    在FastAPI中使用：db: Session = Depends(get_db)
    """
    if ScopedSession is None:
        raise RuntimeError("数据库会话未初始化")
    
    db = ScopedSession()
    try:
        yield db
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"数据库操作失败，已回滚: {e}")
        raise
    finally:
        ScopedSession.remove()

@contextmanager
def db_session() -> Generator[Session, None, None]:
    """
    数据库会话上下文管理器
    """
    if ScopedSession is None:
        raise RuntimeError("数据库会话未初始化")
    
    session = ScopedSession()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error(f"数据库会话操作失败: {e}")
        raise
    finally:
        session.close()

def get_db_engine():
    """获取数据库引擎实例"""
    return engine

# 应用程序启动时自动测试连接
if __name__ != "__main__":
    # 只有在被导入时测试连接
    if test_connection():
        logger.info("PostgreSQL数据库服务已就绪")
    else:
        logger.warning("PostgreSQL数据库连接失败，某些功能可能不可用")

if __name__ == "__main__":
    # 直接运行此文件时，执行数据库测试和初始化
    print("=" * 50)
    print("PostgreSQL数据库配置测试")
    print("=" * 50)
    
    # 首先尝试初始化数据库（这会创建数据库）
    print("正在初始化数据库...")
    if init_db():
        print("✓ PostgreSQL数据库初始化成功")
    else:
        print("✗ PostgreSQL数据库初始化失败")
    
    # 然后测试连接
    if test_connection():
        print("✓ PostgreSQL数据库连接成功")
    else:
        print("✗ PostgreSQL数据库连接失败")