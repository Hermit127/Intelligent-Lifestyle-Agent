# backend/app/schemas/learning.py
from enum import Enum
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.schemas.common.planning import PlanningPayload, ValidationCheck
from app.schemas.common.reasoning import ReasoningPayload


class DecisionTag(str, Enum):
    """决策标签枚举"""
    # 旅游标签
    FAMILY_FRIENDLY = "family_friendly"      # 🎯 亲子友好
    WEATHER_AWARE = "weather_aware"          # ⛈️ 天气规避
    LOW_INTENSITY = "low_intensity"          # 🚶 低强度
    FOOD_FOCUSED = "food_focused"            # 🍜 美食导向
    CULTURE_RICH = "culture_rich"            # 🏛️ 文化深度
    NATURE_ORIENTED = "nature_oriented"      # 🌳 自然风光
    PHOTO_SPOT = "photo_spot"                # 📸 打卡圣地
    BUDGET_FRIENDLY = "budget_friendly"      # 💰 经济实惠
    TIME_EFFICIENT = "time_efficient"        # ⏱️ 时间高效
    ELDERLY_FRIENDLY = "elderly_friendly"    # 👴 长辈友好
    INDOOR_OPTION = "indoor_option"          # 🏠 室内备选
    
    # 餐饮标签
    ALLERGY_SAFE = "allergy_safe"            # ⚠️ 过敏安全
    HEALTH_CONSCIOUS = "health_conscious"    # 💚 健康意识
    LOW_CALORIE = "low_calorie"              # 🥗 低卡路里
    PROTEIN_RICH = "protein_rich"            # 🥩 富含蛋白
    VEGETARIAN_FRIENDLY = "vegetarian_friendly"  # 🌱 素食友好
    NUTRITION_BALANCED = "nutrition_balanced"    # ⚖️ 营养均衡


class TagExplanation(BaseModel):
    """标签解释（本地预置）"""
    tag: DecisionTag
    icon: str
    name_zh: str
    name_en: str
    description_zh: str
    description_en: str


# 预定义标签库（存储在前端本地）
TAG_LIBRARY: Dict[DecisionTag, TagExplanation] = {
    DecisionTag.FAMILY_FRIENDLY: TagExplanation(
        tag=DecisionTag.FAMILY_FRIENDLY,
        icon="🎯",
        name_zh="亲子友好",
        name_en="Family Friendly",
        description_zh="筛选了儿童设施完善、互动性强、安全度高的景点",
        description_en="Selected attractions with child facilities and high safety"
    ),
    DecisionTag.WEATHER_AWARE: TagExplanation(
        tag=DecisionTag.WEATHER_AWARE,
        icon="⛈️",
        name_zh="天气规避",
        name_en="Weather Aware",
        description_zh="根据实时天气调整行程，雨天优先安排室内活动",
        description_en="Adjusted itinerary based on weather, indoor activities on rainy days"
    ),
    DecisionTag.LOW_INTENSITY: TagExplanation(
        tag=DecisionTag.LOW_INTENSITY,
        icon="🚶",
        name_zh="低强度",
        name_en="Low Intensity",
        description_zh="控制游览强度，预留充足休息时间，适合休闲游",
        description_en="Controlled intensity with ample rest time"
    ),
    DecisionTag.FOOD_FOCUSED: TagExplanation(
        tag=DecisionTag.FOOD_FOCUSED,
        icon="🍜",
        name_zh="美食导向",
        name_en="Food Focused",
        description_zh="规划美食路线，推荐当地特色餐厅和小吃",
        description_en="Planned food route with local specialty restaurants"
    ),
    DecisionTag.CULTURE_RICH: TagExplanation(
        tag=DecisionTag.CULTURE_RICH,
        icon="🏛️",
        name_zh="文化深度",
        name_en="Culture Rich",
        description_zh="深度游览历史文化景点，了解当地文化底蕴",
        description_en="Deep cultural exploration of historical sites"
    ),
    DecisionTag.NATURE_ORIENTED: TagExplanation(
        tag=DecisionTag.NATURE_ORIENTED,
        icon="🌳",
        name_zh="自然风光",
        name_en="Nature Oriented",
        description_zh="优先选择自然景观、山水风光和公园",
        description_en="Prioritize natural landscapes and scenic spots"
    ),
    DecisionTag.PHOTO_SPOT: TagExplanation(
        tag=DecisionTag.PHOTO_SPOT,
        icon="📸",
        name_zh="打卡圣地",
        name_en="Photo Spot",
        description_zh="选择网红景点和适合拍照的热门地点",
        description_en="Selected popular Instagram-worthy locations"
    ),
    DecisionTag.BUDGET_FRIENDLY: TagExplanation(
        tag=DecisionTag.BUDGET_FRIENDLY,
        icon="💰",
        name_zh="经济实惠",
        name_en="Budget Friendly",
        description_zh="优先推荐性价比高的景点和餐厅",
        description_en="Cost-effective attractions and restaurants"
    ),
    DecisionTag.TIME_EFFICIENT: TagExplanation(
        tag=DecisionTag.TIME_EFFICIENT,
        icon="⏱️",
        name_zh="时间高效",
        name_en="Time Efficient",
        description_zh="优化路线规划，减少交通时间，提高游览效率",
        description_en="Optimized route to minimize travel time"
    ),
    DecisionTag.ELDERLY_FRIENDLY: TagExplanation(
        tag=DecisionTag.ELDERLY_FRIENDLY,
        icon="👴",
        name_zh="长辈友好",
        name_en="Elderly Friendly",
        description_zh="考虑无障碍设施、休息点和步行距离",
        description_en="Accessible facilities and shorter walking distances"
    ),
    DecisionTag.INDOOR_OPTION: TagExplanation(
        tag=DecisionTag.INDOOR_OPTION,
        icon="🏠",
        name_zh="室内备选",
        name_en="Indoor Option",
        description_zh="提供室内活动备选方案，应对恶劣天气",
        description_en="Indoor alternatives for bad weather"
    ),
    DecisionTag.ALLERGY_SAFE: TagExplanation(
        tag=DecisionTag.ALLERGY_SAFE,
        icon="⚠️",
        name_zh="过敏安全",
        name_en="Allergy Safe",
        description_zh="避开可能含有过敏原的食物和场所",
        description_en="Avoiding potential allergens in food recommendations"
    ),
    DecisionTag.HEALTH_CONSCIOUS: TagExplanation(
        tag=DecisionTag.HEALTH_CONSCIOUS,
        icon="💚",
        name_zh="健康意识",
        name_en="Health Conscious",
        description_zh="优先推荐低油低盐、少糖的健康菜品",
        description_en="Prioritize low-oil, low-salt, and low-sugar dishes"
    ),
    DecisionTag.LOW_CALORIE: TagExplanation(
        tag=DecisionTag.LOW_CALORIE,
        icon="🥗",
        name_zh="低卡路里",
        name_en="Low Calorie",
        description_zh="选择低脂、清蒸、凉拌等低热量烹饪方式",
        description_en="Selected low-fat and low-calorie cooking methods"
    ),
    DecisionTag.PROTEIN_RICH: TagExplanation(
        tag=DecisionTag.PROTEIN_RICH,
        icon="🥩",
        name_zh="富含蛋白",
        name_en="Protein Rich",
        description_zh="推荐高蛋白食材，如鱼肉、鸡胸、豆制品",
        description_en="Recommended high-protein foods like fish and chicken"
    ),
    DecisionTag.VEGETARIAN_FRIENDLY: TagExplanation(
        tag=DecisionTag.VEGETARIAN_FRIENDLY,
        icon="🌱",
        name_zh="素食友好",
        name_en="Vegetarian Friendly",
        description_zh="筛选纯素或蛋奶素菜品，无肉类成分",
        description_en="Filtered vegan and vegetarian dishes"
    ),
    DecisionTag.NUTRITION_BALANCED: TagExplanation(
        tag=DecisionTag.NUTRITION_BALANCED,
        icon="⚖️",
        name_zh="营养均衡",
        name_en="Nutrition Balanced",
        description_zh="荤素搭配合理，营养全面",
        description_en="Well-balanced nutrition with variety"
    ),
}


