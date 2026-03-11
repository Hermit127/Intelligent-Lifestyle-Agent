"""
AI 模型配置 API
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.db.session import get_db
from app.models.ai_config import UserAIConfig
from app.schemas.ai_config import (
    AI_PROVIDERS,
    AIProviderInfo,
    AIConfigCreate,
    AIConfigUpdate,
    AIConfigResponse,
    AIConfigListResponse,
)
from app.core.security import get_current_user_id

router = APIRouter()


def _mask_key(key: str) -> str:
    """遮蔽 API Key，仅保留前4+后4位"""
    if len(key) <= 8:
        return key[:2] + "****" + key[-2:]
    return key[:4] + "****" + key[-4:]


def _to_response(cfg: UserAIConfig) -> AIConfigResponse:
    provider_info = AI_PROVIDERS.get(cfg.provider, {})
    return AIConfigResponse(
        id=cfg.id,
        provider=cfg.provider,
        provider_name=provider_info.get("name", cfg.provider),
        model_name=cfg.model_name,
        api_base=cfg.api_base,
        api_key_preview=_mask_key(cfg.api_key),
        is_active=cfg.is_active,
        created_at=cfg.created_at,
        updated_at=cfg.updated_at,
    )


@router.get("/providers", response_model=List[AIProviderInfo])
async def list_providers():
    """列出支持的 AI 模型提供商"""
    return [
        AIProviderInfo(provider=k, **v)
        for k, v in AI_PROVIDERS.items()
    ]


@router.get("", response_model=AIConfigListResponse)
async def list_configs(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """获取当前用户的所有 AI 配置"""
    result = await db.execute(
        select(UserAIConfig).where(UserAIConfig.user_id == user_id)
    )
    configs = result.scalars().all()

    providers = [
        AIProviderInfo(provider=k, **v)
        for k, v in AI_PROVIDERS.items()
    ]

    return AIConfigListResponse(
        configs=[_to_response(c) for c in configs],
        providers=providers,
    )


@router.post("", response_model=AIConfigResponse, status_code=status.HTTP_201_CREATED)
async def create_config(
    body: AIConfigCreate,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """创建 AI 模型配置（同提供商只允许一条，重复则覆盖）"""
    if body.provider not in AI_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的提供商: {body.provider}，支持: {', '.join(AI_PROVIDERS.keys())}",
        )

    provider_defaults = AI_PROVIDERS[body.provider]
    model_name = body.model_name or provider_defaults["default_model"]
    api_base = body.api_base or provider_defaults["default_api_base"]

    # 如果同提供商已存在，则更新
    result = await db.execute(
        select(UserAIConfig).where(
            UserAIConfig.user_id == user_id,
            UserAIConfig.provider == body.provider,
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        existing.model_name = model_name
        existing.api_key = body.api_key
        existing.api_base = api_base
        existing.is_active = True
        await db.commit()
        await db.refresh(existing)
        return _to_response(existing)

    # 创建新配置
    cfg = UserAIConfig(
        user_id=user_id,
        provider=body.provider,
        model_name=model_name,
        api_key=body.api_key,
        api_base=api_base,
        is_active=True,
    )
    db.add(cfg)
    await db.commit()
    await db.refresh(cfg)
    return _to_response(cfg)


@router.put("/{config_id}", response_model=AIConfigResponse)
async def update_config(
    config_id: int,
    body: AIConfigUpdate,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """更新 AI 模型配置"""
    result = await db.execute(
        select(UserAIConfig).where(
            UserAIConfig.id == config_id,
            UserAIConfig.user_id == user_id,
        )
    )
    cfg = result.scalar_one_or_none()
    if not cfg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="配置不存在")

    if body.provider is not None:
        if body.provider not in AI_PROVIDERS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"不支持的提供商: {body.provider}",
            )
        cfg.provider = body.provider
    if body.model_name is not None:
        cfg.model_name = body.model_name
    if body.api_key is not None:
        cfg.api_key = body.api_key
    if body.api_base is not None:
        cfg.api_base = body.api_base

    await db.commit()
    await db.refresh(cfg)
    return _to_response(cfg)


@router.put("/{config_id}/activate", response_model=AIConfigResponse)
async def activate_config(
    config_id: int,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """激活指定配置（其他配置设为非激活）"""
    result = await db.execute(
        select(UserAIConfig).where(
            UserAIConfig.id == config_id,
            UserAIConfig.user_id == user_id,
        )
    )
    cfg = result.scalar_one_or_none()
    if not cfg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="配置不存在")

    # 先把该用户所有配置设为非激活
    await db.execute(
        update(UserAIConfig)
        .where(UserAIConfig.user_id == user_id)
        .values(is_active=False)
    )
    cfg.is_active = True
    await db.commit()
    await db.refresh(cfg)
    return _to_response(cfg)


@router.delete("/{config_id}")
async def delete_config(
    config_id: int,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """删除 AI 模型配置"""
    result = await db.execute(
        select(UserAIConfig).where(
            UserAIConfig.id == config_id,
            UserAIConfig.user_id == user_id,
        )
    )
    cfg = result.scalar_one_or_none()
    if not cfg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="配置不存在")

    await db.delete(cfg)
    await db.commit()
    return {"success": True, "message": "配置已删除"}
