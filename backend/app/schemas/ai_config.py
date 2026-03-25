"""
AI 模型配置相关 Schema
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# 支持的提供商及其默认配置
AI_PROVIDERS = {
    "doubao": {
        "name": "豆包 (火山方舟)",
        "default_model": "doubao-seed-2-0-lite-260215",
        "default_api_base": "https://ark.cn-beijing.volces.com/api/v3",
        "models": ["doubao-seed-2-0-lite-260215", "doubao-seed-2-0-pro-260215"],
    },
    "deepseek": {
        "name": "DeepSeek",
        "default_model": "deepseek-chat",
        "default_api_base": "https://api.deepseek.com/v1",
        "models": ["deepseek-chat", "deepseek-reasoner"],
    },
    "qwen": {
        "name": "通义千问 (Qwen)",
        "default_model": "qwen-plus",
        "default_api_base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "models": ["qwen-turbo", "qwen-plus", "qwen-max"],
    },
    "zhipu": {
        "name": "智谱 (GLM)",
        "default_model": "glm-4-flash",
        "default_api_base": "https://open.bigmodel.cn/api/paas/v4",
        "models": ["glm-4-flash", "glm-4-air", "glm-4"],
    },
    "moonshot": {
        "name": "月之暗面 (Kimi)",
        "default_model": "moonshot-v1-8k",
        "default_api_base": "https://api.moonshot.cn/v1",
        "models": ["moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"],
    },
    "baichuan": {
        "name": "百川智能",
        "default_model": "Baichuan4",
        "default_api_base": "https://api.baichuan-ai.com/v1",
        "models": ["Baichuan4", "Baichuan3-Turbo", "Baichuan3-Turbo-128k"],
    },
}


class AIProviderInfo(BaseModel):
    """AI 提供商信息"""
    provider: str
    name: str
    default_model: str
    default_api_base: str
    models: List[str]


class AIConfigCreate(BaseModel):
    """创建 AI 配置"""
    provider: str = Field(..., description="提供商标识: doubao/deepseek/qwen/zhipu/moonshot/baichuan")
    model_name: Optional[str] = Field(None, description="模型名称（为空则使用提供商默认模型）")
    api_key: str = Field(..., min_length=1, description="API Key")
    api_base: Optional[str] = Field(None, description="自定义 API 地址（为空则使用提供商默认地址）")


class AIConfigUpdate(BaseModel):
    """更新 AI 配置"""
    provider: Optional[str] = None
    model_name: Optional[str] = None
    api_key: Optional[str] = None
    api_base: Optional[str] = None


class AIConfigResponse(BaseModel):
    """AI 配置响应"""
    id: int
    provider: str
    provider_name: str
    model_name: str
    api_base: str
    api_key_preview: str  # 仅展示前4+后4位
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AIConfigListResponse(BaseModel):
    """AI 配置列表响应"""
    configs: List[AIConfigResponse]
    providers: List[AIProviderInfo]
