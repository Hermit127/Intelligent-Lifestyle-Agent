# models.py
from sqlalchemy import String, Integer, Float, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime

from db import Base

# 搜索输入
class Search_Input(Base):
    __tablename__ = 'search_history'
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    search_input: Mapped[str] = mapped_column(String(191), nullable=False, index=True)
    search_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    search_type: Mapped[str] = mapped_column(String(50), nullable=True, default="general")
    ai_response: Mapped[str] = mapped_column(Text, nullable=True)  # 改为Text类型

    # user_id
    user_id: Mapped[int] = mapped_column(Integer, nullable=True, index=True)

class Weather(Base):
    __tablename__ = 'weathers'
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    city: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    weather: Mapped[str] = mapped_column(String(64), nullable=False)
    min_temperature: Mapped[float] = mapped_column(Float, nullable=False)
    max_temperature: Mapped[float] = mapped_column(Float, nullable=False)
    humidity: Mapped[float] = mapped_column(Float, nullable=False)
    wind_speed: Mapped[float] = mapped_column(Float, nullable=False)
    wind_direction: Mapped[str] = mapped_column(String(64), nullable=False)
    precipitation: Mapped[float] = mapped_column(Float, nullable=False)
    date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)

class Route(Base):
    __tablename__ = 'routes'
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    start_location: Mapped[str] = mapped_column(String(191), nullable=False, index=True)
    end_location: Mapped[str] = mapped_column(String(191), nullable=False, index=True)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_time_min: Mapped[float] = mapped_column(Float, nullable=False)
    transportation_mode: Mapped[str] = mapped_column(String(64), nullable=False)

class Ticket(Base):
    __tablename__ = 'tickets'
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attraction_name: Mapped[str] = mapped_column(String(191), nullable=False, index=True)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    remaining_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    link: Mapped[str] = mapped_column(String(191), nullable=False)
    date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)

class Itinerary(Base):
    __tablename__ = 'itineraries'
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    begin_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    activity: Mapped[str] = mapped_column(String(191), nullable=False)
    location: Mapped[str] = mapped_column(String(191), nullable=False)

    # user_id
    user_id: Mapped[int] = mapped_column(Integer, nullable=True, index=True)