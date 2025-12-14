"""
用户中心 API
"""
from datetime import datetime, date
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.db.session import get_db
from app.models.user import User, TokenRecord
from app.schemas.user import (
    UserProfile,
    UserProfileUpdate,
    TokenRecordSchema,
    SignInResponse,
)
from app.core.security import get_current_user_id
from app.core.config import settings
import json

router = APIRouter()


@router.get("/profile", response_model=UserProfile)
async def get_profile(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取用户档案"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 解析 JSON 字段
    profile_data = {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "nickname": user.nickname,
        "avatar_url": user.avatar_url,
        "token_balance": user.token_balance,
        "allergies": json.loads(user.allergies) if user.allergies else None,
        "dietary_preferences": json.loads(user.dietary_preferences) if user.dietary_preferences else None,
        "signin_streak": user.signin_streak,
        "last_signin_date": user.last_signin_date,
        "created_at": user.created_at,
    }
    
    return profile_data


@router.put("/profile", response_model=UserProfile)
async def update_profile(
    profile_data: UserProfileUpdate,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """更新用户档案"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 更新字段
    if profile_data.nickname is not None:
        user.nickname = profile_data.nickname
    if profile_data.avatar_url is not None:
        user.avatar_url = profile_data.avatar_url
    if profile_data.allergies is not None:
        user.allergies = json.dumps(profile_data.allergies, ensure_ascii=False)
    if profile_data.dietary_preferences is not None:
        user.dietary_preferences = json.dumps(profile_data.dietary_preferences, ensure_ascii=False)
    
    user.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(user)
    
    return await get_profile(user_id, db)


@router.post("/signin", response_model=SignInResponse)
async def daily_signin(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """每日签到"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 检查今天是否已签到
    today = date.today()
    if user.last_signin_date and user.last_signin_date.date() == today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="今天已经签到过了"
        )
    
    # 计算连续签到天数
    if user.last_signin_date:
        last_date = user.last_signin_date.date()
        if (today - last_date).days == 1:
            user.signin_streak += 1
        else:
            user.signin_streak = 1
    else:
        user.signin_streak = 1
    
    # 更新 Token 余额
    tokens_gained = settings.TOKEN_DAILY_SIGNIN
    user.token_balance += tokens_gained
    user.last_signin_date = datetime.utcnow()
    
    # 记录交易
    token_record = TokenRecord(
        user_id=user.id,
        amount=tokens_gained,
        balance_after=user.token_balance,
        transaction_type="signin",
        description=f"每日签到（连续{user.signin_streak}天）"
    )
    
    db.add(token_record)
    await db.commit()
    
    return SignInResponse(
        success=True,
        message="签到成功！",
        tokens_gained=tokens_gained,
        new_balance=user.token_balance,
        streak=user.signin_streak,
    )


@router.get("/token/balance")
async def get_token_balance(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取 Token 余额"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    return {
        "user_id": user.id,
        "balance": user.token_balance,
        "last_updated": user.updated_at,
    }


@router.get("/token/records", response_model=List[TokenRecordSchema])
async def get_token_records(
    limit: int = 20,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取 Token 消费记录"""
    result = await db.execute(
        select(TokenRecord)
        .where(TokenRecord.user_id == user_id)
        .order_by(desc(TokenRecord.created_at))
        .limit(limit)
    )
    records = result.scalars().all()
    
    return records
