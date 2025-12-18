# models.py
from sqlalchemy import String, Integer
from sqlalchemy.orm import Mapped, mapped_column, DeclarativeBase, relationship
from sqlalchemy import Table, Column, ForeignKey, DateTime
from datetime import datetime

from db import Base

# 语音输入暂存 / 暂存后转文字变为 Search_Input
class Voice_Input(Base):
    __tablename__ = 'voice_input'
    
#    user_id

    id: Mapped[int] = mapped_column(Integer, primary_key=True)


# 搜索输入
class Search_Input(Base):
    __tablename__ = 'search_input'

#    user_id

    id: Mapped[int] = mapped_column(Integer, primary_key=True)


# 每日日程
class Schedule(Base):
    __tablename__ = 'schedule'

#    user_id

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    destination : Mapped[String] = mapped_column(String(64), nullable=False, index=True)                    # 目的地
    date : Mapped[DateTime] = mapped_column(DateTime, nullable=False, index=True)                           # 日期
    weather : Mapped[String] = mapped_column(String(64), nullable=False, index=True)                        # 天气
    celsius_min : Mapped[float] = mapped_column(float, nullable=False, index=True)                          # 最低温度
    celsius_max : Mapped[float] = mapped_column(float, nullable=False, index=True)                          # 最高温度
    travel_recommendation : Mapped[String] = mapped_column(String(64), nullable=False, index=True)          # 出行建议(目的地)
    clothing_recommendation : Mapped[String] = mapped_column(String(64), nullable=False, index=True)        # 着装建议(目的地)

    # 外键指向Schedules
    schedules_id: Mapped[int] = mapped_column(ForeignKey("schedules.id"))
    # 关系定义
    schedules: Mapped["Schedules"] = relationship("Schedules", back_populates="schedule")

# 日程表
class Schedules(Base):
    __tablename__ = 'schedules'

#    user_id

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    location : Mapped[String] = mapped_column(String(64), nullable=False, index=True)
    destination : Mapped[String] = mapped_column(String(64), nullable=False, index=True)

    Schedules : Mapped[list['Schedule']] = relationship('Schedule', back_populates="schedules")