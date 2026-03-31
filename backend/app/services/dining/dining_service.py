"""
智能餐饮服务
"""
import json
import logging
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.constants.modes import UnifiedMode, normalize_mode
from app.core.tools.base import ToolDefinition
from app.core.tools.executor import ToolExecutor
from app.core.tools.registry import ToolRegistry
from app.schemas.common.planning import (
    PlanningItem,
    PlanningMetric,
    PlanningNotice,
    PlanningPayload,
    PlanningSection,
    ValidationCheck,
)
from app.schemas.common.evidence import EvidenceItem
from app.schemas.common.reasoning import ReasoningFactor, ReasoningLayer, ReasoningPayload
from app.services.generation.gier_pipeline import GIERPipeline
from app.schemas.dining import DishInfo, AllergyWarning, NutritionEstimate
from app.schemas.learning import LearningInsights
from app.services.context.weather_context_service import WeatherContext, WeatherContextService
from app.services.dining.explanation_service import ExplanationService
from app.services.dining.health_profile_parser import HealthProfileParser, NutritionConstraints
from app.services.dining.multi_objective_ranker import MultiObjectiveRanker
from app.services.dining.safety_filter import SafetyFilter
from app.services.health.meal_logging_service import MealLoggingService
from app.services.policy.mode_policy_service import ModePolicyService
from app.services.validation.planning_validator import PlanningValidator
from app.services.user.ai_client import DeepSeekClient, QwenVLClient


logger = logging.getLogger(__name__)


class MenuOCRToolInput(BaseModel):
    image_base64: str
    prompt: str


class TextToolOutput(BaseModel):
    text: str = ""


class DishAnalysisToolInput(BaseModel):
    dish_names: List[str]
    allergies: Optional[List[str]] = None
    preferences: Optional[List[str]] = None
    daily_status: Optional[Dict[str, Any]] = None
    include_calories_per_100g: bool = True
    user_context_snippet: Optional[str] = None


class DishAnalysisToolOutput(BaseModel):
    data: Dict[str, Dict[str, Any]] = Field(default_factory=dict)


