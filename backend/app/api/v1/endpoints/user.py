"""
用户中心 API
"""
from datetime import datetime, date, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func, case

from app.db.session import get_db
from app.models.user import User, TokenRecord, DailyStatusRecord
from app.models.dining import MenuAnalysis
from app.models.preference_memory import PreferenceFact
from app.models.travel import TravelPlan
from app.schemas.user import (
    UserProfile,
    UserProfileUpdate,
    TokenRecordSchema,
    SignInResponse,
    PasswordChangeRequest,
    PasswordResetRequest,
    MessageResponse,
    UserStatsResponse,
    TokenStats,
    SignInStats,
    UsageStats,
    UserPreferencesResponse,
    UserPreferencesUpdate,
    UserSettingsResponse,
    UserSettingsUpdate,
    AvatarUploadResponse,
    DailyStatusUpdate,
    DailyStatusResponse,
    DailyStatusHistoryResponse,
    PreferredModeUpdate,
    PreferredModeResponse,
)
from app.core.security import get_current_user_id, verify_password, get_password_hash
from app.core.config import settings
from app.services.rag.retriever import PreferenceRetriever
from app.services.user.preference_merge_service import PreferenceMergeService
import json
import uuid
from pathlib import Path

router = APIRouter()


def _serialize_preference_fact(fact: PreferenceFact) -> dict:
    return {
        "id": fact.id,
        "namespace": fact.namespace,
        "key": fact.key,
        "value": json.loads(fact.value_json) if fact.value_json else None,
        "source_type": fact.source_type,
        "source_domain": fact.source_domain,
        "confidence": fact.confidence,
        "priority": fact.priority,
        "is_hard_constraint": bool(fact.is_hard_constraint),
        "allow_multiple": bool(fact.allow_multiple),
        "effective_until": fact.effective_until,
        "is_active": bool(fact.is_active),
        "summary_text": fact.summary_text,
        "created_at": fact.created_at,
        "updated_at": fact.updated_at,
    }


def _delete_avatar_file_if_local(avatar_url: str | None) -> None:
    """若头像为本地上传（/static/avatars/...），删除对应文件。"""
    if not avatar_url or not avatar_url.startswith("/static/avatars/"):
        return
    # 去掉 leading slash，相对项目根
    rel = avatar_url.lstrip("/")
    path = Path(rel)
    if path.exists() and path.is_file():
        try:
            path.unlink()
        except OSError:
            pass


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
    fact_inputs = []
    if profile_data.allergies is not None:
        fact_inputs.extend([
            {
                "namespace": "allergy",
                "key": allergy,
                "value": True,
                "source_type": "explicit_user",
                "source_domain": "profile",
                "priority": 100,
                "is_hard_constraint": True,
                "allow_multiple": False,
            }
            for allergy in profile_data.allergies
        ])
    if profile_data.dietary_preferences is not None:
        fact_inputs.extend([
            {
                "namespace": "dietary_preference",
                "key": "favorite_item",
                "value": preference,
                "source_type": "explicit_user",
                "source_domain": "profile",
                "priority": 70,
                "allow_multiple": True,
            }
            for preference in profile_data.dietary_preferences
        ])
    if fact_inputs:
        await PreferenceMergeService().merge_preferences(
            user_id=user_id,
            db=db,
            fact_inputs=fact_inputs,
        )
    
    user.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    await db.refresh(user)
    
    return await get_profile(user_id, db)


