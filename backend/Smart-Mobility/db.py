# db.py
# 数据库配置
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker, scoped_session, declarative_base
from sqlalchemy.pool import QueuePool
from contextlib import contextmanager
from typing import Generator
from dotenv import load_dotenv

load_dotenv()

# 定义数据库模型基类
Base = declarative_base()

