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


# ===== 密码管理 =====
class PasswordChangeRequest(BaseModel):
    """修改密码请求"""
    old_password: str = Field(..., min_length=6, max_length=50)
    new_password: str = Field(..., min_length=6, max_length=50)


class PasswordResetRequest(BaseModel):
    """重置密码请求"""
    username: str = Field(..., min_length=3, max_length=50)
    email: Optional[EmailStr] = None


class MessageResponse(BaseModel):
    """通用消息响应"""
    success: bool
    message: str


# ===== 统计数据 =====
class TokenStats(BaseModel):
    """Token 统计"""
    total_earned: int = 0
    total_spent: int = 0
    current_balance: int = 0
    transaction_count: int = 0


class SignInStats(BaseModel):
    """签到统计"""
    streak_days: int = 0
    total_signins: int = 0


class UsageStats(BaseModel):
    """使用统计"""
    menu_recognition_count: int = 0
    travel_planning_count: int = 0


class UserStatsResponse(BaseModel):
    """用户统计数据响应"""
    user_id: int
    username: str
    token_stats: TokenStats
    signin_stats: SignInStats
    usage_stats: UsageStats


# ===== 用户偏好 =====
class UserPreferencesResponse(BaseModel):
    """用户偏好响应"""
    allergies: Optional[List[str]] = None
    dietary_preferences: Optional[List[str]] = None


class UserPreferencesUpdate(BaseModel):
    """更新用户偏好"""
    allergies: Optional[List[str]] = None
    dietary_preferences: Optional[List[str]] = None


# ===== 用户设置 =====
class UserSettingsResponse(BaseModel):
    """用户设置响应"""
    email: Optional[str] = None
    nickname: Optional[str] = None
    avatar_url: Optional[str] = None
    is_active: bool = True


class UserSettingsUpdate(BaseModel):
    """更新用户设置"""
    email: Optional[EmailStr] = None
    nickname: Optional[str] = None


# ===== 头像上传 =====
class AvatarUploadResponse(BaseModel):
    """头像上传响应"""
    success: bool
    message: str
    avatar_url: str


# ===== 每日状态 =====
class DailyStatusUpdate(BaseModel):
    """更新每日状态"""
    status_list: Optional[List[str]] = Field(default_factory=list, description="状态列表：生病、训练日、聚餐、熬夜、考试、工作繁忙等")
    mood: Optional[str] = Field(None, description="心情")
    energy_level: Optional[int] = Field(None, ge=1, le=10, description="能量水平：1-10")
    special_needs: Optional[str] = Field(None, description="特殊需求")


class DailyStatusResponse(BaseModel):
    """每日状态响应"""
    id: int
    user_id: int
    date: str  # ISO 格式日期
    status_list: List[str]
    mood: Optional[str] = None
    energy_level: Optional[int] = None
    special_needs: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class DailyStatusHistoryResponse(BaseModel):
    """每日状态历史记录"""
    total: int
    records: List[DailyStatusResponse]