class LearningInsights(BaseModel):
    """学习模式的洞察信息"""
    decision_tags: List[str] = []              # 匹配的决策标签
    reasoning_steps: List[str] = []            # 推理步骤
    key_factors: Dict[str, str] = {}           # 关键决策因素
    alternatives: List[str] = []               # 备选方案说明


class LearningStage(str, Enum):
    REQUIREMENT_ANALYSIS = "requirement_analysis"
    RESOURCE_RETRIEVAL = "resource_retrieval"
    DECISION_MAKING = "decision_making"
    VALIDATION = "validation"


class LearningDomain(str, Enum):
    TRAVEL = "travel"
    DINING = "dining"


class LearningSessionSnapshot(BaseModel):
    session_id: int
    domain: LearningDomain
    current_stage: LearningStage
    follow_up_points: List[str] = Field(default_factory=list)
    confirmed_constraints: Dict[str, Any] = Field(default_factory=dict)
    last_validation_result: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class LearningTaskState(BaseModel):
    planning: PlanningPayload
    reasoning: ReasoningPayload
    validation_checks: List[ValidationCheck] = Field(default_factory=list)
    failed_checks: List[str] = Field(default_factory=list)
    adjustment_actions: List[str] = Field(default_factory=list)


class LearningStartRequest(BaseModel):
    domain: LearningDomain
    mode: Optional[str] = "standard"
    task_payload: Dict[str, Any] = Field(default_factory=dict)


class LearningStartResponse(BaseModel):
    success: bool = True
    session: LearningSessionSnapshot
    state: LearningTaskState


class LearningSessionActionRequest(BaseModel):
    session_id: int


class LearningNextStepResponse(BaseModel):
    success: bool = True
    session: LearningSessionSnapshot
    current_layer: str
    layer_title: str
    layer_summary: Optional[str] = None
    items: List[Dict[str, str]] = Field(default_factory=list)


class LearningAskWhyRequest(BaseModel):
    session_id: int
    question: str
    target_option: Optional[str] = None


class LearningAskWhyResponse(BaseModel):
    success: bool = True
    session: LearningSessionSnapshot
    answer: str
    cited_layers: List[str] = Field(default_factory=list)
    suggested_next_stage: Optional[str] = None


class LearningConfirmConstraintRequest(BaseModel):
    session_id: int
    constraint_key: str
    constraint_value: Any
    note: Optional[str] = None


class LearningConfirmConstraintResponse(BaseModel):
    success: bool = True
    session: LearningSessionSnapshot
    confirmed_constraints: Dict[str, Any] = Field(default_factory=dict)
    suggested_action: str


class LearningReplanRequest(BaseModel):
    session_id: int
    extra_constraints: Dict[str, Any] = Field(default_factory=dict)


class LearningReplanResponse(BaseModel):
    success: bool = True
    session: LearningSessionSnapshot
    state: LearningTaskState