@router.post("/signin", response_model=SignInResponse)
async def daily_signin(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """每日签到"""
    from app.services.user.signin_logic import do_daily_signin

    data = await do_daily_signin(user_id, db)
    return SignInResponse(**data)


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


# ===== 密码管理 =====
@router.put("/password", response_model=MessageResponse)
async def change_password(
    password_data: PasswordChangeRequest,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """修改用户密码"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 验证旧密码
    if not verify_password(password_data.old_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="旧密码错误"
        )
    
    # 检查新旧密码是否相同
    if password_data.old_password == password_data.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="新密码不能与旧密码相同"
        )
    
    # 更新密码
    user.hashed_password = get_password_hash(password_data.new_password)
    user.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    
    return MessageResponse(
        success=True,
        message="密码修改成功"
    )


@router.post("/password/reset", response_model=MessageResponse)
async def reset_password(
    reset_data: PasswordResetRequest,
    db: AsyncSession = Depends(get_db)
):
    """重置密码（简化版本，需要邮箱验证）"""
    # 查找用户
    query = select(User).where(User.username == reset_data.username)
    if reset_data.email:
        query = query.where(User.email == reset_data.email)
    
    result = await db.execute(query)
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在或邮箱不匹配"
        )
    
    # 简化版本：返回提示信息
    # 生产环境应该发送重置链接到邮箱
    return MessageResponse(
        success=True,
        message="密码重置功能需要邮箱验证，请联系管理员或使用修改密码功能"
    )


# ===== 统计数据 =====
@router.get("/stats", response_model=UserStatsResponse)
async def get_user_stats(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取用户统计数据"""
    # 查询用户基本信息
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 统计 Token 记录
    token_stats_result = await db.execute(
        select(
            func.sum(case((TokenRecord.amount > 0, TokenRecord.amount), else_=0)).label("total_earned"),
            func.sum(case((TokenRecord.amount < 0, func.abs(TokenRecord.amount)), else_=0)).label("total_spent"),
            func.count(TokenRecord.id).label("transaction_count")
        ).where(TokenRecord.user_id == user_id)
    )
    token_stats_row = token_stats_result.first()
    
    token_stats = TokenStats(
        total_earned=int(token_stats_row.total_earned or 0),
        total_spent=int(token_stats_row.total_spent or 0),
        current_balance=user.token_balance,
        transaction_count=int(token_stats_row.transaction_count or 0)
    )
    
    # 统计签到次数
    signin_count_result = await db.execute(
        select(func.count(TokenRecord.id))
        .where(TokenRecord.user_id == user_id)
        .where(TokenRecord.transaction_type == "signin")
    )
    total_signins = signin_count_result.scalar() or 0
    
    signin_stats = SignInStats(
        streak_days=user.signin_streak,
        total_signins=int(total_signins)
    )
    
    # 统计使用次数
    menu_count_result = await db.execute(
        select(func.count(MenuAnalysis.id))
        .where(MenuAnalysis.user_id == user_id)
    )
    menu_count = menu_count_result.scalar() or 0
    
    travel_count_result = await db.execute(
        select(func.count(TravelPlan.id))
        .where(TravelPlan.user_id == user_id)
    )
    travel_count = travel_count_result.scalar() or 0
    
    usage_stats = UsageStats(
        menu_recognition_count=int(menu_count),
        travel_planning_count=int(travel_count)
    )
    
    return UserStatsResponse(
        user_id=user.id,
        username=user.username,
        token_stats=token_stats,
        signin_stats=signin_stats,
        usage_stats=usage_stats
    )


# ===== 用户偏好 =====
@router.get("/preferences", response_model=UserPreferencesResponse)
async def get_preferences(
    q: str | None = None,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取用户偏好设置"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    merge_service = PreferenceMergeService()
    facts = await merge_service.list_active_facts(user_id=user_id, db=db)
    retriever = PreferenceRetriever()
    retrieval = await retriever.retrieve(
        user_id=user_id,
        db=db,
        query_text=q or "user preferences",
        domain="profile",
    )
    return UserPreferencesResponse(
        allergies=json.loads(user.allergies) if user.allergies else None,
        dietary_preferences=json.loads(user.dietary_preferences) if user.dietary_preferences else None,
        facts=[_serialize_preference_fact(fact) for fact in facts],
        retrieval_hits=[
            *retrieval.get("preference_hits", []),
            *retrieval.get("history_hits", []),
            *retrieval.get("feedback_hits", []),
        ],
        merge_results=[],
        resolved_constraints=retrieval.get("resolved_constraints", []),
    )


@router.put("/preferences", response_model=UserPreferencesResponse)
async def update_preferences(
    preferences_data: UserPreferencesUpdate,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """更新用户偏好设置"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    if preferences_data.allergies is not None:
        user.allergies = json.dumps(preferences_data.allergies, ensure_ascii=False)
    if preferences_data.dietary_preferences is not None:
        user.dietary_preferences = json.dumps(preferences_data.dietary_preferences, ensure_ascii=False)
    fact_inputs = list(preferences_data.facts or [])
    if preferences_data.allergies is not None:
        fact_inputs.extend([
            {
                "namespace": "allergy",
                "key": allergy,
                "value": True,
                "source_type": "explicit_user",
                "source_domain": "profile",
                "priority": 100,
                "is_hard_constraint": True,
                "allow_multiple": False,
            }
            for allergy in preferences_data.allergies
        ])
    if preferences_data.dietary_preferences is not None:
        fact_inputs.extend([
            {
                "namespace": "dietary_preference",
                "key": "favorite_item",
                "value": preference,
                "source_type": "explicit_user",
                "source_domain": "profile",
                "priority": 70,
                "allow_multiple": True,
            }
            for preference in preferences_data.dietary_preferences
        ])

    merge_service = PreferenceMergeService()
    await merge_service.bootstrap_from_legacy_profile(user_id=user_id, db=db)
    merge_results = await merge_service.merge_preferences(
        user_id=user_id,
        db=db,
        fact_inputs=[item.model_dump() if hasattr(item, "model_dump") else item for item in fact_inputs],
    )

    user.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    await db.refresh(user)

    facts = await merge_service.list_active_facts(user_id=user_id, db=db)
    retriever = PreferenceRetriever()
    retrieval = await retriever.retrieve(
        user_id=user_id,
        db=db,
        query_text=" ".join(
            [
                *(preferences_data.allergies or []),
                *(preferences_data.dietary_preferences or []),
            ]
        ) or "updated preferences",
        domain="profile",
    )

    return UserPreferencesResponse(
        allergies=json.loads(user.allergies) if user.allergies else None,
        dietary_preferences=json.loads(user.dietary_preferences) if user.dietary_preferences else None,
        facts=[_serialize_preference_fact(fact) for fact in facts],
        retrieval_hits=[
            *retrieval.get("preference_hits", []),
            *retrieval.get("history_hits", []),
            *retrieval.get("feedback_hits", []),
        ],
        merge_results=merge_results,
        resolved_constraints=retrieval.get("resolved_constraints", []),
    )


# ===== 用户设置 =====
@router.get("/settings", response_model=UserSettingsResponse)
async def get_settings(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取用户设置"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    return UserSettingsResponse(
        email=user.email,
        nickname=user.nickname,
        avatar_url=user.avatar_url,
        is_active=user.is_active
    )


@router.put("/settings", response_model=UserSettingsResponse)
async def update_settings(
    settings_data: UserSettingsUpdate,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """更新用户设置"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 更新设置
    if settings_data.email is not None:
        # 检查邮箱是否已被其他用户使用
        if settings_data.email != user.email:
            email_check = await db.execute(
                select(User).where(User.email == settings_data.email).where(User.id != user_id)
            )
            if email_check.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="该邮箱已被其他用户使用"
                )
        user.email = settings_data.email
    
    if settings_data.nickname is not None:
        user.nickname = settings_data.nickname
    
    user.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    await db.refresh(user)
    
    return UserSettingsResponse(
        email=user.email,
        nickname=user.nickname,
        avatar_url=user.avatar_url,
        is_active=user.is_active
    )


# ===== 头像上传 =====
@router.post("/avatar", response_model=AvatarUploadResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """上传用户头像"""
    # 验证用户存在
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    # 验证文件类型
    allowed_types = ["image/jpeg", "image/png", "image/gif", "image/jpg", "image/webp"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件类型，仅支持: {', '.join(allowed_types)}"
        )
    
    # 验证文件大小（5MB）
    max_size = 5 * 1024 * 1024  # 5MB
    file_content = await file.read()
    if len(file_content) > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文件大小超过 5MB 限制"
        )
    
    # 删除旧头像文件（若为本地上传的 /static/avatars/ 路径）
    _delete_avatar_file_if_local(user.avatar_url)
    
    # 创建头像目录
    avatar_dir = Path("static/avatars")
    avatar_dir.mkdir(parents=True, exist_ok=True)
    
    # 生成唯一文件名
    file_ext = file.filename.split(".")[-1] if "." in file.filename else "jpg"
    filename = f"{uuid.uuid4()}.{file_ext}"
    file_path = avatar_dir / filename
    
    # 保存文件
    try:
        with open(file_path, "wb") as f:
            f.write(file_content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"文件保存失败: {str(e)}"
        )
    
    # 更新用户头像 URL
    avatar_url = f"/static/avatars/{filename}"
    user.avatar_url = avatar_url
    user.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    
    return AvatarUploadResponse(
        success=True,
        message="头像上传成功",
        avatar_url=avatar_url
    )


@router.delete("/avatar", response_model=MessageResponse)
async def delete_avatar(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """移除用户头像（清空 avatar_url，并删除本地上传的文件）"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )
    
    old_url = user.avatar_url
    _delete_avatar_file_if_local(old_url)
    user.avatar_url = None
    user.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    
    return MessageResponse(success=True, message="头像已移除")


# ===== 每日状态 API =====
@router.post("/daily-status", response_model=DailyStatusResponse)
async def update_daily_status(
    status_data: DailyStatusUpdate,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """更新或创建用户每日状态"""
    today = date.today()
    
    # 查找今天的记录
    result = await db.execute(
        select(DailyStatusRecord)
        .where(DailyStatusRecord.user_id == user_id)
        .where(DailyStatusRecord.date == today)
    )
    status_record = result.scalar_one_or_none()
    
    if status_record:
        # 更新现有记录
        if status_data.status_list is not None:
            status_record.status_list = json.dumps(status_data.status_list, ensure_ascii=False)
        if status_data.mood is not None:
            status_record.mood = status_data.mood
        if status_data.energy_level is not None:
            status_record.energy_level = status_data.energy_level
        if status_data.special_needs is not None:
            status_record.special_needs = status_data.special_needs
    else:
        # 创建新记录
        status_record = DailyStatusRecord(
            user_id=user_id,
            date=today,
            status_list=json.dumps(status_data.status_list or [], ensure_ascii=False),
            mood=status_data.mood,
            energy_level=status_data.energy_level,
            special_needs=status_data.special_needs
        )
        db.add(status_record)
    
    await db.commit()
    await db.refresh(status_record)
    
    return DailyStatusResponse(
        id=status_record.id,
        user_id=status_record.user_id,
        date=status_record.date.isoformat(),
        status_list=json.loads(status_record.status_list) if status_record.status_list else [],
        mood=status_record.mood,
        energy_level=status_record.energy_level,
        special_needs=status_record.special_needs,
        created_at=status_record.created_at
    )


@router.get("/daily-status", response_model=DailyStatusResponse)
async def get_daily_status(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取用户今日状态"""
    today = date.today()
    
    result = await db.execute(
        select(DailyStatusRecord)
        .where(DailyStatusRecord.user_id == user_id)
        .where(DailyStatusRecord.date == today)
    )
    status_record = result.scalar_one_or_none()
    
    if not status_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="今日状态尚未设置"
        )
    
    return DailyStatusResponse(
        id=status_record.id,
        user_id=status_record.user_id,
        date=status_record.date.isoformat(),
        status_list=json.loads(status_record.status_list) if status_record.status_list else [],
        mood=status_record.mood,
        energy_level=status_record.energy_level,
        special_needs=status_record.special_needs,
        created_at=status_record.created_at
    )


@router.get("/daily-status/history", response_model=DailyStatusHistoryResponse)
async def get_daily_status_history(
    limit: int = 10,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db)
):
    """获取最近的状态历史记录"""
    result = await db.execute(
        select(DailyStatusRecord)
        .where(DailyStatusRecord.user_id == user_id)
        .order_by(desc(DailyStatusRecord.date))
        .limit(limit)
    )
    records = result.scalars().all()
    
    formatted_records = [
        DailyStatusResponse(
            id=r.id,
            user_id=r.user_id,
            date=r.date.isoformat(),
            status_list=json.loads(r.status_list) if r.status_list else [],
            mood=r.mood,
            energy_level=r.energy_level,
            special_needs=r.special_needs,
            created_at=r.created_at
        )
        for r in records
    ]
    
    return DailyStatusHistoryResponse(
        total=len(formatted_records),
        records=formatted_records
    )


MODE_DESCRIPTIONS = {
    "conservative": "保守模式：优先推荐用户过往好评、低风险选项",
    "standard": "标准模式：平衡新颖性与可靠性",
    "exploratory": "尝新模式：侧重推荐小众特色产品",
}


@router.get("/preferred-mode", response_model=PreferredModeResponse)
async def get_preferred_mode(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """获取用户全局偏好模式"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    mode = user.preferred_mode or "standard"
    return PreferredModeResponse(
        mode=mode,
        description=MODE_DESCRIPTIONS.get(mode, MODE_DESCRIPTIONS["standard"]),
    )


@router.put("/preferred-mode", response_model=PreferredModeResponse)
async def update_preferred_mode(
    body: PreferredModeUpdate,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """更新用户全局偏好模式"""
    from app.constants.modes import normalize_mode
    try:
        unified = normalize_mode(body.mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.preferred_mode = unified.value
    await db.commit()
    return PreferredModeResponse(
        mode=unified.value,
        description=MODE_DESCRIPTIONS.get(unified.value, MODE_DESCRIPTIONS["standard"]),
    )
