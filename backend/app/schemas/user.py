"""
用户相关 Schema
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field


# ===== 用户注册 / 登录 =====
class UserRegister(BaseModel):
    """用户注册"""
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=50)
    email: Optional[EmailStr] = None


class UserLogin(BaseModel):
    """用户登录"""
    username: str
    password: str


class Token(BaseModel):
    """Token 响应"""
    access_token: str
    token_type: str = "bearer"


# ===== 用户档案 =====
class UserProfile(BaseModel):
    """用户档案"""
    id: int
    username: str
    email: Optional[str] = None
    nickname: Optional[str] = None
    avatar_url: Optional[str] = None
    token_balance: int
    allergies: Optional[List[str]] = None
    dietary_preferences: Optional[List[str]] = None
    signin_streak: int = 0
    last_signin_date: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class UserProfileUpdate(BaseModel):
    """更新用户档案"""
    nickname: Optional[str] = None
    avatar_url: Optional[str] = None
    allergies: Optional[List[str]] = None
    dietary_preferences: Optional[List[str]] = None


# ===== Token 相关 =====
class TokenBalance(BaseModel):
    """Token 余额"""
    user_id: int
    balance: int
    last_updated: datetime


class TokenRecordSchema(BaseModel):
    """Token 记录"""
    id: int
    amount: int
    balance_after: int
    transaction_type: str
    description: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class SignInResponse(BaseModel):
    """签到响应"""
    success: bool
    message: str
    tokens_gained: int
    new_balance: int
    streak: int
