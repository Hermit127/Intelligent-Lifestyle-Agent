"""
每日签到逻辑，供用户 API 与语音助手复用。
"""
from datetime import date, datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.user import User, TokenRecord


async def do_daily_signin(user_id: int, db: AsyncSession) -> dict:
    """
    执行每日签到：检查是否已签、更新余额与连续天数、写入 Token 记录。
    若已签到或用户不存在则抛出 HTTPException。
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )
    today = date.today()
    if user.last_signin_date and user.last_signin_date.date() == today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="今天已经签到过了",
        )
    if user.last_signin_date:
        last_date = user.last_signin_date.date()
        if (today - last_date).days == 1:
            user.signin_streak += 1
        else:
            user.signin_streak = 1
    else:
        user.signin_streak = 1
    tokens_gained = settings.TOKEN_DAILY_SIGNIN
    user.token_balance += tokens_gained
    user.last_signin_date = datetime.now(timezone.utc).replace(tzinfo=None)
    token_record = TokenRecord(
        user_id=user.id,
        amount=tokens_gained,
        balance_after=user.token_balance,
        transaction_type="signin",
        description=f"每日签到（连续{user.signin_streak}天）",
    )
    db.add(token_record)
    await db.commit()
    return {
        "success": True,
        "message": "签到成功！",
        "tokens_gained": tokens_gained,
        "new_balance": user.token_balance,
        "streak": user.signin_streak,
    }