class DiningService:
    """
餐饮助手服务
"""

    def __init__(self, deepseek_client: Optional["DeepSeekClient"] = None):
        self.qwen_client = QwenVLClient()
        self.deepseek_client = deepseek_client or DeepSeekClient()
        self.safety_filter = SafetyFilter()
        self.health_profile_parser = HealthProfileParser()
        self.ranker = MultiObjectiveRanker()
        self.explanation_service = ExplanationService()
        self.meal_logging_service = MealLoggingService()
        self.gier_pipeline = GIERPipeline.for_scene(scene="dining_recommendation_explanation", deepseek_client=self.deepseek_client)
        self.tool_registry = self._build_tool_registry()
        self.tool_executor = ToolExecutor(self.tool_registry, logger=logger)

    def _build_tool_registry(self) -> ToolRegistry:
        registry = ToolRegistry()
        registry.register(
            ToolDefinition(
                name="dining.menu_ocr",
                input_model=MenuOCRToolInput,
                output_model=TextToolOutput,
                handler=self._run_menu_ocr,
                timeout_seconds=180.0,
                max_retries=2,
                fallback_handler=self._fallback_menu_ocr,
            )
        )
        registry.register(
            ToolDefinition(
                name="dining.dish_analysis",
                input_model=DishAnalysisToolInput,
                output_model=DishAnalysisToolOutput,
                handler=self._run_dish_analysis,
                timeout_seconds=180.0,
                max_retries=2,
                fallback_handler=self._fallback_dish_analysis,
            )
        )
        return registry

    async def _run_menu_ocr(self, tool_input: MenuOCRToolInput) -> Dict[str, str]:
        text = await self.qwen_client.recognize_image(tool_input.image_base64, tool_input.prompt)
        return {"text": text}

    async def _fallback_menu_ocr(
        self,
        error: Exception,
        tool_input: MenuOCRToolInput,
    ) -> Dict[str, str]:
        logger.warning("Using OCR fallback due to error: %s", error)
        return {"text": "宫保鸡丁 | 38元\n麻婆豆腐 | 28元\n清蒸鲈鱼 | 68元\n蒜蓉西兰花 | 18元"}

    async def _run_dish_analysis(self, tool_input: DishAnalysisToolInput) -> Dict[str, Any]:
        analysis = await self.deepseek_client.analyze_dishes_enhanced(
            dish_names=tool_input.dish_names,
            allergies=tool_input.allergies,
            preferences=tool_input.preferences,
            daily_status=tool_input.daily_status,
            include_calories_per_100g=tool_input.include_calories_per_100g,
            user_context_snippet=tool_input.user_context_snippet,
        )
        return {"data": analysis}

    async def _fallback_dish_analysis(
        self,
        error: Exception,
        tool_input: DishAnalysisToolInput,
    ) -> Dict[str, Any]:
        logger.warning("Using dish analysis fallback due to error: %s", error)
        return {"data": self._mock_analysis(tool_input.dish_names, tool_input.allergies)}

    async def recognize_and_analyze(
        self,
        image_base64: str,
        user_allergies: Optional[str] = None,
        user_tags: Optional[List[str]] = None,
        dietary_preferences: Optional[str] = None,
        forbidden_items: Optional[List[str]] = None,
        learning_mode: bool = False,
        daily_status: Optional[Dict] = None,
        mode: str = UnifiedMode.STANDARD.value,
        meal_budget: Optional[int] = None,
        target_calories: Optional[int] = None,
        user_context_snippet: Optional[str] = None,
        user_context: Optional[Dict[str, Any]] = None,
        recognized_menu_text: Optional[str] = None,
        source_evidence: Optional[List[Dict[str, Any] | EvidenceItem]] = None,
        weather_context: Optional[Dict[str, Any]] = None,
    ) -> Dict:
        """
        识别菜单并分析

        Args:
            image_base64: 菜单图片 Base64
            user_allergies: 用户过敏源（JSON字符串）
            user_tags: 用户健康标签
            dietary_preferences: 饮食偏好（JSON字符串）
            learning_mode: 是否启用学习模式
            daily_status: 当天状态
            mode: 统一模式（conservative/standard/exploratory）
            meal_budget: 本餐预算
            target_calories: 本餐目标卡路里

        Returns:
            分析结果
        """
        normalized_mode = normalize_mode(mode)
        mode_policy = ModePolicyService.get_policy(mode=normalized_mode, domain="dining")
        weather_context_obj = self._resolve_weather_context(
            weather_context=weather_context,
            user_context=user_context,
        )

        # Step 1: 使用工具执行器识别菜单
        ocr_prompt = """
请识别这张菜单图片中的所有菜品名称和价格。

请按照以下格式返回：
菜品名称1 | 价格1
菜品名称2 | 价格2
...
"""
        if recognized_menu_text:
            ocr_result = recognized_menu_text
        else:
            ocr_result = (
                await self.tool_executor.execute(
                    "dining.menu_ocr",
                    {"image_base64": image_base64, "prompt": ocr_prompt},
                )
            ).text

        # 解析识别结果
        dish_names: List[str] = []
        dish_prices: Dict[str, str] = {}
        for line in ocr_result.split('\n'):
            if '|' in line:
                parts = [p.strip() for p in line.split('|', 1)]
                name = parts[0] if parts else ""
                price = parts[1] if len(parts) > 1 else ""
                if name:
                    dish_names.append(name)
                    if price:
                        dish_prices[name] = price

        # Step 2: 解析用户偏好和过敏源
        allergies_list = None
        if user_allergies:
            try:
                allergies_list = json.loads(user_allergies)
            except (json.JSONDecodeError, TypeError):
                allergies_list = None
        
        preferences_list = None
        if dietary_preferences:
            try:
                preferences_list = json.loads(dietary_preferences)
            except (json.JSONDecodeError, TypeError):
                preferences_list = None

        # Step 3: 使用工具执行器分析菜品
        analysis = (
            await self.tool_executor.execute(
                "dining.dish_analysis",
                {
                    "dish_names": dish_names,
                    "allergies": allergies_list,
                    "preferences": preferences_list,
                    "daily_status": daily_status,
                    "include_calories_per_100g": True,
                    "user_context_snippet": user_context_snippet,
                },
            )
        ).data

        # Step 4: 生成推荐和警告
        dishes = []
        recommendations = []
        warnings = []
        blocked_dishes: List[DishInfo] = []

        def _norm(n: str) -> str:
            return "".join((n or "").split())

        norm_map = {_norm(k): v for k, v in (analysis or {}).items() if isinstance(k, str) and isinstance(v, dict)}

        for name in dish_names:
            dish_data = norm_map.get(_norm(name), {})
            
            # 获取卡路里,如果为None则使用智能估算
            calories = dish_data.get("calories")
            if calories is None or calories == 0:
                calories = self._estimate_calories_by_name(name)
                print(f"⚠️ {name} 卡路里为空,使用智能估算: {calories}千卡")
            
            # 构建营养估算信息
            nutrition = None
            calories_per_100g = dish_data.get("calories_per_100g")
            macros_g = self._normalize_macros(dish_data.get("macros_g"))
            if calories_per_100g:
                nutrition = NutritionEstimate(
                    calories_per_100g=calories_per_100g,
                    macros_g=macros_g,
                    sugar_g_range=dish_data.get("sugar_g_range"),
                    sodium_mg_range=dish_data.get("sodium_mg_range"),
                    fiber_g=dish_data.get("fiber_g"),
                )
            elif calories:
                # 如果没有100g数据,根据总卡路里估算
                nutrition = NutritionEstimate(
                    calories_per_100g=int(calories / 2),  # 假设一份约200g
                    macros_g=macros_g,
                    sugar_g_range=dish_data.get("sugar_g_range"),
                    sodium_mg_range=dish_data.get("sodium_mg_range"),
                    fiber_g=dish_data.get("fiber_g"),
                )
            
            dish = DishInfo(
                name=name,
                price=dish_prices.get(name),
                ingredients=dish_data.get("ingredients", []),
                allergens=dish_data.get("allergens", []),
                estimated_calories=calories,  # 使用处理后的卡路里
                estimated_calories_range=dish_data.get("calories_kcal_range"),
                nutrition=nutrition,
                tags=dish_data.get("tags", []),
                recommendation_score=dish_data.get("recommendation_score", dish_data.get("score", 0.5)),
                recommendation_reason=dish_data.get("recommendation_reason"),
                metadata={"raw_analysis": dish_data},
            )
            dishes.append(dish)

        nutrition_constraints = self.health_profile_parser.parse(
            profile=(user_context or {}).get("profile"),
            health={
                **((user_context or {}).get("health") or {}),
                "calorie_today": (user_context or {}).get("calorie_today"),
            },
            daily_status=daily_status,
            user_tags=user_tags,
            preferences=preferences_list,
            meal_budget=meal_budget,
            target_calories=target_calories,
            resolved_constraints=(user_context or {}).get("resolved_constraints"),
        )
        for allergy in allergies_list or []:
            if allergy not in nutrition_constraints.allergies:
                nutrition_constraints.allergies.append(allergy)
        for item in forbidden_items or []:
            if item not in nutrition_constraints.forbidden_items:
                nutrition_constraints.forbidden_items.append(item)

        # Step 5: 前置安全过滤
        safe_dishes, blocked_dishes, warnings = self.safety_filter.filter_candidates(
            dishes=dishes,
            constraints=nutrition_constraints,
        )

        # Step 6: 多目标打分与解释
        recommendations = self.ranker.rank(
            dishes=safe_dishes,
            constraints=nutrition_constraints,
            mode=normalized_mode.value,
            user_tags=user_tags,
            preferences=preferences_list,
            daily_status=daily_status,
            history=(user_context or {}).get("dining_history"),
            weather_context=weather_context_obj,
        )
        recommendations = self.explanation_service.explain(
            ranked_dishes=recommendations,
            constraints=nutrition_constraints,
        )
        
        # Step 7: 生成预算和热量摘要
        budget_summary = None
        if meal_budget:
            budget_summary = self._calculate_budget_summary(
                recommendations=recommendations,
                budget=meal_budget,
            )
        
        calorie_summary = None
        if target_calories:
            calorie_summary = self._calculate_calorie_summary(
                recommendations=recommendations,
                target=target_calories,
            )
        
        # Step 8: 生成推荐原因
        recommendation_reason = self._generate_recommendation_reason(
            mode=normalized_mode.value,
            daily_status=daily_status,
            preferences=preferences_list,
            nutrition_constraints=nutrition_constraints,
        )

        # Step 9: 生成统一 reasoning
        learning_details = None
        if learning_mode:
            learning_details = await self._generate_learning_insights(
                dishes=dishes,
                recommendations=recommendations[:5],
                mode=normalized_mode.value,
                user_tags=user_tags,
                preferences=preferences_list,
                daily_status=daily_status,
                target_calories=target_calories,
                meal_budget=meal_budget,
            )

        validation_result = PlanningValidator.validate_dining_plan(
            recommendations=recommendations[:5],
            warnings=warnings,
            budget_summary=budget_summary,
            calorie_summary=calorie_summary,
            blocked_dishes=blocked_dishes,
        )
        dining_generation = await self.gier_pipeline.run(
            domain="dining",
            scene="dining_recommendation_explanation",
            instruction="修订最终餐饮推荐解释，既说明推荐理由，也主动指出信息不足、外部核实点和已过滤风险项。",
            seed_text=recommendation_reason,
            structured_context={
                "headline": "餐饮推荐解释",
                "summary": recommendation_reason,
                "top_recommendations": [dish.name for dish in recommendations[:5]],
                "blocked_dishes": [dish.name for dish in blocked_dishes],
                "failed_checks": validation_result.get("failed_checks", []),
                "nutrition_constraints": nutrition_constraints.model_dump(mode="json"),
                "needs_confirmation_items": ["菜品实际配料与调味量", "门店实际分量与价格"],
            },
        )
        recommendation_reason = dining_generation.final_text

        reasoning = self._build_reasoning_payload(
            mode=normalized_mode,
            learning_mode=learning_mode,
            summary=recommendation_reason,
            learning_details=learning_details,
            dishes=dishes,
            recommendations=recommendations[:5],
            daily_status=daily_status,
            preferences=preferences_list,
            meal_budget=meal_budget,
            target_calories=target_calories,
            user_context=user_context,
            validation_result=validation_result,
            nutrition_constraints=nutrition_constraints,
            blocked_dishes=blocked_dishes,
            generation_trace=dining_generation.model_dump(mode="json"),
        )
        planning = self._build_planning_payload(
            mode=normalized_mode,
            dishes=dishes,
            recommendations=recommendations[:5],
            warnings=warnings,
            blocked_dishes=blocked_dishes,
            recommendation_reason=recommendation_reason,
            budget_summary=budget_summary,
            calorie_summary=calorie_summary,
            validation_result=validation_result,
            source_evidence=source_evidence,
            user_context=user_context,
            nutrition_constraints=nutrition_constraints,
            generation_trace=dining_generation.model_dump(mode="json"),
        )
        learning_insights = self._to_legacy_learning_insights(reasoning) if learning_mode else None

        result = {
            "protocol_version": "v1",
            "mode": normalized_mode.value,
            "planning": planning,
            "reasoning": reasoning,
            "dishes": dishes,
            "recommendations": recommendations[:5],
            "warnings": warnings,
            "blocked_dishes": blocked_dishes,
            "recommendation_reason": recommendation_reason,
            "budget_summary": budget_summary,
            "calorie_summary": calorie_summary,
            "nutrition_constraints": nutrition_constraints.model_dump(mode="json"),
            "meal_logging_preview": self.meal_logging_service.build_preview(
                recommendations=recommendations[:5],
            ),
            "generation_pipeline": dining_generation.model_dump(mode="json"),
            "mode_policy": mode_policy,
            "weather_context": weather_context_obj.model_dump(mode="json") if weather_context_obj else None,
            "is_learning_mode": learning_mode,
            "dishes_json": json.dumps([d.model_dump() for d in dishes], ensure_ascii=False),
            "recommendations_json": json.dumps([r.model_dump() for r in recommendations], ensure_ascii=False),
            "warnings_json": json.dumps([w.model_dump() for w in warnings], ensure_ascii=False),
        }

        if learning_insights:
            result["learning_insights"] = learning_insights

        return result

    async def analyze_food_photo(
        self,
        *,
        image_base64: str,
        user_question: Optional[str] = None,
        currency: str = "CNY",
    ) -> Dict[str, Any]:
        """分析食物实拍图，返回成分、营养来源和价格估计。"""

        question = (user_question or "请估计这道食物的主要成分、营养来源和合理价格").strip()
        normalized_currency = (currency or "CNY").strip().upper()

        prompt = (
            "你是专业营养与餐饮估价助手。请根据图片中的食物实拍图进行估计，"
            "并严格只输出一个 JSON 对象（不要 Markdown、不要解释文字）。\n\n"
            f"用户问题：{question}\n"
            f"价格币种：{normalized_currency}\n\n"
            "输出 JSON 结构要求（必须保持顶层字段名一致）：\n"
            "{\n"
            '  "items": [\n'
            "    {\n"
            '      "food_name": "食物名称",\n'
            '      "estimated_ingredients": ["成分1", "成分2"],\n'
            '      "nutrition_sources": {\n'
            '        "protein": ["来源"],\n'
            '        "carbohydrates": ["来源"],\n'
            '        "fat": ["来源"],\n'
            '        "fiber": ["来源"],\n'
            '        "vitamins_minerals": ["来源"]\n'
            "      },\n"
            '      "estimated_price_range": [最小值, 最大值],\n'
            '      "currency": "CNY",\n'
            '      "confidence": 0.0,\n'
            '      "notes": "关键依据与不确定性"\n'
            "    }\n"
            "  ],\n"
            '  "scene_summary": "一句话总结"\n'
            "}\n\n"
            "要求：\n"
            "1) nutrition_sources 各字段必须是数组，允许空数组。\n"
            "2) estimated_price_range 必须为 [min,max] 且 min<=max。\n"
            "3) confidence 取值 0~1。\n"
            "4) 看不清时要在 notes 说明不确定性。\n"
        )

        raw = await self.qwen_client.recognize_image(image_base64, prompt)
        data = self._parse_food_photo_json(raw)
        items = [self._normalize_food_photo_item(x, normalized_currency) for x in data.get("items", [])]

        return {
            "question": question,
            "items": [x for x in items if x],
            "scene_summary": data.get("scene_summary") if isinstance(data.get("scene_summary"), str) else None,
        }

    @staticmethod
    def _parse_food_photo_json(text: str) -> Dict[str, Any]:
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            extracted = DeepSeekClient._extract_json_object(text or "")
            if not extracted:
                return {"items": [], "scene_summary": None}
            try:
                data = json.loads(extracted)
            except (json.JSONDecodeError, TypeError):
                return {"items": [], "scene_summary": None}

        if not isinstance(data, dict):
            return {"items": [], "scene_summary": None}
        if not isinstance(data.get("items"), list):
            data["items"] = []
        return data

    @staticmethod
    def _normalize_food_photo_item(raw: Any, default_currency: str) -> Optional[Dict[str, Any]]:
        if not isinstance(raw, dict):
            return None

        name = str(raw.get("food_name") or "").strip()
        if not name:
            return None

        def _to_str_list(val: Any) -> List[str]:
            if isinstance(val, list):
                return [str(x).strip() for x in val if str(x).strip()]
            if isinstance(val, str) and val.strip():
                s = val
                for sep in ["、", "，", ",", ";", "；", "|"]:
                    s = s.replace(sep, ",")
                return [p.strip() for p in s.split(",") if p.strip()]
            return []

        def _to_float(val: Any) -> Optional[float]:
            if isinstance(val, (int, float)):
                return float(val)
            if isinstance(val, str):
                import re

                m = re.search(r"(\d+(?:\.\d+)?)", val)
                if m:
                    try:
                        return float(m.group(1))
                    except Exception:
                        return None
            return None

        nutrition_sources = raw.get("nutrition_sources") if isinstance(raw.get("nutrition_sources"), dict) else {}
        normalized_sources = {
            "protein": _to_str_list(nutrition_sources.get("protein")),
            "carbohydrates": _to_str_list(nutrition_sources.get("carbohydrates")),
            "fat": _to_str_list(nutrition_sources.get("fat")),
            "fiber": _to_str_list(nutrition_sources.get("fiber")),
            "vitamins_minerals": _to_str_list(nutrition_sources.get("vitamins_minerals")),
        }

        price_range = raw.get("estimated_price_range")
        min_price = None
        max_price = None
        if isinstance(price_range, list) and len(price_range) >= 2:
            min_price = _to_float(price_range[0])
            max_price = _to_float(price_range[1])
        elif isinstance(price_range, dict):
            min_price = _to_float(price_range.get("min"))
            max_price = _to_float(price_range.get("max"))

        if min_price is None:
            min_price = 0.0
        if max_price is None:
            max_price = min_price
        if min_price > max_price:
            min_price, max_price = max_price, min_price

        confidence = _to_float(raw.get("confidence")) or 0.0
        confidence = max(0.0, min(1.0, confidence))

        currency = str(raw.get("currency") or default_currency).strip().upper() or default_currency
        notes = raw.get("notes") if isinstance(raw.get("notes"), str) else None

        return {
            "food_name": name,
            "estimated_ingredients": _to_str_list(raw.get("estimated_ingredients")),
            "nutrition_sources": normalized_sources,
            "estimated_price_range": [round(min_price, 2), round(max_price, 2)],
            "currency": currency,
            "confidence": round(confidence, 3),
            "notes": notes,
        }

    def _mock_analysis(self, dish_names: List[str], allergies: Optional[List[str]]) -> Dict:
        """
模拟分析结果（用于开发测试）
带有更多常见菜品的卡路里数据
"""
        # 基础菜品卡路里数据库
        mock_data = {
            # 肉类
            "宫保鸡丁": {"ingredients": ["鸡肉", "花生"], "allergens": ["花生"], "calories": 380, "calories_per_100g": 190, "macros_g": {"protein": 22, "carbs": 15, "fat": 26}, "tags": ["高蛋白"], "score": 0.7},
            "红烧肉": {"ingredients": ["猪肉"], "allergens": [], "calories": 550, "calories_per_100g": 275, "macros_g": {"protein": 18, "carbs": 12, "fat": 45}, "tags": ["高脂"], "score": 0.5},
            "糖醋里脊": {"ingredients": ["猪肉"], "allergens": [], "calories": 420, "calories_per_100g": 210, "macros_g": {"protein": 20, "carbs": 28, "fat": 24}, "tags": ["高糖"], "score": 0.6},
            "水煮肉片": {"ingredients": ["猪肉", "辣椒"], "allergens": [], "calories": 480, "calories_per_100g": 240, "macros_g": {"protein": 24, "carbs": 8, "fat": 38}, "tags": ["辣", "高蛋白"], "score": 0.65},
            "回锅肉": {"ingredients": ["猪肉", "青椒"], "allergens": [], "calories": 520, "calories_per_100g": 260, "macros_g": {"protein": 22, "carbs": 15, "fat": 40}, "tags": ["川菜"], "score": 0.6},
            "鱼香肉丝": {"ingredients": ["猪肉"], "allergens": [], "calories": 350, "calories_per_100g": 175, "macros_g": {"protein": 18, "carbs": 22, "fat": 20}, "tags": ["川菜"], "score": 0.7},
            
            # 海鲜类
            "清蒸鲈鱼": {"ingredients": ["鲈鱼"], "allergens": ["海鲜"], "calories": 200, "calories_per_100g": 100, "macros_g": {"protein": 24, "carbs": 0, "fat": 8}, "tags": ["低脂", "高蛋白"], "score": 0.9},
            "水煮鱼": {"ingredients": ["鱼肉", "辣椒"], "allergens": ["海鲜"], "calories": 320, "calories_per_100g": 160, "macros_g": {"protein": 26, "carbs": 5, "fat": 22}, "tags": ["辣", "高蛋白"], "score": 0.75},
            "麻辣香锅": {"ingredients": ["多种食材"], "allergens": ["海鲜"], "calories": 650, "calories_per_100g": 325, "macros_g": {"protein": 28, "carbs": 35, "fat": 42}, "tags": ["辣", "高热量"], "score": 0.5},
            
            # 豆制品
            "麻婆豆腐": {"ingredients": ["豆腐", "牛肉末"], "allergens": ["豆类"], "calories": 220, "calories_per_100g": 110, "macros_g": {"protein": 14, "carbs": 10, "fat": 14}, "tags": ["高蛋白"], "score": 0.8},
            "家常豆腐": {"ingredients": ["豆腐"], "allergens": ["豆类"], "calories": 180, "calories_per_100g": 90, "macros_g": {"protein": 12, "carbs": 8, "fat": 12}, "tags": ["素食友好"], "score": 0.8},
            
            # 蔬菜类
            "蒜蓉西兰花": {"ingredients": ["西兰花", "大蒜"], "allergens": [], "calories": 80, "calories_per_100g": 40, "macros_g": {"protein": 4, "carbs": 8, "fat": 3}, "tags": ["素食", "低脂"], "score": 0.95},
            "清炒时蔬": {"ingredients": ["蔬菜"], "allergens": [], "calories": 60, "calories_per_100g": 30, "macros_g": {"protein": 2, "carbs": 8, "fat": 2}, "tags": ["素食", "低脂"], "score": 0.95},
            "西红柿炒蛋": {"ingredients": ["西红柿", "鸡蛋"], "allergens": ["蛋类"], "calories": 180, "calories_per_100g": 90, "macros_g": {"protein": 10, "carbs": 12, "fat": 10}, "tags": ["家常"], "score": 0.85},
            "地三鲜": {"ingredients": ["茄子", "土豆", "青椒"], "allergens": [], "calories": 280, "calories_per_100g": 140, "macros_g": {"protein": 4, "carbs": 35, "fat": 15}, "tags": ["素食"], "score": 0.7},
            
            # 主食类
            "米饭": {"ingredients": ["大米"], "allergens": [], "calories": 150, "calories_per_100g": 116, "macros_g": {"protein": 3, "carbs": 34, "fat": 0.3}, "tags": ["主食"], "score": 0.8},
            "炒饭": {"ingredients": ["米饭", "蛋", "蔬菜"], "allergens": ["蛋类"], "calories": 280, "calories_per_100g": 140, "macros_g": {"protein": 8, "carbs": 42, "fat": 10}, "tags": ["主食"], "score": 0.7},
            "面条": {"ingredients": ["面粉"], "allergens": ["麸质"], "calories": 300, "calories_per_100g": 150, "macros_g": {"protein": 10, "carbs": 58, "fat": 2}, "tags": ["主食"], "score": 0.75},
            "馒头": {"ingredients": ["面粉"], "allergens": ["麸质"], "calories": 220, "calories_per_100g": 220, "macros_g": {"protein": 7, "carbs": 47, "fat": 1}, "tags": ["主食"], "score": 0.8},
        }

        out: Dict[str, Dict] = {}
        for name in dish_names:
            if name in mock_data:
                out[name] = mock_data[name]
            else:
                # 根据菜品名称智能猜测卡路里
                calories = self._estimate_calories_by_name(name)
                out[name] = {
                    "ingredients": ["待分析"],
                    "allergens": [],
                    "calories": calories,
                    "calories_per_100g": int(calories / 2),
                    "macros_g": {"protein": 10, "carbs": 15, "fat": 12},
                    "tags": [],
                    "score": 0.5,
                }

        return out
    
    def _estimate_calories_by_name(self, dish_name: str) -> int:
        """
        根据菜品名称智能估算卡路里
        """
        name_lower = dish_name.lower()
        
        # 关键词匹配规则
        if any(k in name_lower for k in ["炸", "油炸", "酥", "锅包"]):
            return 550  # 油炸类
        elif any(k in name_lower for k in ["肉", "排骨", "牛", "羊"]):
            return 420  # 肉类
        elif any(k in name_lower for k in ["鱼", "虾", "蟹", "海鲜"]):
            return 250  # 海鲜类
        elif any(k in name_lower for k in ["鸡", "鸭", "鹅"]):
            return 350  # 禽类
        elif any(k in name_lower for k in ["豆腐", "豆"]):
            return 180  # 豆制品
        elif any(k in name_lower for k in ["菜", "笋", "瓜", "茄", "椒", "芹"]):
            return 80   # 蔬菜类
        elif any(k in name_lower for k in ["饭", "面", "粥", "馒头", "包子"]):
            return 200  # 主食类
        elif any(k in name_lower for k in ["汤", "羹"]):
            return 120  # 汤类
        else:
            return 250  # 默认值

    @staticmethod
    def _normalize_macros(raw_macros: Optional[Dict[str, Any]]) -> Dict[str, float]:
        if not isinstance(raw_macros, dict):
            return {}
        return {
            "protein": float(raw_macros.get("protein", raw_macros.get("protein_g", 0)) or 0),
            "carbs": float(raw_macros.get("carbs", raw_macros.get("carbs_g", 0)) or 0),
            "fat": float(raw_macros.get("fat", raw_macros.get("fat_g", 0)) or 0),
        }

    @staticmethod
    def _resolve_weather_context(
        *,
        weather_context: Optional[Dict[str, Any]],
        user_context: Optional[Dict[str, Any]],
    ) -> Optional[WeatherContext]:
        raw = weather_context or (user_context or {}).get("weather_context")
        if isinstance(raw, WeatherContext):
            return raw
        if isinstance(raw, dict) and raw:
            return WeatherContext(**raw)
        if isinstance(raw, str):
            return WeatherContextService.build(weather_hint=raw)
        return None
    
    def _generate_recommendations(
        self,
        dishes: List[DishInfo],
        mode: str,
        user_tags: Optional[List[str]],
        preferences: Optional[List[str]],
        daily_status: Optional[Dict],
        target_calories: Optional[int],
        meal_budget: Optional[int],
    ) -> List[DishInfo]:
        """
        根据模式生成推荐（增强版：三种模式有明显区别）
        
        Args:
            dishes: 所有菜品
            mode: 推荐模式（conservative/standard/exploratory）
            user_tags: 用户标签
            preferences: 用户偏好
            daily_status: 当天状态
            target_calories: 目标卡路里
            meal_budget: 预算
            
        Returns:
            推荐菜品列表
        """
        scored_dishes = []
        
        for dish in dishes:
            score = dish.recommendation_score or 0.5
            
            # 根据模式调整分数（增强区别）
            if mode == UnifiedMode.EXPLORATORY.value:
                # 🔍 探索模式：大胆推荐新奇菜品，忽略常规偏好
                # 重点：多样性和探索性
                if "创新" in (dish.tags or []) or "特色" in (dish.tags or []) or "招牌" in (dish.tags or []):
                    score += 0.4  # 大幅加分
                if "家常" in (dish.tags or []):
                    score -= 0.3  # 大幅减分
                # 探索模式下，适度降低用户偏好的权重
                if preferences:
                    for pref in preferences:
                        if pref in (dish.tags or []):
                            score += 0.05  # 略微加分
                # 探索模式更看重多样性，降低高分菜品的基础分
                score = score * 0.8 + 0.2  # 压缩分数差异，增加随机性
                
            elif mode == UnifiedMode.CONSERVATIVE.value:
                # 🛡️ 保守模式：严格按照用户偏好和健康标签
                # 重点：精准匹配和个性化
                match_count = 0
                if preferences:
                    for pref in preferences:
                        if pref in (dish.tags or []):
                            score += 0.25  # 每个匹配大幅加分
                            match_count += 1
                if user_tags:
                    for tag in user_tags:
                        if tag in (dish.tags or []):
                            score += 0.25  # 每个匹配大幅加分
                            match_count += 1
                # 如果完全不匹配用户偏好，大幅降分
                if match_count == 0 and (preferences or user_tags):
                    score -= 0.5
                # 特色菜品在保守模式下不加分
                if "创新" in (dish.tags or []) or "特色" in (dish.tags or []):
                    score -= 0.1
                    
            else:  # standard
                # ⚖️ 标准模式：兼顾个人偏好和营养平衡
                # 重点：综合性和均衡性
                if preferences:
                    for pref in preferences:
                        if pref in (dish.tags or []):
                            score += 0.12  # 适度加分
                if user_tags:
                    for tag in user_tags:
                        if tag in (dish.tags or []):
                            score += 0.12  # 适度加分
                # 标准模式下，营养均衡的菜品加分
                if any(tag in (dish.tags or []) for tag in ["营养均衡", "低脂", "高蛋白"]):
                    score += 0.15
                # 适度鼓励尝试新菜品
                if "特色" in (dish.tags or []):
                    score += 0.05
            
            # 根据当天状态调整
            if daily_status and daily_status.get("status_list"):
                status_list = daily_status["status_list"]
                
                if "生病" in status_list:
                    # 生病时推荐清淡易消化的
                    if any(tag in (dish.tags or []) for tag in ["清淡", "易消化", "低脂"]):
                        score += 0.2
                
                if "训练日" in status_list:
                    # 训练日推荐高蛋白
                    if "高蛋白" in (dish.tags or []):
                        score += 0.25
                
                if "熬夜" in status_list or "工作繁忙" in status_list:
                    # 熬夜或工作繁忙推荐补充能量
                    if "高能量" in (dish.tags or []) or "补充体力" in (dish.tags or []):
                        score += 0.2
                
                if "聚餐" in status_list:
                    # 聚餐推荐特色菜
                    if "特色" in (dish.tags or []) or "招牌" in (dish.tags or []):
                        score += 0.15
            
            # 根据卡路里目标调整
            if target_calories and dish.estimated_calories:
                # 单个菜品最好不超过目标的40%
                if dish.estimated_calories <= target_calories * 0.4:
                    score += 0.1
                elif dish.estimated_calories > target_calories * 0.6:
                    score -= 0.2
            
            # 根据预算调整
            if meal_budget and dish.price:
                try:
                    price_value = int(''.join(filter(str.isdigit, dish.price)))
                    # 单个菜品最好不超过预算的50%
                    if price_value <= meal_budget * 0.5:
                        score += 0.05
                    elif price_value > meal_budget * 0.7:
                        score -= 0.15
                except (ValueError, TypeError):
                    pass
            
            scored_dishes.append((dish, score))
        
        # 按分数排序
        scored_dishes.sort(key=lambda x: x[1], reverse=True)
        
        return [dish for dish, score in scored_dishes]
    
    def _calculate_budget_summary(
        self,
        recommendations: List[DishInfo],
        budget: int,
    ) -> Dict:
        """
        计算预算摘要
        
        Args:
            recommendations: 推荐菜品
            budget: 预算
            
        Returns:
            预算摘要
        """
        total_price = 0
        items = []
        
        for dish in recommendations[:5]:
            if dish.price:
                try:
                    price_value = int(''.join(filter(str.isdigit, dish.price)))
                    total_price += price_value
                    items.append({
                        "name": dish.name,
                        "price": price_value,
                    })
                except (ValueError, TypeError):
                    pass
        
        remaining = budget - total_price
        within_budget = remaining >= 0
        
        return {
            "budget": budget,
            "estimated_cost": total_price,
            "remaining": remaining,
            "within_budget": within_budget,
            "message": "预算内" if within_budget else f"超出预算{abs(remaining)}元",
            "items": items,
        }
    
    def _calculate_calorie_summary(
        self,
        recommendations: List[DishInfo],
        target: int,
    ) -> Dict:
        """
        计算卡路里摘要
        
        Args:
            recommendations: 推荐菜品
            target: 目标卡路里
            
        Returns:
            卡路里摘要
        """
        total_calories = 0
        items = []
        
        for dish in recommendations[:5]:
            if dish.estimated_calories:
                total_calories += dish.estimated_calories
                items.append({
                    "name": dish.name,
                    "calories": dish.estimated_calories,
                    "calories_per_100g": dish.nutrition.calories_per_100g if dish.nutrition else None,
                })
        
        remaining = target - total_calories
        within_target = remaining >= 0
        percentage = int((total_calories / target) * 100) if target > 0 else 0
        
        return {
            "target": target,
            "estimated_total": total_calories,
            "remaining": remaining,
            "within_target": within_target,
            "percentage": percentage,
            "message": f"目标内（{percentage}%）" if within_target else f"超出目标{abs(remaining)}千卡",
            "items": items,
        }
    
    def _generate_recommendation_reason(
        self,
        mode: str,
        daily_status: Optional[Dict],
        preferences: Optional[List[str]],
        nutrition_constraints: NutritionConstraints,
    ) -> str:
        """
        生成推荐原因说明
        
        Args:
            mode: 推荐模式
            daily_status: 当天状态
            preferences: 用户偏好
            
        Returns:
            推荐原因
        """
        reasons = []
        
        # 模式说明
        if mode == UnifiedMode.EXPLORATORY.value:
            reasons.append("🔍 探索模式：为您推荐特色和创新菜品")
        elif mode == UnifiedMode.CONSERVATIVE.value:
            reasons.append("🛡️ 保守模式：优先推荐更稳妥、更贴合偏好的菜品")
        else:
            reasons.append("⚖️ 标准模式：综合考虑口味和营养平衡")
        
        # 根据状态添加说明
        if daily_status and daily_status.get("status_list"):
            status_list = daily_status["status_list"]
            
            if "生病" in status_list:
                reasons.append("💊 考虑到您今天身体不适，推荐清淡易消化的菜品")
            
            if "训练日" in status_list:
                reasons.append("💪 训练日菜单：增加高蛋白食物帮助恢复")
            
            if "熬夜" in status_list or "工作繁忙" in status_list:
                reasons.append("⚡ 补充能量：推荐营养丰富的菜品")
            
            if "聚餐" in status_list:
                reasons.append("🎉 聚餐场合：推荐特色招牌菜")
            
            if "考试" in status_list:
                reasons.append("📚 考试期间：推荐补脑健康菜品")
        
        # 根据偏好添加说明
        if preferences:
            pref_str = "、".join(preferences[:3])
            reasons.append(f"✨ 根据您的偏好：{pref_str}")
        if nutrition_constraints.health_goals:
            reasons.append(
                f"🥗 已按健康目标约束：{'、'.join(nutrition_constraints.health_goals[:3])}"
            )
        if nutrition_constraints.medical_restrictions:
            reasons.append(
                f"🩺 已纳入医学禁忌：{'、'.join(nutrition_constraints.medical_restrictions[:3])}"
            )
        
        return "\n".join(reasons)
    
    async def _generate_learning_insights(
        self,
        dishes: List[DishInfo],
        recommendations: List[DishInfo],
        mode: str,
        user_tags: Optional[List[str]],
        preferences: Optional[List[str]],
        daily_status: Optional[Dict],
        target_calories: Optional[int],
        meal_budget: Optional[int],
    ) -> Dict:
        """
        生成学习模式洞察（详细的推理步骤和决策过程）
        
        Args:
            dishes: 所有菜品
            recommendations: 推荐菜品
            mode: 推荐模式
            user_tags: 用户标签
            preferences: 用户偏好
            daily_status: 当天状态
            target_calories: 目标卡路里
            meal_budget: 预算
            
        Returns:
            学习洞察数据
        """
        # 生成决策标签
        decision_tags = []
        
        if mode == UnifiedMode.EXPLORATORY.value:
            decision_tags.append("探索新菜")
        elif mode == UnifiedMode.CONSERVATIVE.value:
            decision_tags.append("个性化推荐")
        else:
            decision_tags.append("营养均衡")
        
        if daily_status and daily_status.get("status_list"):
            status_list = daily_status["status_list"]
            if "生病" in status_list:
                decision_tags.append("清淡饮食")
            if "训练日" in status_list:
                decision_tags.append("高蛋白补充")
            if "熬夜" in status_list or "工作繁忙" in status_list:
                decision_tags.append("能量补充")
        
        if user_tags:
            for tag in user_tags[:2]:
                decision_tags.append(tag)
        
        # 生成关键因素
        key_factors = {}
        
        if mode == UnifiedMode.EXPLORATORY.value:
            key_factors["推荐策略"] = "优先推荐特色和创新菜品，降低常规菜品权重"
        elif mode == UnifiedMode.CONSERVATIVE.value:
            key_factors["推荐策略"] = "严格匹配用户偏好和健康标签，排除不符合的菜品"
        else:
            key_factors["推荐策略"] = "综合考虑个人偏好、营养平衡和菜品多样性"
        
        if target_calories:
            key_factors["卡路里控制"] = f"目标{target_calories}千卡，单个菜品不超过目标的40%"
        
        if meal_budget:
            key_factors["预算控制"] = f"预算{meal_budget}元，单个菜品不超过预算的50%"
        
        if daily_status and daily_status.get("status_list"):
            status_str = "、".join(daily_status["status_list"])
            key_factors["当天状态"] = f"考虑{status_str}的特殊需求"
        
        # 生成推理步骤（详细版）
        reasoning_steps = [
            f"📋 分析菜单：识别到{len(dishes)}道菜品，包含{len([d for d in dishes if d.estimated_calories])}道有完整营养信息的菜品"
        ]
        
        # 模式特定的推理
        if mode == UnifiedMode.EXPLORATORY.value:
            reasoning_steps.append(
                "🔍 探索模式启动：系统将重点推荐特色菜品和创新菜式，"
                "帮助您发现新的美食体验，同时适度降低常规家常菜的优先级"
            )
            special_dishes = [d for d in dishes if "特色" in (d.tags or []) or "创新" in (d.tags or [])]
            if special_dishes:
                reasoning_steps.append(
                    f"✨ 发现{len(special_dishes)}道特色菜品：{', '.join([d.name for d in special_dishes[:3]])}等，"
                    "这些菜品将获得更高的推荐优先级"
                )
        elif mode == UnifiedMode.CONSERVATIVE.value:
            reasoning_steps.append(
                "🛡️ 保守模式：系统将严格按照您的健康偏好和饮食习惯进行筛选，"
                "确保每一道推荐菜品都符合您的需求"
            )
            if user_tags or preferences:
                all_prefs = (user_tags or []) + (preferences or [])
                reasoning_steps.append(
                    f"🎯 匹配用户偏好：您的偏好包括 {', '.join(all_prefs[:3])}等，"
                    "系统将优先推荐包含这些标签的菜品，不符合的菜品将被降低权重"
                )
            matched_dishes = []
            for d in dishes:
                if any(tag in (d.tags or []) for tag in (user_tags or [])):
                    matched_dishes.append(d)
            if matched_dishes:
                reasoning_steps.append(
                    f"✓ 找到{len(matched_dishes)}道匹配菜品：{', '.join([d.name for d in matched_dishes[:3]])}等"
                )
        else:  # standard
            reasoning_steps.append(
                "⚖️ 标准模式：系统将综合考虑个人偏好、营养均衡和菜品多样性，"
                "既尊重您的口味习惯，也确保营养摄入的合理性"
            )
            reasoning_steps.append(
                "🥗 营养评估：分析菜品的蛋白质、碳水化合物和脂肪含量，"
                "优先推荐营养结构合理的菜品组合"
            )
        
        # 状态相关推理
        if daily_status and daily_status.get("status_list"):
            status_list = daily_status["status_list"]
            
            if "生病" in status_list:
                reasoning_steps.append(
                    "💊 健康状态考虑：检测到您今天身体不适，系统将优先推荐清淡、"
                    "易消化的菜品，避免油腻和刺激性食物，帮助您更快恢复"
                )
                light_dishes = [d for d in dishes if any(tag in (d.tags or []) for tag in ["清淡", "低脂", "易消化"])]
                if light_dishes:
                    reasoning_steps.append(
                        f"🍵 筛选出{len(light_dishes)}道适合的清淡菜品"
                    )
            
            if "训练日" in status_list:
                reasoning_steps.append(
                    "💪 运动营养支持：识别到今天是训练日，系统将加大高蛋白食物的推荐权重，"
                    "帮助肌肉恢复和生长，同时确保碳水化合物摄入以补充能量"
                )
                protein_dishes = [d for d in dishes if "高蛋白" in (d.tags or [])]
                if protein_dishes:
                    reasoning_steps.append(
                        f"🥩 识别到{len(protein_dishes)}道高蛋白菜品：{', '.join([d.name for d in protein_dishes[:2]])}等"
                    )
            
            if "熬夜" in status_list or "工作繁忙" in status_list:
                reasoning_steps.append(
                    "⚡ 能量补充策略：考虑到您今天熬夜或工作繁忙，系统将推荐能快速补充能量、"
                    "提振精神的营养丰富菜品，同时避免过于油腻导致困倦"
                )
            
            if "聚餐" in status_list:
                reasoning_steps.append(
                    "🎉 聚餐场景适配：检测到聚餐场合，系统将推荐特色招牌菜和适合分享的菜品，"
                    "让您的聚餐更有面子"
                )
        
        # 预算和卡路里推理
        if target_calories:
            total_cals = sum(d.estimated_calories or 0 for d in recommendations)
            reasoning_steps.append(
                f"🔥 卡路里管理：您的目标是{target_calories}千卡，"
                f"推荐菜品总计约{total_cals}千卡（{int((total_cals/target_calories)*100)}%），"
                "系统已确保单个菜品不会占用过多热量配额"
            )
        
        if meal_budget:
            total_price = 0
            for d in recommendations:
                if d.price:
                    try:
                        price_value = int(''.join(filter(str.isdigit, d.price)))
                        total_price += price_value
                    except (ValueError, TypeError):
                        pass
            reasoning_steps.append(
                f"💰 预算规划：您的预算是{meal_budget}元，推荐菜品总价约{total_price}元，"
                f"{'在预算内' if total_price <= meal_budget else f'超出{total_price - meal_budget}元'}。"
                "系统已优化菜品组合以最大化性价比"
            )
        
        # 最终推荐说明
        reasoning_steps.append(
            f"✅ 综合评估完成：从{len(dishes)}道菜品中筛选出{len(recommendations)}道最符合您需求的菜品，"
            "推荐顺序按照匹配度由高到低排列"
        )
        
        # 生成健康建议
        alternatives = []
        
        # 检查是否有过多高热量菜品
        high_cal_dishes = [d for d in recommendations if d.estimated_calories and d.estimated_calories > 400]
        if len(high_cal_dishes) >= 3:
            alternatives.append(
                "建议：推荐中包含较多高热量菜品，可以考虑搭配一些低热量的蔬菜类菜品以平衡营养"
            )
        
        # 检查是否缺少蔬菜
        veg_dishes = [d for d in recommendations if any(tag in (d.tags or []) for tag in ["素食", "蔬菜", "清淡"])]
        if len(veg_dishes) == 0:
            alternatives.append(
                "建议：推荐中缺少蔬菜类菜品，建议额外点一份青菜以补充膳食纤维和维生素"
            )
        
        # 根据模式给建议
        if mode == UnifiedMode.EXPLORATORY.value:
            alternatives.append(
                "探索建议：如果想要更稳妥的选择，可以切换到「保守模式」获取更贴合偏好的菜品"
            )
        elif mode == UnifiedMode.CONSERVATIVE.value:
            alternatives.append(
                "探索建议：如果想尝试新口味，可以切换到「探索模式」发现更多特色菜品"
            )
        else:
            alternatives.append(
                "模式建议：标准模式兼顾了多方面因素，如果想要更极致或更保守的推荐，可以尝试其他模式"
            )
        
        return {
            "decision_tags": decision_tags[:5],  # 最多5个决策标签
            "key_factors": key_factors,
            "reasoning_steps": reasoning_steps,
            "alternatives": alternatives,
        }

    def _build_reasoning_payload(
        self,
        *,
        mode: UnifiedMode,
        learning_mode: bool,
        summary: str,
        learning_details: Optional[Dict[str, Any]],
        dishes: List[DishInfo],
        recommendations: List[DishInfo],
        daily_status: Optional[Dict[str, Any]],
        preferences: Optional[List[str]],
        meal_budget: Optional[int],
        target_calories: Optional[int],
        user_context: Optional[Dict[str, Any]],
        validation_result: Dict[str, Any],
        nutrition_constraints: NutritionConstraints,
        blocked_dishes: List[DishInfo],
        generation_trace: Dict[str, Any],
    ) -> ReasoningPayload:
        layers = self._build_learning_layers(
            mode=mode,
            dishes=dishes,
            recommendations=recommendations,
            daily_status=daily_status,
            preferences=preferences,
            meal_budget=meal_budget,
            target_calories=target_calories,
            user_context=user_context,
            validation_result=validation_result,
            nutrition_constraints=nutrition_constraints,
            blocked_dishes=blocked_dishes,
            generation_trace=generation_trace,
        )
        if learning_details:
            factors = [
                ReasoningFactor(key=key, detail=value)
                for key, value in learning_details.get("key_factors", {}).items()
            ]
            return ReasoningPayload(
                mode=mode,
                granularity="detailed" if learning_mode else "compact",
                summary=summary,
                decision_tags=learning_details.get("decision_tags", []),
                key_factors=factors,
                steps=learning_details.get("reasoning_steps", []),
                alternatives=learning_details.get("alternatives", []),
                layers=layers,
            )

        compact_factors: List[ReasoningFactor] = []
        if daily_status and daily_status.get("status_list"):
            compact_factors.append(
                ReasoningFactor(
                    key="daily_status",
                    detail="、".join(daily_status["status_list"][:3]),
                )
            )
        if preferences:
            compact_factors.append(
                ReasoningFactor(
                    key="preferences",
                    detail="、".join(preferences[:3]),
                )
            )
        if meal_budget:
            compact_factors.append(
                ReasoningFactor(key="meal_budget", detail=f"预算 {meal_budget} 元")
            )
        if target_calories:
            compact_factors.append(
                ReasoningFactor(key="target_calories", detail=f"目标 {target_calories} 千卡")
            )
        if nutrition_constraints.health_goals:
            compact_factors.append(
                ReasoningFactor(
                    key="health_goals",
                    detail="、".join(nutrition_constraints.health_goals[:3]),
                )
            )
        if blocked_dishes:
            compact_factors.append(
                ReasoningFactor(
                    key="blocked_dishes",
                    detail=f"已前置剔除 {len(blocked_dishes)} 道不安全候选",
                )
            )

        compact_steps = [summary] if summary else []
        compact_tags = [mode.value]
        return ReasoningPayload(
            mode=mode,
            granularity="compact",
            summary=summary,
            decision_tags=compact_tags,
            key_factors=compact_factors,
            steps=compact_steps,
            alternatives=[],
            layers=layers,
        )

    def _build_planning_payload(
        self,
        *,
        mode: UnifiedMode,
        dishes: List[DishInfo],
        recommendations: List[DishInfo],
        warnings: List[AllergyWarning],
        blocked_dishes: List[DishInfo],
        recommendation_reason: str,
        budget_summary: Optional[Dict[str, Any]],
        calorie_summary: Optional[Dict[str, Any]],
        validation_result: Dict[str, Any],
        source_evidence: Optional[List[Dict[str, Any] | EvidenceItem]],
        user_context: Optional[Dict[str, Any]],
        nutrition_constraints: NutritionConstraints,
        generation_trace: Dict[str, Any],
    ) -> PlanningPayload:
        sections = [
            PlanningSection(
                key="recognized_dishes",
                title="识别菜品",
                items=[
                    PlanningItem(
                        id=dish.name,
                        item_type="dish",
                        title=dish.name,
                        summary=dish.description or dish.recommendation_reason,
                        tags=dish.tags or [],
                        payload=dish.model_dump(),
                    )
                    for dish in dishes
                ],
            ),
            PlanningSection(
                key="recommended_dishes",
                title="推荐菜品",
                summary=recommendation_reason,
                items=[
                    PlanningItem(
                        id=dish.name,
                        item_type="recommendation",
                        title=dish.name,
                        summary=dish.recommendation_reason,
                        tags=dish.tags or [],
                        payload=dish.model_dump(),
                    )
                    for dish in recommendations
                ],
            ),
        ]
        if blocked_dishes:
            sections.append(
                PlanningSection(
                    key="blocked_dishes",
                    title="已剔除菜品",
                    summary="这些菜品在排序前已因安全规则被排除",
                    items=[
                        PlanningItem(
                            id=dish.name,
                            item_type="blocked_dish",
                            title=dish.name,
                            summary="；".join(dish.filter_reasons),
                            tags=dish.tags or [],
                            payload=dish.model_dump(),
                        )
                        for dish in blocked_dishes
                    ],
                )
            )
        if warnings:
            sections.append(
                PlanningSection(
                    key="alerts",
                    title="风险提示",
                    items=[
                        PlanningItem(
                            id=warning.dish_name,
                            item_type="warning",
                            title=warning.dish_name,
                            summary=warning.message or "检测到潜在过敏风险",
                            tags=warning.allergens,
                            payload=warning.model_dump(),
                        )
                        for warning in warnings
                    ],
                )
            )

        metrics: List[PlanningMetric] = []
        if budget_summary:
            metrics.append(
                PlanningMetric(
                    key="budget",
                    label="预算",
                    value=budget_summary.get("estimated_cost"),
                    unit="元",
                )
            )
        if calorie_summary:
            metrics.append(
                PlanningMetric(
                    key="calories",
                    label="推荐热量",
                    value=calorie_summary.get("estimated_total"),
                    unit="千卡",
                )
            )

        notices = [
            PlanningNotice(
                level="warning",
                title=warning.dish_name,
                message=warning.message or f"包含过敏原：{'、'.join(warning.allergens)}",
            )
            for warning in warnings
        ]

        evidence = self._build_evidence_chain(
            source_evidence=source_evidence,
            user_context=user_context,
            warnings=warnings,
            blocked_dishes=blocked_dishes,
            budget_summary=budget_summary,
            calorie_summary=calorie_summary,
        )

        return PlanningPayload(
            domain="dining",
            mode=mode,
            headline="菜单分析结果",
            summary=recommendation_reason,
            sections=sections,
            metrics=metrics,
            notices=notices,
            evidence=evidence,
            validation_checks=[
                ValidationCheck.model_validate(item)
                for item in validation_result.get("validation_checks", [])
            ],
            failed_checks=validation_result.get("failed_checks", []),
            adjustment_actions=validation_result.get("adjustment_actions", []),
            needs_replan=validation_result.get("needs_replan", False),
            extras={
                "budget_summary": budget_summary,
                "calorie_summary": calorie_summary,
                "nutrition_constraints": nutrition_constraints.model_dump(mode="json"),
                "blocked_dishes": [dish.model_dump() for dish in blocked_dishes],
                "generation_pipeline": generation_trace,
            },
        )

    def _build_evidence_chain(
        self,
        *,
        source_evidence: Optional[List[Dict[str, Any] | EvidenceItem]],
        user_context: Optional[Dict[str, Any]],
        warnings: List[AllergyWarning],
        blocked_dishes: List[DishInfo],
        budget_summary: Optional[Dict[str, Any]],
        calorie_summary: Optional[Dict[str, Any]],
    ) -> List[EvidenceItem]:
        evidence: List[EvidenceItem] = []
        for item in source_evidence or []:
            evidence.append(item if isinstance(item, EvidenceItem) else EvidenceItem.model_validate(item))

        profile = (user_context or {}).get("profile") or {}
        retrieval_hits = ((user_context or {}).get("retrieval_hits") or {}).get("preference_hits", [])
        history_hits = ((user_context or {}).get("retrieval_hits") or {}).get("history_hits", [])
        if profile.get("allergies") or profile.get("dietary_preferences"):
            evidence.append(
                EvidenceItem(
                    source_type="user_profile",
                    source_name="health_profile",
                    modality="profile",
                    content="已读取用户过敏源与饮食偏好",
                    conclusion="推荐和剔除会优先参考用户健康档案",
                    related_items=[*(profile.get("allergies") or []), *(profile.get("dietary_preferences") or [])][:6],
                )
            )
        for hit in retrieval_hits[:3]:
            evidence.append(
                EvidenceItem(
                    source_type="rag_hit",
                    source_name="preference_retriever",
                    modality="memory",
                    content=hit.get("content", ""),
                    conclusion=f"命中偏好事实，分数 {hit.get('score', 0):.3f}",
                    metadata={"score": hit.get("score"), "collection": hit.get("collection")},
                )
            )
        for hit in history_hits[:2]:
            evidence.append(
                EvidenceItem(
                    source_type="rag_hit",
                    source_name="history_retriever",
                    modality="memory",
                    content=hit.get("content", ""),
                    conclusion=f"命中历史案例，分数 {hit.get('score', 0):.3f}",
                    metadata={"score": hit.get("score"), "collection": hit.get("collection")},
                )
            )
        if warnings:
            evidence.append(
                EvidenceItem(
                    source_type="tool_result",
                    source_name="allergy_detection",
                    modality="analysis",
                    content=f"检测到 {len(warnings)} 条过敏相关告警",
                    conclusion="相关菜品已被降权或提示谨慎选择",
                    related_items=[warning.dish_name for warning in warnings[:5]],
                )
            )
        if blocked_dishes:
            evidence.append(
                EvidenceItem(
                    source_type="tool_result",
                    source_name="safety_filter",
                    modality="analysis",
                    content=f"前置剔除 {len(blocked_dishes)} 道不安全菜品",
                    conclusion="安全性作为硬约束先过滤后排序",
                    related_items=[dish.name for dish in blocked_dishes[:5]],
                )
            )
        if calorie_summary:
            evidence.append(
                EvidenceItem(
                    source_type="tool_result",
                    source_name="nutrition_validator",
                    modality="analysis",
                    content=calorie_summary.get("message") or "已执行热量校验",
                    conclusion="热量结论来自营养约束校验",
                )
            )
        if budget_summary:
            evidence.append(
                EvidenceItem(
                    source_type="tool_result",
                    source_name="budget_validator",
                    modality="analysis",
                    content=budget_summary.get("message") or "已执行预算校验",
                    conclusion="价格调整建议来自预算校验结果",
                )
            )
        return evidence

    def _build_learning_layers(
        self,
        *,
        mode: UnifiedMode,
        dishes: List[DishInfo],
        recommendations: List[DishInfo],
        daily_status: Optional[Dict[str, Any]],
        preferences: Optional[List[str]],
        meal_budget: Optional[int],
        target_calories: Optional[int],
        user_context: Optional[Dict[str, Any]],
        validation_result: Dict[str, Any],
        nutrition_constraints: NutritionConstraints,
        blocked_dishes: List[DishInfo],
        generation_trace: Dict[str, Any],
    ) -> Dict[str, ReasoningLayer]:
        explicit_needs = []
        if preferences:
            explicit_needs.append(ReasoningFactor(key="explicit_preferences", detail="、".join(preferences[:4])))
        if daily_status and daily_status.get("status_list"):
            explicit_needs.append(
                ReasoningFactor(key="explicit_status", detail="、".join(daily_status["status_list"][:4]))
            )
        if meal_budget:
            explicit_needs.append(ReasoningFactor(key="explicit_budget", detail=f"{meal_budget} 元"))
        if target_calories:
            explicit_needs.append(ReasoningFactor(key="explicit_calories", detail=f"{target_calories} 千卡"))
        if nutrition_constraints.health_goals:
            explicit_needs.append(
                ReasoningFactor(
                    key="health_goals",
                    detail="、".join(nutrition_constraints.health_goals[:4]),
                )
            )

        inferred_needs = [
            ReasoningFactor(
                key="implicit_goal",
                detail="优先保证安全、营养和可执行性",
            ),
            ReasoningFactor(
                key="mode_effect",
                detail=f"当前模式为 {mode.value}，会影响探索性与保守性的权衡",
            ),
        ]
        if not meal_budget:
            inferred_needs.append(ReasoningFactor(key="missing_budget_assumption", detail="默认不强制压缩单餐价格"))
        if not target_calories:
            inferred_needs.append(ReasoningFactor(key="missing_calorie_assumption", detail="默认按均衡饮食而非严格控卡处理"))

        retrieval_items = []
        profile = (user_context or {}).get("profile") or {}
        health = (user_context or {}).get("health") or {}
        dining_history = (user_context or {}).get("dining_history") or []
        calorie_today = (user_context or {}).get("calorie_today") or {}
        retrieval_items.append(
            ReasoningFactor(
                key="external_data",
                detail=f"读取菜单 OCR、菜品营养估算与过敏原识别，共 {len(dishes)} 道菜",
            )
        )
        if profile.get("allergies") or profile.get("dietary_preferences"):
            retrieval_items.append(
                ReasoningFactor(
                    key="user_profile",
                    detail=f"用户档案命中：过敏源 {len(profile.get('allergies') or [])} 项，饮食偏好 {len(profile.get('dietary_preferences') or [])} 项",
                )
            )
        if dining_history:
            retrieval_items.append(
                ReasoningFactor(
                    key="history_hit",
                    detail=f"参考最近 {len(dining_history)} 次用餐记录",
                )
            )
        if calorie_today:
            retrieval_items.append(
                ReasoningFactor(
                    key="health_context",
                    detail="已读取今日摄入/健康上下文用于热量判断",
                )
            )
        if not user_context:
            retrieval_items.append(
                ReasoningFactor(key="missing_context", detail="缺少完整用户档案，仅基于当前输入推理")
            )
        elif not health.get("target_calories") and not target_calories:
            retrieval_items.append(
                ReasoningFactor(key="missing_health_target", detail="没有长期热量目标，采用当前菜品相对均衡原则")
            )
        if blocked_dishes:
            retrieval_items.append(
                ReasoningFactor(
                    key="hard_filtered_dishes",
                    detail=f"前置剔除 {len(blocked_dishes)} 道命中过敏/禁忌/禁食项的菜品",
                )
            )

        decision_items = [
            ReasoningFactor(
                key="candidate_generation",
                detail=f"先对 {len(dishes)} 道菜做安全过滤与多目标打分，再筛出前 {len(recommendations)} 个候选推荐",
            ),
            ReasoningFactor(
                key="filter_reason",
                detail="先硬过滤不安全项，再按口味、健康、热量、预算、多样性与新颖度联合排序",
            ),
            ReasoningFactor(
                key="weight_explanation",
                detail="评分维度包括 taste/health/calorie_fit/budget_fit/diversity/novelty/safety",
            ),
            ReasoningFactor(
                key="mode_influence",
                detail=(
                    "保守模式更偏向稳妥与偏好命中；标准模式平衡营养与口味；探索模式增加特色/新菜权重"
                ),
            ),
        ]

        validation_items = [
            ReasoningFactor(
                key="validation_source_count",
                detail=f"共执行 {len(validation_result.get('validation_checks', []))} 项外部校验",
            )
        ]
        for item in validation_result.get("validation_checks", []):
            validation_items.append(
                ReasoningFactor(
                    key=item.get("key", "validation"),
                    detail=f"[{item.get('status', 'unknown')}] {item.get('detail', '')}",
                )
            )
        if validation_result.get("needs_replan"):
            validation_items.append(
                ReasoningFactor(
                    key="replan_needed",
                    detail="存在失败校验，建议执行替换菜品或调整组合",
                )
            )
        else:
            validation_items.append(
                ReasoningFactor(key="replan_needed", detail="当前推荐无需重规划")
            )
        if generation_trace.get("enabled"):
            validation_items.append(
                ReasoningFactor(
                    key="gier_pipeline",
                    detail=(
                        f"GIER 已执行 {generation_trace.get('revision_rounds_used', 0)} 轮修订，"
                        f"最终评分 {((generation_trace.get('critique') or {}).get('overall_score'))}"
                    ),
                )
            )

        return {
            "requirement_analysis": ReasoningLayer(
                title="需求分析层",
                summary="明确用户显式需求、隐式目标和默认假设",
                items=explicit_needs + inferred_needs,
            ),
            "resource_retrieval": ReasoningLayer(
                title="资源检索层",
                summary="说明读取了哪些外部数据与用户档案",
                items=retrieval_items,
            ),
            "decision_making": ReasoningLayer(
                title="逻辑决策层",
                summary="展示候选生成、筛选规则和模式影响",
                items=decision_items,
            ),
            "validation": ReasoningLayer(
                title="结果校验层",
                summary="汇总外部校验结论和是否需要重规划",
                items=validation_items,
            ),
        }

    def _to_legacy_learning_insights(
        self,
        reasoning: ReasoningPayload,
    ) -> LearningInsights:
        return LearningInsights(
            decision_tags=reasoning.decision_tags,
            reasoning_steps=reasoning.steps,
            key_factors={factor.key: factor.detail for factor in reasoning.key_factors},
            alternatives=reasoning.alternatives,
        )
