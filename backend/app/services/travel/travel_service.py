"""
智能出行服务
"""
import asyncio
import json
import logging
import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.constants.modes import UnifiedMode, normalize_mode
from app.core.tools.base import ToolDefinition
from app.core.tools.executor import ToolExecutor
from app.core.tools.registry import ToolRegistry
from app.schemas.common.planning import (
    PlanningItem,
    PlanningMetric,
    PlanningPayload,
    PlanningSection,
    ValidationCheck,
)
from app.schemas.common.evidence import EvidenceItem
from app.schemas.common.reasoning import ReasoningFactor, ReasoningLayer, ReasoningPayload
from app.services.context.weather_context_service import WeatherContextService
from app.services.cross_domain.linkage_service import CrossDomainLinkageService
from app.services.generation.gier_pipeline import GIERPipeline
from app.services.policy.mode_policy_service import ModePolicyService
from app.services.validation.planning_validator import PlanningValidator
from app.services.travel.amap_service import AMapService
from app.services.travel.constraints import ConstraintSet, TravelConstraintBuilder
from app.services.travel.itinerary_generator import ItineraryGenerator, TravelPlanCandidate
from app.services.travel.itinerary_scorer import ItineraryScorer
from app.services.travel.replan_service import ReplanService
from app.services.travel.ticketing_service import TicketingService
from app.services.user.ai_client import AMapWeatherClient, DeepSeekClient
from app.schemas.travel import (
    DayItinerary,
    ActivityItem,
    Attraction,
    Location,
    RouteInfo,
    RealTimeWeather,
    MapConfig,
    DayTimeline,
    TimelineItem,
)


logger = logging.getLogger(__name__)


class TravelChatToolInput(BaseModel):
    messages: List[Dict[str, Any]]
    temperature: float = 0.7
    max_tokens: int = 2000
    response_format: Optional[Dict[str, Any]] = None


class TextToolOutput(BaseModel):
    text: str = ""


class CityInfoToolInput(BaseModel):
    city_name: str


class OptionalDictToolOutput(BaseModel):
    data: Optional[Dict[str, Any]] = None


class WeatherForecastToolInput(BaseModel):
    city_name: str
    start_date: date
    end_date: date


class AttractionSearchToolInput(BaseModel):
    city: str
    mode: str = UnifiedMode.STANDARD.value
    user_preferences: Optional[List[str]] = None
    limit: int = 15


class ListDictToolOutput(BaseModel):
    items: List[Dict[str, Any]] = Field(default_factory=list)


class RealTimeWeatherToolInput(BaseModel):
    city: str
    adcode: Optional[str] = None


class ScenicRouteToolInput(BaseModel):
    city: str
    attractions: List[Dict[str, Any]]


class TravelService:
    """
旅游规划服务
"""

    def __init__(self, deepseek_client=None):
        self.deepseek_client = deepseek_client or DeepSeekClient()
        self.weather_client = AMapWeatherClient()
        self.amap_service = AMapService()  # 高德地图服务
        self.ticketing_service = TicketingService()
        self.itinerary_generator = ItineraryGenerator()
        self.itinerary_scorer = ItineraryScorer()
        self.replan_service = ReplanService()
        self.cross_domain_linkage_service = CrossDomainLinkageService()
        self.gier_pipeline = GIERPipeline.for_scene(scene="travel_final_plan", deepseek_client=self.deepseek_client)
        self.tool_registry = self._build_tool_registry()
        self.tool_executor = ToolExecutor(self.tool_registry, logger=logger)

    def _build_tool_registry(self) -> ToolRegistry:
        registry = ToolRegistry()
        registry.register(
            ToolDefinition(
                name="travel.chat_completion",
                input_model=TravelChatToolInput,
                output_model=TextToolOutput,
                handler=self._run_chat_completion,
                timeout_seconds=180.0,
                max_retries=2,
                fallback_handler=self._fallback_chat_completion,
            )
        )
        registry.register(
            ToolDefinition(
                name="travel.city_info",
                input_model=CityInfoToolInput,
                output_model=OptionalDictToolOutput,
                handler=self._run_city_info,
                timeout_seconds=60.0,
                max_retries=1,
                fallback_handler=self._fallback_optional_dict,
            )
        )
        registry.register(
            ToolDefinition(
                name="travel.weather_forecast",
                input_model=WeatherForecastToolInput,
                output_model=OptionalDictToolOutput,
                handler=self._run_weather_forecast,
                timeout_seconds=60.0,
                max_retries=1,
                fallback_handler=self._fallback_weather_forecast,
            )
        )
        registry.register(
            ToolDefinition(
                name="travel.real_time_weather",
                input_model=RealTimeWeatherToolInput,
                output_model=OptionalDictToolOutput,
                handler=self._run_real_time_weather,
                timeout_seconds=60.0,
                max_retries=1,
                fallback_handler=self._fallback_optional_dict,
            )
        )
        registry.register(
            ToolDefinition(
                name="travel.attraction_search",
                input_model=AttractionSearchToolInput,
                output_model=ListDictToolOutput,
                handler=self._run_attraction_search,
                timeout_seconds=90.0,
                max_retries=1,
                fallback_handler=self._fallback_list_output,
            )
        )
        registry.register(
            ToolDefinition(
                name="travel.scenic_route",
                input_model=ScenicRouteToolInput,
                output_model=OptionalDictToolOutput,
                handler=self._run_scenic_route,
                timeout_seconds=90.0,
                max_retries=1,
                fallback_handler=self._fallback_optional_dict,
            )
        )
        return registry

    async def _run_chat_completion(self, tool_input: TravelChatToolInput) -> Dict[str, str]:
        text = await self.deepseek_client.chat_completion(
            messages=tool_input.messages,
            temperature=tool_input.temperature,
            max_tokens=tool_input.max_tokens,
            response_format=tool_input.response_format,
        )
        return {"text": text}

    async def _fallback_chat_completion(
        self,
        error: Exception,
        tool_input: TravelChatToolInput,
    ) -> Dict[str, str]:
        logger.warning("Using travel chat fallback due to error: %s", error)
        return {"text": ""}

    async def _run_city_info(self, tool_input: CityInfoToolInput) -> Dict[str, Any]:
        return {"data": await self.amap_service.get_city_info(tool_input.city_name)}

    async def _run_weather_forecast(self, tool_input: WeatherForecastToolInput) -> Dict[str, Any]:
        data = await self.weather_client.get_weather_forecast(
            tool_input.city_name,
            tool_input.start_date,
            tool_input.end_date,
        )
        return {"data": data}

    async def _fallback_weather_forecast(
        self,
        error: Exception,
        tool_input: WeatherForecastToolInput,
    ) -> Dict[str, Any]:
        logger.warning("Using weather fallback due to error: %s", error)
        return {
            "data": self.weather_client._get_mock_weather(
                tool_input.city_name,
                tool_input.start_date,
                tool_input.end_date,
            )
        }

    async def _run_real_time_weather(self, tool_input: RealTimeWeatherToolInput) -> Dict[str, Any]:
        data = await self.amap_service.get_weather(tool_input.city, adcode=tool_input.adcode)
        return {"data": data}

    async def _run_attraction_search(self, tool_input: AttractionSearchToolInput) -> Dict[str, Any]:
        items = await self.amap_service.search_attractions(
            city=tool_input.city,
            mode=tool_input.mode,
            user_preferences=tool_input.user_preferences,
            limit=tool_input.limit,
        )
        return {"items": items}

    async def _run_scenic_route(self, tool_input: ScenicRouteToolInput) -> Dict[str, Any]:
        data = await self.amap_service.plan_scenic_route(
            city=tool_input.city,
            attractions=tool_input.attractions,
        )
        return {"data": data}

    async def _fallback_optional_dict(
        self,
        error: Exception,
        tool_input: BaseModel,
    ) -> Dict[str, Any]:
        logger.warning("Using empty dict fallback due to error: %s", error)
        return {"data": None}

    async def _fallback_list_output(
        self,
        error: Exception,
        tool_input: BaseModel,
    ) -> Dict[str, Any]:
        logger.warning("Using empty list fallback due to error: %s", error)
        return {"items": []}

    async def _enrich_attraction_durations_with_llm(
        self,
        *,
        destination: str,
        attractions_raw: List[Dict[str, Any]],
        constraint_set_obj: ConstraintSet,
    ) -> List[Dict[str, Any]]:
        """Ask LLM for realistic visit durations per POI, with fallback to local heuristics."""
        if not attractions_raw:
            return attractions_raw

        sample_items = attractions_raw[:20]
        poi_lines = []
        for idx, item in enumerate(sample_items, start=1):
            poi_lines.append(
                f"{idx}. {item.get('name', '未知')} | type={item.get('type', '')} | address={item.get('address', '')}"
            )

        groups = ",".join(constraint_set_obj.hard.traveler_groups or []) or "none"
        needs = ",".join(constraint_set_obj.hard.accessibility_needs or []) or "none"
        pace = constraint_set_obj.soft.pace_preference or "normal"

        prompt = (
            "你是旅行时间估算助手。请对给定景点输出现实游玩时长。"
            "优先参考公开旅游攻略和官方建议时长；若你当前无法联网检索，请明确按常见经验估算。"
            "\n\n输出要求：仅输出 JSON 对象，结构为"
            "{\"items\":[{\"name\":\"景点名\",\"visit_minutes\":120,\"reason\":\"简短理由\",\"source_mode\":\"web_or_experience\",\"confidence\":0.82}]}"
            "\nvisit_minutes 要为 45-480 的整数。长城相关景点最少 240 分钟。"
            "\nconfidence 为 0-1 之间浮点数。"
            "\n\n目的地：" + destination +
            "\n出行特征：traveler_groups=" + groups + ", accessibility_needs=" + needs + ", pace=" + pace +
            "\n景点列表：\n" + "\n".join(poi_lines)
        )

        try:
            response = (
                await self.tool_executor.execute(
                    "travel.chat_completion",
                    {
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.1,
                        "max_tokens": 2200,
                        "response_format": {"type": "json_object"},
                    },
                )
            ).text
            payload = self._extract_json_payload(response)
            duration_items = payload.get("items", []) if isinstance(payload, dict) else []
            if not isinstance(duration_items, list):
                return attractions_raw

            duration_map: Dict[str, Dict[str, Any]] = {}
            for row in duration_items:
                if not isinstance(row, dict):
                    continue
                name = str(row.get("name") or "").strip()
                minutes = row.get("visit_minutes")
                if not name:
                    continue
                try:
                    minutes_int = int(minutes)
                except Exception:
                    continue
                if minutes_int < 45 or minutes_int > 480:
                    continue
                if "长城" in name:
                    minutes_int = max(minutes_int, 240)
                confidence_raw = row.get("confidence")
                confidence: Optional[float] = None
                try:
                    if confidence_raw not in (None, "", []):
                        confidence = max(0.0, min(float(confidence_raw), 1.0))
                except Exception:
                    confidence = None
                duration_map[name] = {
                    "visit_minutes": minutes_int,
                    "reason": str(row.get("reason") or ""),
                    "source_mode": str(row.get("source_mode") or ""),
                    "confidence": confidence,
                }

            if not duration_map:
                return attractions_raw

            enriched: List[Dict[str, Any]] = []
            for item in attractions_raw:
                current = dict(item)
                name = str(current.get("name") or "").strip()
                selected: Optional[Dict[str, Any]] = None
                if name in duration_map:
                    selected = duration_map[name]
                else:
                    for key, value in duration_map.items():
                        if key and (key in name or name in key):
                            selected = value
                            break
                if selected:
                    current["estimated_visit_minutes"] = selected["visit_minutes"]
                    current["visit_duration_reason"] = selected["reason"]
                    current["visit_duration_source"] = selected["source_mode"]
                    if selected.get("confidence") is not None:
                        current["visit_duration_confidence"] = selected["confidence"]
                enriched.append(current)
            return enriched
        except Exception as exc:
            logger.warning("LLM 景点时长估算失败，使用规则估算: %s", exc)
            return attractions_raw

    @staticmethod
    def _extract_json_payload(text: str) -> Dict[str, Any]:
        raw = (text or "").strip()
        if not raw:
            return {}
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except Exception:
            pass
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            return {}
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    async def generate_plan(
        self,
        voice_input: Optional[str] = None,
        text_input: Optional[str] = None,
        destination: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        days: Optional[int] = None,  # 新增:旅游天数参数
        preferences: Optional[List[str]] = None,
        learning_mode: bool = False,
        plan_type: str = "auto",
        mode: str = UnifiedMode.STANDARD.value,
        user_context_snippet: Optional[str] = None,  # 用户个性化上下文
        user_context: Optional[Dict[str, Any]] = None,
        source_evidence: Optional[List[Dict[str, Any] | EvidenceItem]] = None,
        constraint_set: Optional[Dict[str, Any]] = None,
    ) -> Dict:
        """
        生成旅游规划

        Args:
            voice_input: 语音转文字输入
            text_input: 文本输入
            destination: 目的地
            start_date: 开始日期
            end_date: 结束日期
            days: 旅游天数(优先级最高)
            preferences: 偏好标签

        Returns:
            旅游规划结果
        """
        # 合并输入
        user_input = voice_input or text_input or ""
        normalized_mode = normalize_mode(mode)

        # 如果没有明确的目的地，从输入中提取
        if not destination and user_input:
            destination = await self._extract_destination(user_input)

        # 智能提取旅游天数
        if not days and user_input:
            days = self._extract_days_from_input(user_input)
            print(f"📅 从输入中提取天数: {days}天")
        
        # 如果还是没有天数，默认2天
        if not days:
            days = 2
            
        # 计算开始和结束日期
        if not start_date:
            today = date.today()
            # 默认从下周六开始
            days_until_saturday = (5 - today.weekday()) % 7
            if days_until_saturday == 0:
                days_until_saturday = 7  # 如果今天是周六,则从下周六开始
            start_date = today + timedelta(days=days_until_saturday)
            end_date = start_date + timedelta(days=days - 1)
        elif not end_date:
            # 如果只提供了开始日期,根据天数计算结束日期
            end_date = start_date + timedelta(days=days - 1)
        
        print(f"📅 规划日期: {start_date} 至 {end_date} (共{days}天)")
        constraint_set_obj = TravelConstraintBuilder.build(
            voice_input=voice_input,
            text_input=text_input,
            destination=destination,
            start_date=start_date,
            end_date=end_date,
            days=days,
            preferences=preferences,
            structured_constraints=constraint_set,
            user_context=user_context,
        )
        effective_preferences = self._build_effective_preferences(
            user_input=user_input,
            explicit_preferences=preferences,
            constraint_set=constraint_set_obj,
        )

        # Step 1: 并行获取城市信息和天气预报（Phase 1.1）
        city_info = None
        real_time_weather = None
        weather_forecast = None
        try:
            city_info_task = self.tool_executor.execute(
                "travel.city_info",
                {"city_name": destination},
            )
            forecast_task = self.tool_executor.execute(
                "travel.weather_forecast",
                {
                    "city_name": destination,
                    "start_date": start_date,
                    "end_date": end_date,
                },
            )
            city_info, weather_forecast = await asyncio.gather(
                city_info_task, forecast_task, return_exceptions=True
            )
            # 处理可能的异常
            if isinstance(city_info, Exception):
                print(f"获取城市信息失败: {city_info}")
                city_info = None
            else:
                city_info = city_info.data
            if isinstance(weather_forecast, Exception):
                print(f"天气查询失败: {weather_forecast}")
                weather_forecast = None
            else:
                weather_forecast = weather_forecast.data
        except Exception as e:
            print(f"获取城市信息和天气预报失败: {e}")
        
        # 利用已获取的 adcode 获取实时天气（Phase 2.2: 避免重复调用 get_city_info）
        try:
            adcode = city_info["adcode"] if city_info else None
            weather_data = (
                await self.tool_executor.execute(
                    "travel.real_time_weather",
                    {"city": destination, "adcode": adcode},
                )
            ).data
            if weather_data:
                real_time_weather = RealTimeWeather(**weather_data)
        except Exception as e:
            print(f"获取实时天气失败: {e}")
        
        # Step 3: 根据景点推荐模式搜索景点信息
        attractions_raw = []
        try:
            # 使用高德地图服务搜索景点（支持模式选择）
            attractions_raw = (
                await self.tool_executor.execute(
                    "travel.attraction_search",
                    {
                        "city": destination,
                        "mode": normalized_mode.value,
                        "user_preferences": effective_preferences,
                        "limit": 15,
                    },
                )
            ).items
            print(f"📍 高德API搜索到 {len(attractions_raw)} 个景点:")
            for i, attr in enumerate(attractions_raw[:5], 1):  # 只打印前5个
                print(f"  {i}. {attr.get('name', '未知')} - {attr.get('address', '')}")
        except Exception as e:
            print(f"高德地图搜索景点失败: {e}")
            # 返回空列表，由后续流程处理
            attractions_raw = []

        # 回退检索：若推荐结果不足以覆盖用户天数，按必去点和通用关键词补齐。
        requested_days = max((end_date - start_date).days + 1, 1)
        min_attractions_target = max(6, requested_days * 3)
        if len(attractions_raw) < min_attractions_target:
            fallback_keywords: List[str] = []
            for poi in (constraint_set_obj.hard.must_visit_pois or [])[:3]:
                cleaned = str(poi).strip()
                if cleaned and cleaned not in fallback_keywords:
                    fallback_keywords.append(cleaned)
            fallback_keywords.extend(["热门景点", "旅游景点", "地标", "博物馆", "公园", "历史古迹"])

            for keyword in fallback_keywords:
                try:
                    fallback_items = await self.amap_service.search_pois(
                        city=destination,
                        keywords=keyword,
                        poi_type="风景名胜;旅游景点",
                        limit=8,
                    )
                    if fallback_items:
                        attractions_raw.extend(fallback_items)
                except Exception as exc:
                    print(f"景点回退检索失败({keyword}): {exc}")

                if len(attractions_raw) >= min_attractions_target:
                    break

            if attractions_raw:
                # 基于 POI id + 名称去重
                deduped: List[Dict[str, Any]] = []
                seen = set()
                for item in attractions_raw:
                    key = (item.get("id"), item.get("name"))
                    if key in seen:
                        continue
                    seen.add(key)
                    deduped.append(item)
                attractions_raw = deduped[:max(15, min_attractions_target)]
                print(f"📍 回退检索补齐后景点数: {len(attractions_raw)} (目标至少 {min_attractions_target})")
        attractions_raw = self.ticketing_service.enrich_pois(attractions_raw)
        attractions_raw = await self._enrich_attraction_durations_with_llm(
            destination=destination,
            attractions_raw=attractions_raw,
            constraint_set_obj=constraint_set_obj,
        )

        # Step 4: 候选 POI -> 日程草案 -> 评分排序
        rain_probability = weather_forecast["overall_rain_probability"] if weather_forecast else 20
        should_generate_dual = plan_type == "both" or (plan_type == "auto" and rain_probability >= 40)
        mode_policy = ModePolicyService.get_policy(mode=normalized_mode, domain="travel")
        weather_context = WeatherContextService.build(
            weather_forecast=weather_forecast,
            real_time_weather=real_time_weather.model_dump(mode="json") if real_time_weather else None,
        )

        poi_pool = self.itinerary_generator.build_poi_pool(
            attractions_raw=attractions_raw,
            constraint_set=constraint_set_obj,
        )
        candidate_plans = self.itinerary_generator.generate_candidates(
            destination=destination,
            start_date=start_date,
            end_date=end_date,
            constraint_set=constraint_set_obj,
            poi_pool=poi_pool,
            weather_forecast=weather_forecast,
            include_weather_alternate=True,
            weather_context=weather_context,
            mode=normalized_mode.value,
        )
        ranked_candidates = self.itinerary_scorer.score_candidates(
            candidates=candidate_plans,
            constraint_set=constraint_set_obj,
            weather_forecast=weather_forecast,
            weather_context=weather_context,
            mode=normalized_mode.value,
        )
        best_entry = self._pick_best_candidate(
            ranked_candidates=ranked_candidates,
            plan_type=plan_type,
            rain_probability=rain_probability,
        )
        secondary_entry = self._pick_secondary_candidate(
            ranked_candidates=ranked_candidates,
            best_entry=best_entry,
        )
        alternate_entry = self._pick_alternate_weather_candidate(
            ranked_candidates=ranked_candidates,
            best_entry=best_entry,
        )

        best_candidate = best_entry["candidate"] if best_entry else None
        secondary_candidate = secondary_entry["candidate"] if secondary_entry else None
        alternate_candidate = alternate_entry["candidate"] if alternate_entry else None

        itinerary = best_candidate.itinerary if best_candidate else self._mock_itinerary(destination, start_date, end_date)
        current_plan_type = best_candidate.weather_mode if best_candidate else "sunny"
        sunny_plan = self._extract_weather_variant_plan(candidate_plans, "sunny")
        rainy_plan = self._extract_weather_variant_plan(candidate_plans, "rainy")

        # Step 5: 提取景点信息并规划路线
        attractions_list = []
        route_info = None
        
        try:
            # 从行程中提取景点信息
            attractions_list = self._extract_attractions_from_itinerary(
                itinerary, 
                attractions_raw
            )
            if not attractions_list and attractions_raw:
                attractions_list = self._build_attractions_from_raw(attractions_raw)
            self.ticketing_service.apply_to_itinerary(itinerary, attractions_raw)
            self.ticketing_service.apply_to_attractions(attractions_list, attractions_raw)
            
            # 规划景点游览路线（只有当有多个景点时才规划）
            if len(attractions_list) >= 2:
                route_data = (
                    await self.tool_executor.execute(
                        "travel.scenic_route",
                        {
                            "city": destination,
                            "attractions": [
                                {
                                    "name": attr.name,
                                    "location": {
                                        "longitude": attr.location.longitude,
                                        "latitude": attr.location.latitude,
                                    },
                                }
                                for attr in attractions_list
                                if attr.location.longitude != 0 and attr.location.latitude != 0
                            ],
                        },
                    )
                ).data
                
                if route_data:
                    route_info = RouteInfo(**route_data)
        except Exception as e:
            print(f"路线规划失败: {e}")
            import traceback
            traceback.print_exc()
        
        # Step 6: 生成地图配置
        map_config = None
        try:
            # 只有当有城市信息或有效景点时才生成地图配置
            if city_info or attractions_list:
                center = None
                if city_info:
                    center = Location(
                        longitude=city_info["center"]["longitude"],
                        latitude=city_info["center"]["latitude"]
                    )
                elif attractions_list:
                    # 使用第一个有效景点作为中心
                    valid_attractions = [a for a in attractions_list if a.location.longitude != 0]
                    if valid_attractions:
                        center = valid_attractions[0].location
                
                if center:
                    map_config = MapConfig(
                        center=center,
                        zoom=12,
                        markers=attractions_list,
                        route=route_info,
                        weather=real_time_weather
                    )
        except Exception as e:
            print(f"生成地图配置失败: {e}")
            import traceback
            traceback.print_exc()
        
        # Step 7: 生成时间轴数据
        timeline = None
        try:
            timeline = self._generate_timeline(itinerary, attractions_list)
        except Exception as e:
            print(f"生成时间轴失败: {e}")
            import traceback
            traceback.print_exc()

        # Step 7.5: 跨域联动，补住宿区与餐厅插点
        linkage_result = await self.cross_domain_linkage_service.build(
            destination=destination,
            itinerary=itinerary,
            constraint_set=constraint_set_obj,
            user_context=user_context,
            weather_context=weather_context,
        )
        if itinerary:
            try:
                timeline = self._generate_timeline(itinerary, attractions_list)
            except Exception:
                pass
        
        # Step 8: 生成天气摘要
        weather_summary = weather_forecast["recommendation"] if weather_forecast else f"{destination}周末天气：晴转多云，气温15-25℃，适合出游"
        best_plan_summary = self._serialize_candidate_entry(best_entry, status="selected")
        secondary_plan_summary = self._serialize_candidate_entry(secondary_entry, status="runner_up")
        rejected_plan_summaries = [
            self._serialize_candidate_entry(item, status="rejected")
            for item in ranked_candidates.get("rejected", [])
        ]
        primary_plan_payload = [day.model_dump() for day in itinerary]
        alternate_weather_payload = (
            [day.model_dump() for day in alternate_candidate.itinerary]
            if alternate_candidate
            else None
        )
        replan_result = self.replan_service.build_weather_replan(
            primary_plan=primary_plan_payload,
            alternate_weather_plan=alternate_weather_payload,
            weather_forecast=weather_forecast,
            real_time_weather=real_time_weather.model_dump() if real_time_weather else None,
        )

        # Step 9: 生成学习模式洞察（如果启用）
        learning_details = None
        if learning_mode:
            learning_details = await self._generate_learning_insights(
                user_input=user_input,
                destination=destination,
                preferences=effective_preferences,
                itinerary=itinerary,
            )

        validation_result = PlanningValidator.validate_travel_plan(
            itinerary=itinerary,
            weather_forecast=weather_forecast,
            route=route_info,
            current_plan_type=current_plan_type,
            constraint_set=constraint_set_obj.model_dump(mode="json"),
            daily_estimated_costs=best_candidate.daily_estimated_costs if best_candidate else [],
            route_distance_hint_km=best_candidate.route_distance_hint_km if best_candidate else 0,
        )
        travel_generation = await self.gier_pipeline.run(
            domain="travel",
            scene="travel_final_plan",
            instruction="修订最终旅行方案摘要，使其更诚实、更有用，并主动暴露需确认点与切换条件。",
            seed_text=self._build_travel_display_summary(
                destination=destination,
                best_candidate=best_candidate,
                weather_summary=weather_summary,
                validation_result=validation_result,
                current_plan_type=current_plan_type,
            ),
            structured_context={
                "headline": f"{destination}{'雨天' if current_plan_type == 'rainy' else ''}周末游",
                "summary": weather_summary,
                "best_plan": best_plan_summary,
                "secondary_plan": secondary_plan_summary,
                "failed_checks": validation_result.get("failed_checks", []),
                "weather_switch_conditions": replan_result.get("switch_conditions", []),
                "constraint_set": constraint_set_obj.model_dump(mode="json"),
                "weather_context": weather_context.model_dump(mode="json"),
                "cross_domain_linkage": linkage_result,
                "needs_confirmation_items": [
                    "关键景点开放时间和预约要求",
                    "实时天气是否达到切换阈值",
                ],
            },
        )
        weather_summary = travel_generation.final_text

        try:
            itinerary_as_dicts = [day.model_dump() if hasattr(day, 'model_dump') else day for day in itinerary]
            
            sorted_itinerary_dicts = self._sort_itinerary_activities(itinerary_as_dicts)
            
            itinerary = [DayItinerary(**d) for d in sorted_itinerary_dicts]
            
            logging.info("✅ 已成功对行程活动进行时间排序")
        except Exception as e:
            logging.error(f"❌ 行程排序失败: {str(e)}")

        reasoning = self._build_reasoning_payload(
            mode=normalized_mode,
            learning_mode=learning_mode,
            summary=weather_summary,
            learning_details=learning_details,
            destination=destination,
            preferences=effective_preferences,
            itinerary=itinerary,
            route_info=route_info,
            user_context=user_context,
            weather_forecast=weather_forecast,
            current_plan_type=current_plan_type,
            validation_result=validation_result,
            constraint_set=constraint_set_obj,
            best_plan=best_plan_summary,
            secondary_plan=secondary_plan_summary,
            generation_trace=travel_generation.model_dump(mode="json"),
        )
        planning = self._build_planning_payload(
            mode=normalized_mode,
            title=f"{destination}{'雨天' if current_plan_type == 'rainy' else ''}周末游",
            destination=destination,
            itinerary=itinerary,
            attractions=attractions_list,
            timeline=timeline or [],
            weather_summary=weather_summary,
            weather_forecast=weather_forecast,
            map_config=map_config,
            route=route_info,
            real_time_weather=real_time_weather,
            current_plan_type=current_plan_type,
            has_dual_plan=should_generate_dual,
            sunny_plan=sunny_plan,
            rainy_plan=rainy_plan,
            validation_result=validation_result,
            source_evidence=source_evidence,
            user_context=user_context,
            constraint_set=constraint_set_obj,
            best_plan=best_plan_summary,
            secondary_plan=secondary_plan_summary,
            rejected_plans=rejected_plan_summaries,
            replan_result=replan_result,
            generation_trace=travel_generation.model_dump(mode="json"),
        )
        learning_insights = self._to_legacy_learning_insights(reasoning) if learning_mode else None

        result = {
            "success": True,
            "protocol_version": "v1",
            "mode": normalized_mode.value,
            "planning": planning,
            "reasoning": reasoning,
            "title": f"{destination}{'雨天' if current_plan_type == 'rainy' else ''}周末游",
            "destination": destination,
            "itinerary": itinerary,
            "itinerary_json": json.dumps([day.model_dump() for day in itinerary], ensure_ascii=False),
            "weather_summary": weather_summary,
            "weather_json": json.dumps(
                {
                    "summary": weather_summary,
                    "forecast": weather_forecast,
                    "replan": replan_result,
                },
                ensure_ascii=False,
            ),
            "route_summary": (
                f"总行程约{route_info.total_distance / 1000:.1f}公里，预计{route_info.total_duration / 3600:.1f}小时"
                if route_info and route_info.total_distance > 0
                else f"从当前位置到{destination}，预计行程2小时"
            ),
            "route_json": json.dumps(route_info.model_dump() if route_info else {"summary": "预计2小时"}, ensure_ascii=False),
            "cost_estimate": self._format_cost_estimate(best_candidate, constraint_set_obj),
            "tips": [
                "建议提前预订景点门票",
                "携带防晒用品" if current_plan_type == "sunny" else "准备雨具和雨衣",
                "注意交通高峰期"
            ],
            "tickets_json": json.dumps(
                {
                    "resources": [
                        {
                            "name": item.get("name"),
                            "ticketing": item.get("ticketing"),
                        }
                        for item in attractions_raw
                        if item.get("ticketing")
                    ]
                },
                ensure_ascii=False,
            ),
            
            # 天气相关
            "weather_forecast": weather_forecast,
            "has_dual_plan": should_generate_dual,
            "current_plan_type": current_plan_type,
            
            # 新增地图相关
            "map_config": map_config.dict() if map_config else None,
            "attractions": [attr.dict() for attr in attractions_list] if attractions_list else None,
            "route": route_info.dict() if route_info else None,
            "real_time_weather": real_time_weather.dict() if real_time_weather else None,
            
            # 新增时间轴
            "timeline": timeline,
            "is_learning_mode": learning_mode,
            "constraint_set": constraint_set_obj.model_dump(mode="json"),
            "best_plan": best_plan_summary,
            "secondary_plan": secondary_plan_summary,
            "rejected_plans": rejected_plan_summaries,
            "primary_plan": itinerary,
            "alternate_weather_plan": alternate_candidate.itinerary if alternate_candidate else None,
            "switch_conditions": replan_result["switch_conditions"],
            "weather_impacted_items": replan_result["weather_impacted_items"],
            "generation_pipeline": travel_generation.model_dump(mode="json"),
            "recommended_area_to_stay": linkage_result.get("recommended_area_to_stay"),
            "meal_spot_insertions": linkage_result.get("meal_spot_insertions", []),
            "travel_dining_balance_notes": linkage_result.get("travel_dining_balance_notes", []),
            "mode_policy": mode_policy,
            "weather_context": weather_context.model_dump(mode="json"),
        }
        
        if should_generate_dual:
            result["sunny_plan"] = sunny_plan
            result["rainy_plan"] = rainy_plan
        
        if learning_insights:
            result["learning_insights"] = learning_insights
        
        return result

    def _pick_best_candidate(
        self,
        *,
        ranked_candidates: Dict[str, Any],
        plan_type: str,
        rain_probability: int,
    ) -> Optional[Dict[str, Any]]:
        ranked = ranked_candidates.get("all", [])
        if not ranked:
            return None
        if plan_type == "rainy" or (plan_type == "auto" and rain_probability > 60):
            preferred = [item for item in ranked if item["candidate"].weather_mode == "rainy"]
            if preferred:
                return preferred[0]
        if plan_type == "sunny":
            preferred = [item for item in ranked if item["candidate"].weather_mode == "sunny"]
            if preferred:
                return preferred[0]
        return ranked[0]

    def _pick_secondary_candidate(
        self,
        *,
        ranked_candidates: Dict[str, Any],
        best_entry: Optional[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        best_id = (best_entry or {}).get("candidate").candidate_id if best_entry else None
        for item in ranked_candidates.get("accepted", []):
            if item["candidate"].candidate_id != best_id:
                return item
        return None

    def _pick_alternate_weather_candidate(
        self,
        *,
        ranked_candidates: Dict[str, Any],
        best_entry: Optional[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        if not best_entry:
            return None
        current_weather_mode = best_entry["candidate"].weather_mode
        for item in ranked_candidates.get("all", []):
            if item["candidate"].weather_mode != current_weather_mode:
                return item
        return None

    @staticmethod
    def _extract_weather_variant_plan(
        candidates: List[TravelPlanCandidate],
        weather_mode: str,
    ) -> Optional[List[DayItinerary]]:
        for candidate in candidates:
            if candidate.weather_mode == weather_mode:
                return candidate.itinerary
        return None

    @staticmethod
    def _serialize_candidate_entry(
        entry: Optional[Dict[str, Any]],
        *,
        status: str,
    ) -> Optional[Dict[str, Any]]:
        if not entry:
            return None
        candidate = entry["candidate"]
        return {
            "candidate_id": candidate.candidate_id,
            "label": candidate.label,
            "strategy": candidate.strategy,
            "weather_mode": candidate.weather_mode,
            "total_score": entry["total_score"],
            "status": status,
            "dimension_scores": entry["dimension_scores"],
            "reasons": entry["reasons"],
            "itinerary": [day.model_dump() for day in candidate.itinerary],
            "total_estimated_cost": candidate.total_estimated_cost,
            "route_distance_hint_km": candidate.route_distance_hint_km,
        }

    @staticmethod
    def _format_cost_estimate(
        best_candidate: Optional[TravelPlanCandidate],
        constraint_set: ConstraintSet,
    ) -> str:
        if not best_candidate:
            return "预计花费待确认"
        if constraint_set.hard.daily_budget_limit is not None:
            return (
                f"预计日均花费 {sum(best_candidate.daily_estimated_costs) / max(len(best_candidate.daily_estimated_costs), 1):.0f} 元，"
                f"预算上限 {constraint_set.hard.daily_budget_limit:.0f} 元/天"
            )
        return f"预计总花费 {best_candidate.total_estimated_cost:.0f} 元"

    @staticmethod
    def _build_travel_display_summary(
        *,
        destination: str,
        best_candidate: Optional[TravelPlanCandidate],
        weather_summary: str,
        validation_result: Dict[str, Any],
        current_plan_type: str,
    ) -> str:
        parts = [
            f"{destination}当前优先展示{('雨天' if current_plan_type == 'rainy' else '常规')}方案。",
            weather_summary,
        ]
        if best_candidate:
            parts.append(
                f"候选中最终采用的是{best_candidate.label}，预估总花费约 {best_candidate.total_estimated_cost:.0f} 元。"
            )
        if validation_result.get("failed_checks"):
            parts.append(f"当前仍需注意：{'、'.join(validation_result['failed_checks'])}。")
        return "".join(parts)

    def _extract_days_from_input(self, user_input: str) -> int:
        """
        从用户输入中智能提取旅游天数
        
        Examples:
            "去北京玩3天" -> 3
            "五日游" -> 5
            "周末两天" -> 2
            "一周" -> 7
        """
        import re
        
        # 移除空格
        text = user_input.replace(" ", "")
        
        # 匹配模式: 数字+天
        patterns = [
            r'(\d+)[天日]',  # 3天, 5日
            r'([一二三四五六七八九十]+)[天日]',  # 三天, 五日
            r'(\d+)day',  # 3day
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                day_str = match.group(1)
                # 转换中文数字
                chinese_nums = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, 
                              '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
                if day_str in chinese_nums:
                    return chinese_nums[day_str]
                try:
                    return int(day_str)
                except ValueError:
                    pass
        
        # 特殊关键词匹配
        if '周末' in text or '两天' in text:
            return 2
        if '三日游' in text or '3日游' in text:
            return 3
        if '四日游' in text or '4日游' in text:
            return 4
        if '五日游' in text or '5日游' in text:
            return 5
        if '一周' in text or '七天' in text:
            return 7
        
        # 默认返回2天
        return 2
    
    async def _extract_destination(self, user_input: str) -> str:
        """
从用户输入中提取目的地
"""
        text = (user_input or "").strip()
        if text:
            rule_patterns = [
                r"(?:去|到|前往|想去|计划去|飞往)([\u4e00-\u9fa5A-Za-z]{2,12})(?:旅游|旅行|出差|玩|游)?",
                r"([\u4e00-\u9fa5]{2,10})(?:市|州|县|区)",
            ]
            for pattern in rule_patterns:
                match = re.search(pattern, text)
                if match:
                    candidate = re.sub(r"(旅游|旅行|出差|玩|游)$", "", match.group(1)).strip()
                    if candidate:
                        return candidate

        messages = [
            {
                "role": "user",
                "content": f"从以下文字中提取旅游目的地城市名称，只返回城市名：\n\n{user_input}"
            }
        ]
        try:
            result = await self.tool_executor.execute(
                "travel.chat_completion",
                {
                    "messages": messages,
                    "temperature": 0.3,
                    "max_tokens": 50,
                },
            )
            raw = (result.text or "").strip()
            cleaned = re.sub(r"[\r\n\t\"'`]+", "", raw).strip()
            cleaned = re.sub(r"(旅游|旅行|出差|玩|游)$", "", cleaned).strip()
            if re.fullmatch(r"[\u4e00-\u9fa5A-Za-z]{2,12}", cleaned):
                return cleaned
            city_match = re.search(r"([\u4e00-\u9fa5]{2,10})", cleaned)
            if city_match:
                return city_match.group(1)
            return "苏州"
        except Exception:
            return "苏州"  # 默认值

    async def _generate_itinerary(
        self,
        destination: str,
        start_date: date,
        end_date: date,
        preferences: Optional[List[str]],
        user_input: str,
        attractions: List[Dict],
        weather_type: str = "sunny",
        weather_forecast: Optional[Dict] = None,
        user_context_snippet: Optional[str] = None,
    ) -> List[DayItinerary]:
        """
生成详细行程
"""
        days = (end_date - start_date).days + 1

        attractions_text = "\n".join([
            f"- {attr.get('title', 'unknown')}: {attr.get('content', '')[:100]}"
            for attr in attractions[:5]
        ]) if attractions else "请根据常识推荐"

        # 生成天气约束提示
        weather_constraint = self._generate_weather_constraint(weather_type, weather_forecast)

        # 用户个性化上下文
        context_block = ""
        if user_context_snippet:
            context_block = f"\n{user_context_snippet}\n"

        prompt = f"""
请为用户生成 {destination} 的 {days} 天旅游行程规划。
{context_block}
用户需求：{user_input}
偏好：{', '.join(preferences) if preferences else '常规游览'}
景点参考：
{attractions_text}

{weather_constraint}

【重要原则】：
1. 用户的想法和偏好是第一优先级，必须充分尊重
2. 天气因素是第二优先级，需要合理考虑并给出建议
3. 我们的默认建议是第三优先级，作为补充参考

如果用户明确表达想去某个地方或做某事，即使天气不太适合，也应该：
- 优先安排用户想要的活动
- 同时给出天气相关的实用建议和注意事项
- 提供应对措施（如带雨具、调整时间等）
- 温和地建议备选方案，但不强制改变用户计划

请生成详细的日程安排，包括：
- 每天的活动时间、地点、描述
- 考虑合理的游览时间和休息
- 提供实用建议

请以 JSON 格式返回，格式如下：
{{
    "days": [
        {{
            "date": "{start_date}",
            "day_title": "第一天：...",
            "activities": [
                {{
                    "time": "09:00",
                    "title": "活动名称",
                    "description": "活动描述",
                    "location": "地点",
                    "duration": "2小时"
                }}
            ]
        }}
    ]
}}
"""

        messages = [{"role": "user", "content": prompt}]
        response = (
            await self.tool_executor.execute(
                "travel.chat_completion",
                {
                    "messages": messages,
                    "temperature": 0.7,
                    "max_tokens": 2000,
                },
            )
        ).text

        # 解析 JSON（增强异常处理）
        import re
        try:
            # 尝试使用非贪婪匹配提取JSON
            json_match = re.search(r'\{.*?\}(?=\s*$|\s*\n\s*```)', response, re.DOTALL)
            if not json_match:
                # 如果非贪婪失败，尝试贪婪匹配
                json_match = re.search(r'\{.*\}', response, re.DOTALL)
            
            if json_match:
                try:
                    data = json.loads(json_match.group())
                    itinerary = []
                    
                    for day_data in data.get("days", []):
                        try:
                            activities = [
                                ActivityItem(**act) for act in day_data.get("activities", [])
                            ]
                            itinerary.append(DayItinerary(
                                date=day_data.get("date", str(start_date)),
                                day_title=day_data.get("day_title", f"第{len(itinerary) + 1}天"),
                                activities=activities,
                                weather="晴"
                            ))
                        except Exception as e:
                            print(f"解析单日行程失败: {e}")
                            continue
                    
                    if itinerary:
                        return itinerary
                    
                except json.JSONDecodeError as e:
                    print(f"JSON解析失败: {e}, 原文: {json_match.group()[:200]}")
        
        except Exception as e:
            print(f"正则匹配失败: {e}")
        
        # 解析失败，返回模拟数据
        print(f"使用模拟数据，AI响应: {response[:200]}")
        return self._mock_itinerary(destination, start_date, end_date)

    def _generate_weather_constraint(self, weather_type: str, weather_forecast: Optional[Dict]) -> str:
        """生成天气约束提示"""
        if not weather_forecast:
            return "天气条件：请根据常规天气情况规划。"
        
        rain_prob = weather_forecast.get("overall_rain_probability", 20)
        forecast_days = weather_forecast.get("forecast_days", [])
        
        if weather_type == "rainy":
            weather_info = "\n".join([
                f"- {day['date']}: {day['weather_type']}，降雨概率{day['rain_probability']}%"
                for day in forecast_days
            ])
            
            return f"""
【天气条件】（降雨概率：{rain_prob}%）
{weather_info}

【天气建议】（作为参考，不强制执行）：
由于有较大降雨概率，建议：
- 优先推荐室内景点（博物馆、美术馆、购物中心、特色书店等）
- 选择交通便利、有遮蔽的场所
- 如果用户想去户外景点，安排时要考虑：
  · 提醒携带雨具
  · 选择有避雨设施的景点
  · 预留灵活调整时间
  · 提供室内备选方案
- 推荐适合雨天的特色体验（温泉、茶馆、手工体验等）
- 适当增加室内休息和用餐时间

注意：用户的意愿最重要，如果用户坚持户外活动，应给出实用的应对建议而非阻止。
"""
        else:  # sunny
            weather_info = "\n".join([
                f"- {day['date']}: {day['weather_type']}，温度{day['temperature_range']}"
                for day in forecast_days
            ])
            
            return f"""
【天气条件】（降雨概率：{rain_prob}%）
{weather_info}

【天气建议】（作为参考，不强制执行）：
天气适合户外活动，建议：
- 优先安排户外景点（公园、山水、古镇、风景区等）
- 可安排徒步、拍照、野餐等活动
- 考虑防晒和补水需求
- 午间气温较高时可安排室内活动或休息
- 如遇小概率降雨，提供备选方案

注意：仍需尊重用户想要的室内活动偏好，不要强制安排户外。
"""

    def _mock_itinerary(self, destination: str, start_date: date, end_date: date) -> List[DayItinerary]:
        """
模拟行程数据
"""
        return [
            DayItinerary(
                date=str(start_date),
                day_title=f"第一天：{destination}古城探索",
                activities=[
                    ActivityItem(
                        time="09:00",
                        title="拙政园",
                        description="游览江南四大名园之一",
                        location=f"{destination}拙政园",
                        duration="2小时",
                        ticket_link="https://example.com/ticket"
                    ),
                    ActivityItem(
                        time="12:00",
                        title="午餐：观前街美食",
                        description="品尝当地特色小吃",
                        location="观前街",
                        duration="1.5小时"
                    ),
                    ActivityItem(
                        time="14:00",
                        title="苏州博物馆",
                        description="了解苏州历史文化",
                        location="苏州博物馆",
                        duration="2小时"
                    ),
                    ActivityItem(
                        time="17:00",
                        title="平江路古街",
                        description="漫步古街，感受水乡风情",
                        location="平江路",
                        duration="2小时"
                    ),
                ],
                weather="晴 15-25℃"
            ),
            DayItinerary(
                date=str(end_date) if end_date else str(start_date + timedelta(days=1)),
                day_title=f"第二天：{destination}园林之旅",
                activities=[
                    ActivityItem(
                        time="09:00",
                        title="虎丘",
                        description="游览苏州地标景点",
                        location="虎丘山",
                        duration="2.5小时"
                    ),
                    ActivityItem(
                        time="12:00",
                        title="午餐：山塘街",
                        description="在古街品尝美食",
                        location="山塘街",
                        duration="1.5小时"
                    ),
                    ActivityItem(
                        time="14:00",
                        title="留园",
                        description="欣赏园林艺术",
                        location="留园",
                        duration="2小时"
                    ),
                    ActivityItem(
                        time="17:00",
                        title="返程",
                        description="结束愉快的旅程",
                        duration="2小时"
                    ),
                ],
                weather="多云 16-24℃"
            )
        ]

    async def _generate_learning_insights(
        self,
        user_input: str,
        destination: str,
        preferences: Optional[List[str]],
        itinerary: List[DayItinerary],
    ) -> Dict:
        """生成学习模式洞察（AI增强版）"""
        # 1. 分析并匹配决策标签（规则匹配，免费）
        decision_tags = self._analyze_decision_tags(user_input, preferences, itinerary)
        
        # Phase 1.4: 并行执行三个 AI 增强步骤（彼此独立）
        reasoning_steps, key_factors, alternatives = await asyncio.gather(
            self._generate_reasoning_steps(
                destination=destination,
                preferences=preferences, 
                decision_tags=decision_tags,
                user_input=user_input,
                itinerary=itinerary
            ),
            self._extract_key_factors_ai(
                user_input=user_input,
                destination=destination,
                preferences=preferences, 
                decision_tags=decision_tags,
                itinerary=itinerary
            ),
            self._generate_alternatives_ai(
                user_input=user_input,
                decision_tags=decision_tags, 
                destination=destination,
                itinerary=itinerary
            )
        )
        
        return {
            "decision_tags": decision_tags,
            "reasoning_steps": reasoning_steps,
            "key_factors": key_factors,
            "alternatives": alternatives,
        }

    def _analyze_decision_tags(
        self,
        user_input: str,
        preferences: Optional[List[str]],
        itinerary: List[DayItinerary]
    ) -> List[str]:
        """分析并匹配决策标签（基于关键词规则）"""
        tags = []
        
        # 关键词映射
        keywords_map = {
            "family_friendly": ["亲子", "孩子", "儿童", "小朋友", "宝宝", "小孩"],
            "low_intensity": ["不累", "轻松", "休闲", "慢节奏", "老人", "不要太累"],
            "food_focused": ["美食", "吃", "小吃", "餐厅", "特色菜", "美食家"],
            "culture_rich": ["历史", "文化", "博物馆", "古迹", "传统", "人文"],
            "nature_oriented": ["自然", "山", "湖", "公园", "风景", "户外"],
            "photo_spot": ["拍照", "打卡", "网红", "ins", "照片"],
            "budget_friendly": ["省钱", "便宜", "经济", "实惠", "穷游"],
            "time_efficient": ["时间紧", "快速", "高效", "一日游"],
            "elderly_friendly": ["老人", "父母", "长辈", "爷爷", "奶奶"],
        }
        
        # 合并输入文本
        input_text = (user_input or "") + " " + " ".join(preferences or [])
        input_lower = input_text.lower()
        
        # 匹配标签
        for tag, keywords in keywords_map.items():
            if any(kw in input_lower for kw in keywords):
                tags.append(tag)
        
        # 默认添加天气规避标签
        if "weather_aware" not in tags:
            tags.append("weather_aware")
        
        # 限制最多5个标签
        return tags[:5]

    async def _generate_reasoning_steps(
        self,
        destination: str,
        preferences: Optional[List[str]],
        decision_tags: List[str],
        user_input: str,
        itinerary: List[DayItinerary]
    ) -> List[str]:
        """生成推理步骤（AI增强版）"""
        steps = [
            f"📍 确定目的地：{destination}",
            f"👥 识别用户需求：{'、'.join(preferences) if preferences else '常规游览'}",
        ]
        
        # 提取行程摘要（用于AI分析）
        itinerary_summary = self._extract_itinerary_summary(itinerary)
        
        # 使用AI生成个性化的推理解释
        try:
            ai_explanation = await self._ai_generate_reasoning(
                user_input=user_input,
                destination=destination,
                preferences=preferences,
                decision_tags=decision_tags,
                itinerary_summary=itinerary_summary
            )
            
            if ai_explanation:
                # 将AI生成的推理步骤添加进来
                steps.extend(ai_explanation)
        except Exception as e:
            print(f"AI推理生成失败，使用备用模板: {e}")
            # 失败时使用固定模板作为备用
            steps.extend(self._generate_fallback_steps(decision_tags))
        
        steps.append("✅ 生成完整行程，包含时间、地点、活动细节")
        
        return steps
    
    def _extract_itinerary_summary(self, itinerary: List[DayItinerary]) -> str:
        """提取行程摘要"""
        summary_parts = []
        for day in itinerary:
            activities = [act.title for act in day.activities[:3]]  # 只取前3个
            summary_parts.append(f"{day.day_title}：{', '.join(activities)}")
        return "；".join(summary_parts)
    
    async def _ai_generate_reasoning(
        self,
        user_input: str,
        destination: str,
        preferences: Optional[List[str]],
        decision_tags: List[str],
        itinerary_summary: str
    ) -> List[str]:
        """使用AI生成个性化推理步骤"""
        # 标签说明（用于AI理解）
        tag_descriptions = {
            "family_friendly": "亲子友好",
            "low_intensity": "低强度/轻松",
            "weather_aware": "天气规避",
            "food_focused": "美食导向",
            "culture_rich": "文化深度",
            "nature_oriented": "自然风光",
            "photo_spot": "打卡拍照",
            "budget_friendly": "经济实惠",
            "time_efficient": "时间高效",
            "elderly_friendly": "长辈友好",
        }
        
        tags_str = "、".join([tag_descriptions.get(tag, tag) for tag in decision_tags])
        
        prompt = f"""你是一个旅游规划专家。请根据以下信息，用简洁的语言解释规划思路（3-5条，每条1-2句话）。

用户需求：{user_input}
目的地：{destination}
考虑因素：{tags_str}
生成的行程：{itinerary_summary}

要求：
1. 针对具体情况，不要泛泛而谈
2. 解释为什么这样安排（如时间、景点选择等）
3. 体现对用户需求的理解
4. 每条以emoji开头（如🎯、🚶、⛈️、🍜等）
5. 总共100字以内

格式示例：
🎯 考虑到5岁孩子的注意力特点，选择了互动性强的拙政园，时间控制在2小时
🚶 安排了午休时间，避免连续游览造成疲劳"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = (
                await self.tool_executor.execute(
                    "travel.chat_completion",
                    {
                        "messages": messages,
                        "temperature": 0.7,
                        "max_tokens": 200,
                    },
                )
            ).text
            
            # 解析AI返回的步骤（按行分割）
            steps = [line.strip() for line in response.strip().split('\n') if line.strip()]
            return steps[:5]  # 最多5条
            
        except Exception as e:
            print(f"AI调用失败: {e}")
            return []
    
    def _generate_fallback_steps(self, decision_tags: List[str]) -> List[str]:
        """生成备用推理步骤（当AI失败时使用）"""
        tag_steps = {
            "family_friendly": "🎯 优先筛选亲子友好景点（互动性、安全性、休息设施）",
            "low_intensity": "🚶 调整游览强度，预留充足休息时间",
            "weather_aware": "⛈️ 分析天气预报，室内外活动合理搭配",
            "food_focused": "🍜 规划美食路线，推荐特色餐厅和当地小吃",
            "culture_rich": "🏛️ 深度游览历史文化景点",
            "budget_friendly": "💰 优先推荐性价比高的景点",
        }
        
        steps = []
        for tag in decision_tags:
            if tag in tag_steps:
                steps.append(tag_steps[tag])
        
        return steps[:4]

    async def _extract_key_factors_ai(
        self,
        user_input: str,
        destination: str,
        preferences: Optional[List[str]],
        decision_tags: List[str],
        itinerary: List[DayItinerary]
    ) -> Dict[str, str]:
        """提取关键决策因素（AI增强版）"""
        itinerary_summary = self._extract_itinerary_summary(itinerary)
        
        prompt = f"""根据以下旅游规划信息，提取3个关键决策因素。

用户需求：{user_input}
目的地：{destination}
行程安排：{itinerary_summary}

要求：
1. 只返回3个因素，格式：因素名称|具体说明
2. 要具体，不要泛泛而谈
3. 每条说明15字以内

示例格式：
人群类型|亲子家庭（5岁儿童）
时间安排|每景点2小时，含休息
预算控制|人均500元/天"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = (
                await self.tool_executor.execute(
                    "travel.chat_completion",
                    {
                        "messages": messages,
                        "temperature": 0.5,
                        "max_tokens": 100,
                    },
                )
            ).text
            
            # 解析AI返回（格式：因素名|说明）
            factors = {}
            for line in response.strip().split('\n'):
                if '|' in line:
                    key, value = line.split('|', 1)
                    factors[key.strip()] = value.strip()
            
            return factors if factors else self._extract_key_factors_fallback(user_input, decision_tags)
            
        except Exception as e:
            print(f"AI提取因素失败: {e}")
            return self._extract_key_factors_fallback(user_input, decision_tags)
    
    def _extract_key_factors_fallback(
        self,
        user_input: str,
        decision_tags: List[str]
    ) -> Dict[str, str]:
        """提取关键决策因素（备用方案）"""
        factors = {}
        text = user_input or ""
        
        if any(kw in text for kw in ["孩子", "亲子", "儿童"]):
            factors["人群类型"] = "亲子家庭"
        elif any(kw in text for kw in ["老人", "父母", "长辈"]):
            factors["人群类型"] = "家庭出游（含长辈）"
        else:
            factors["人群类型"] = "朋友/个人出游"
        
        if "low_intensity" in decision_tags:
            factors["时间安排"] = "控制游览强度，预留休息"
        elif "time_efficient" in decision_tags:
            factors["时间安排"] = "优化路线，提高效率"
        
        if "weather_aware" in decision_tags:
            factors["天气考虑"] = "室内外活动搭配"
        
        return factors

    async def _generate_alternatives_ai(
        self,
        user_input: str,
        decision_tags: List[str],
        destination: str,
        itinerary: List[DayItinerary]
    ) -> List[str]:
        """生成备选方案（AI增强版）"""
        itinerary_summary = self._extract_itinerary_summary(itinerary)
        
        prompt = f"""根据以下旅游规划，提供3个实用的备选方案建议。

用户需求：{user_input}
目的地：{destination}
计划行程：{itinerary_summary}

要求：
1. 每条建议针对可能出现的具体情况
2. 提供可行的替代方案
3. 每条20字以内
4. 实用、具体

示例：
雨天可改游苏州博物馆和诚品书店
孩子疲劳可缩短拙政园游览，增加午休
用餐可就近选择观前街小吃街"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = (
                await self.tool_executor.execute(
                    "travel.chat_completion",
                    {
                        "messages": messages,
                        "temperature": 0.7,
                        "max_tokens": 120,
                    },
                )
            ).text
            
            # 解析AI返回的建议（按行分割）
            alternatives = [
                line.strip() 
                for line in response.strip().split('\n') 
                if line.strip() and not line.startswith('#')
            ]
            
            return alternatives[:3] if alternatives else self._generate_alternatives_fallback(decision_tags, destination)
            
        except Exception as e:
            print(f"AI生成备选方案失败: {e}")
            return self._generate_alternatives_fallback(decision_tags, destination)
    
    def _generate_alternatives_fallback(
        self,
        decision_tags: List[str],
        destination: str
    ) -> List[str]:
        """生成备选方案（备用方案）"""
        alternatives = []
        
        if "weather_aware" in decision_tags:
            alternatives.append("雨天可改游室内场馆")
        
        if "low_intensity" in decision_tags:
            alternatives.append("可根据体力调整景点停留时间")
        
        if "family_friendly" in decision_tags:
            alternatives.append("孩子疲劳可增加休息或游乐场")
        
        alternatives.append(f"出发前确认{destination}景点开放情况")
        
        return alternatives[:3]

    def _build_reasoning_payload(
        self,
        *,
        mode: UnifiedMode,
        learning_mode: bool,
        summary: str,
        learning_details: Optional[Dict[str, Any]],
        destination: str,
        preferences: Optional[List[str]],
        itinerary: List[DayItinerary],
        route_info: Optional[RouteInfo],
        user_context: Optional[Dict[str, Any]],
        weather_forecast: Optional[Dict[str, Any]],
        current_plan_type: str,
        validation_result: Dict[str, Any],
        constraint_set: ConstraintSet,
        best_plan: Optional[Dict[str, Any]],
        secondary_plan: Optional[Dict[str, Any]],
        generation_trace: Dict[str, Any],
    ) -> ReasoningPayload:
        layers = self._build_learning_layers(
            mode=mode,
            destination=destination,
            preferences=preferences,
            itinerary=itinerary,
            route_info=route_info,
            user_context=user_context,
            weather_forecast=weather_forecast,
            current_plan_type=current_plan_type,
            validation_result=validation_result,
            constraint_set=constraint_set,
            best_plan=best_plan,
            secondary_plan=secondary_plan,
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

        compact_factors = [
            ReasoningFactor(key="destination", detail=destination),
            ReasoningFactor(
                key="trip_days",
                detail=str(len(itinerary)),
            ),
            ReasoningFactor(
                key="constraint_set",
                detail=f"硬约束 {len(constraint_set.hard.must_visit_pois)} 项必去点，节奏偏好 {constraint_set.soft.pace_preference or '默认'}",
            ),
        ]
        if preferences:
            compact_factors.append(
                ReasoningFactor(key="preferences", detail="、".join(preferences[:3]))
            )
        if route_info and route_info.total_distance:
            compact_factors.append(
                ReasoningFactor(
                    key="route_distance",
                    detail=f"{route_info.total_distance / 1000:.1f} 公里",
                )
            )
        if best_plan:
            compact_factors.append(
                ReasoningFactor(
                    key="best_candidate",
                    detail=f"{best_plan.get('label')}，总分 {best_plan.get('total_score')}",
                )
            )
        if secondary_plan:
            compact_factors.append(
                ReasoningFactor(
                    key="runner_up",
                    detail=f"{secondary_plan.get('label')}，总分 {secondary_plan.get('total_score')}",
                )
            )

        return ReasoningPayload(
            mode=mode,
            granularity="compact",
            summary=summary,
            decision_tags=[mode.value],
            key_factors=compact_factors,
            steps=[summary] if summary else [],
            alternatives=[],
            layers=layers,
        )

    def _build_planning_payload(
        self,
        *,
        mode: UnifiedMode,
        title: str,
        destination: str,
        itinerary: List[DayItinerary],
        attractions: List[Attraction],
        timeline: List[DayTimeline],
        weather_summary: Optional[str],
        weather_forecast: Optional[Dict[str, Any]],
        map_config: Optional[MapConfig],
        route: Optional[RouteInfo],
        real_time_weather: Optional[RealTimeWeather],
        current_plan_type: str,
        has_dual_plan: bool,
        sunny_plan: Optional[List[DayItinerary]],
        rainy_plan: Optional[List[DayItinerary]],
        validation_result: Dict[str, Any],
        source_evidence: Optional[List[Dict[str, Any] | EvidenceItem]],
        user_context: Optional[Dict[str, Any]],
        constraint_set: ConstraintSet,
        best_plan: Optional[Dict[str, Any]],
        secondary_plan: Optional[Dict[str, Any]],
        rejected_plans: List[Dict[str, Any]],
        replan_result: Dict[str, Any],
        generation_trace: Dict[str, Any],
    ) -> PlanningPayload:
        sections = [
            PlanningSection(
                key="itinerary",
                title="行程安排",
                summary=weather_summary,
                items=[
                    PlanningItem(
                        id=day.date,
                        item_type="day_itinerary",
                        title=day.day_title,
                        summary=day.weather,
                        payload=day.model_dump(),
                    )
                    for day in itinerary
                ],
            )
        ]
        if best_plan or secondary_plan or rejected_plans:
            candidate_items = []
            for item in [best_plan, secondary_plan, *rejected_plans]:
                if not item:
                    continue
                candidate_items.append(
                    PlanningItem(
                        id=item.get("candidate_id"),
                        item_type="candidate_plan",
                        title=item.get("label", "候选方案"),
                        summary=f"{item.get('status')} / {item.get('total_score')}",
                        payload=item,
                    )
                )
            sections.append(
                PlanningSection(
                    key="candidate_plans",
                    title="候选方案排序",
                    summary="展示最优、次优与淘汰方案及原因",
                    items=candidate_items,
                )
            )
        sections.append(
            PlanningSection(
                key="weather_replan",
                title="天气切换条件",
                summary="说明何时切换到备用天气方案",
                items=[
                    PlanningItem(
                        id=item.get("trigger"),
                        item_type="switch_condition",
                        title=item.get("trigger", ""),
                        summary=str(item.get("triggered")),
                        payload=item,
                    )
                    for item in replan_result.get("switch_conditions", [])
                ],
            )
        )

        if attractions:
            sections.append(
                PlanningSection(
                    key="attractions",
                    title="景点列表",
                    items=[
                        PlanningItem(
                            id=attr.id or attr.name,
                            item_type="attraction",
                            title=attr.name,
                            summary=attr.address,
                            payload=attr.model_dump(),
                        )
                        for attr in attractions
                    ],
                )
            )

        if timeline:
            sections.append(
                PlanningSection(
                    key="timeline",
                    title="时间轴",
                    items=[
                        PlanningItem(
                            id=f"{day.date}-{idx}",
                            item_type="timeline",
                            title=day.day_title,
                            summary=f"{len(day.items)} 个节点",
                            payload=day.model_dump(),
                        )
                        for idx, day in enumerate(timeline)
                    ],
                )
            )

        metrics = [
            PlanningMetric(key="days", label="天数", value=len(itinerary)),
            PlanningMetric(key="plan_type", label="方案", value=current_plan_type),
        ]
        if route and route.total_distance:
            metrics.append(
                PlanningMetric(
                    key="distance",
                    label="总路程",
                    value=round(route.total_distance / 1000, 1),
                    unit="公里",
                )
            )

        extras = {
            "destination": destination,
            "weather_forecast": weather_forecast,
            "map_config": map_config.model_dump() if map_config else None,
            "route": route.model_dump() if route else None,
            "real_time_weather": real_time_weather.model_dump() if real_time_weather else None,
            "current_plan_type": current_plan_type,
            "has_dual_plan": has_dual_plan,
            "sunny_plan": [day.model_dump() for day in sunny_plan] if sunny_plan else None,
            "rainy_plan": [day.model_dump() for day in rainy_plan] if rainy_plan else None,
            "constraint_set": constraint_set.model_dump(mode="json"),
            "best_plan": best_plan,
            "secondary_plan": secondary_plan,
            "rejected_plans": rejected_plans,
            "weather_replan": replan_result,
            "generation_pipeline": generation_trace,
        }

        evidence = self._build_evidence_chain(
            source_evidence=source_evidence,
            user_context=user_context,
            weather_forecast=weather_forecast,
            route=route,
            current_plan_type=current_plan_type,
        )

        return PlanningPayload(
            domain="travel",
            mode=mode,
            headline=title,
            summary=weather_summary,
            sections=sections,
            metrics=metrics,
            evidence=evidence,
            validation_checks=[
                ValidationCheck.model_validate(item)
                for item in validation_result.get("validation_checks", [])
            ],
            failed_checks=validation_result.get("failed_checks", []),
            adjustment_actions=validation_result.get("adjustment_actions", []),
            needs_replan=validation_result.get("needs_replan", False),
            extras=extras,
        )

    def _build_evidence_chain(
        self,
        *,
        source_evidence: Optional[List[Dict[str, Any] | EvidenceItem]],
        user_context: Optional[Dict[str, Any]],
        weather_forecast: Optional[Dict[str, Any]],
        route: Optional[RouteInfo],
        current_plan_type: str,
    ) -> List[EvidenceItem]:
        evidence: List[EvidenceItem] = []
        for item in source_evidence or []:
            evidence.append(item if isinstance(item, EvidenceItem) else EvidenceItem.model_validate(item))

        if weather_forecast:
            evidence.append(
                EvidenceItem(
                    source_type="tool_result",
                    source_name="weather_forecast",
                    modality="weather",
                    content=weather_forecast.get("recommendation", "已查询天气"),
                    conclusion=f"当前方案 `{current_plan_type}` 的选择参考了天气查询结果",
                    metadata={"rain_probability": weather_forecast.get("overall_rain_probability")},
                )
            )
        if route:
            evidence.append(
                EvidenceItem(
                    source_type="tool_result",
                    source_name="route_planning",
                    modality="map",
                    content=f"总距离 {route.total_distance} 米，总时长 {route.total_duration} 秒",
                    conclusion="路线紧凑度结论来自路线时长与距离校验",
                )
            )
        travel_history = (user_context or {}).get("travel_history") or []
        retrieval_hits = ((user_context or {}).get("retrieval_hits") or {}).get("preference_hits", [])
        history_hits = ((user_context or {}).get("retrieval_hits") or {}).get("history_hits", [])
        if travel_history:
            evidence.append(
                EvidenceItem(
                    source_type="user_history",
                    source_name="travel_history",
                    modality="profile",
                    content=f"命中最近 {len(travel_history)} 次旅行历史",
                    conclusion="部分景点/节奏偏好参考了历史旅行记录",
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
        return evidence

    def _build_learning_layers(
        self,
        *,
        mode: UnifiedMode,
        destination: str,
        preferences: Optional[List[str]],
        itinerary: List[DayItinerary],
        route_info: Optional[RouteInfo],
        user_context: Optional[Dict[str, Any]],
        weather_forecast: Optional[Dict[str, Any]],
        current_plan_type: str,
        validation_result: Dict[str, Any],
        constraint_set: ConstraintSet,
        best_plan: Optional[Dict[str, Any]],
        secondary_plan: Optional[Dict[str, Any]],
        generation_trace: Dict[str, Any],
    ) -> Dict[str, ReasoningLayer]:
        requirement_items = [
            ReasoningFactor(key="explicit_destination", detail=destination),
            ReasoningFactor(key="explicit_trip_days", detail=f"{len(itinerary)} 天"),
        ]
        if preferences:
            requirement_items.append(
                ReasoningFactor(key="explicit_preferences", detail="、".join(preferences[:4]))
            )
        requirement_items.append(
            ReasoningFactor(
                key="implicit_goal",
                detail="默认兼顾可玩性、移动成本和天气适配",
            )
        )
        requirement_items.append(
            ReasoningFactor(
                key="hard_constraints",
                detail=(
                    f"必去点 {len(constraint_set.hard.must_visit_pois)} 个，"
                    f"同行人群 {','.join(constraint_set.hard.traveler_groups) or '未指定'}，"
                    f"预算上限 {constraint_set.hard.daily_budget_limit or '未指定'}"
                ),
            )
        )
        requirement_items.append(
            ReasoningFactor(
                key="missing_assumption",
                detail="若未给出更细粒度约束，则按常规周末出游节奏规划",
            )
        )

        retrieval_items = [
            ReasoningFactor(
                key="external_data",
                detail="读取城市信息、天气、景点 POI、路线规划结果",
            )
        ]
        travel_history = (user_context or {}).get("travel_history") or []
        profile = (user_context or {}).get("profile") or {}
        daily_status = (user_context or {}).get("daily_status") or {}
        if profile:
            retrieval_items.append(
                ReasoningFactor(
                    key="user_profile",
                    detail=f"读取用户档案与健康信息，昵称/偏好已注入规划上下文",
                )
            )
        if travel_history:
            retrieval_items.append(
                ReasoningFactor(
                    key="history_hit",
                    detail=f"命中最近 {len(travel_history)} 次旅行历史",
                )
            )
        if daily_status:
            retrieval_items.append(
                ReasoningFactor(
                    key="daily_status",
                    detail="已读取当天状态用于调节行程强度与节奏",
                )
            )
        if not weather_forecast:
            retrieval_items.append(
                ReasoningFactor(key="missing_weather", detail="缺少天气预报时回退到常规天气假设")
            )

        decision_items = [
            ReasoningFactor(
                key="candidate_generation",
                detail="先基于目的地生成候选景点，再据此组合单日行程",
            ),
            ReasoningFactor(
                key="filter_reason",
                detail="优先保留与偏好、天气和出行强度更匹配的活动",
            ),
            ReasoningFactor(
                key="weight_explanation",
                detail="综合权重包括天气风险、景点相关性、路线顺序和模式倾向",
            ),
            ReasoningFactor(
                key="mode_influence",
                detail=(
                    "保守模式偏热门与稳妥，标准模式平衡热门与个性化，探索模式提升小众景点权重"
                ),
            ),
        ]
        if current_plan_type:
            decision_items.append(
                ReasoningFactor(key="current_plan_type", detail=f"当前展示方案：{current_plan_type}")
            )
        if best_plan:
            decision_items.append(
                ReasoningFactor(
                    key="best_candidate",
                    detail=f"{best_plan.get('label')} 以 {best_plan.get('total_score')} 分入选",
                )
            )
        if secondary_plan:
            decision_items.append(
                ReasoningFactor(
                    key="secondary_candidate",
                    detail=f"{secondary_plan.get('label')} 作为次优保留",
                )
            )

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
        validation_items.append(
            ReasoningFactor(
                key="needs_replan",
                detail="需要重规划" if validation_result.get("needs_replan") else "当前结果无需重规划",
            )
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
                summary="拆解显式需求、默认目标和缺失假设",
                items=requirement_items,
            ),
            "resource_retrieval": ReasoningLayer(
                title="资源检索层",
                summary="说明使用了哪些外部数据与历史信息",
                items=retrieval_items,
            ),
            "decision_making": ReasoningLayer(
                title="逻辑决策层",
                summary="展示方案生成、筛选与模式影响",
                items=decision_items,
            ),
            "validation": ReasoningLayer(
                title="结果校验层",
                summary="对天气、路线等约束进行结果检查",
                items=validation_items,
            ),
        }

    def _to_legacy_learning_insights(self, reasoning: ReasoningPayload) -> Dict[str, Any]:
        return {
            "decision_tags": reasoning.decision_tags,
            "reasoning_steps": reasoning.steps,
            "key_factors": {factor.key: factor.detail for factor in reasoning.key_factors},
            "alternatives": reasoning.alternatives,
        }

    def _build_effective_preferences(
        self,
        *,
        user_input: str,
        explicit_preferences: Optional[List[str]],
        constraint_set: ConstraintSet,
    ) -> List[str]:
        """Merge explicit preferences with extracted constraints for better POI retrieval."""
        merged: List[str] = []

        for item in explicit_preferences or []:
            value = str(item).strip()
            if value and value not in merged:
                merged.append(value)

        for tag in constraint_set.soft.food_preferences:
            if tag not in merged:
                merged.append(tag)

        if constraint_set.soft.shopping_preference == "high" and "购物" not in merged:
            merged.append("购物")
        if constraint_set.soft.photography_preference == "high" and "拍照打卡" not in merged:
            merged.append("拍照打卡")
        if constraint_set.soft.nightlife_preference == "high" and "夜生活" not in merged:
            merged.append("夜生活")

        if constraint_set.soft.pace_preference == "low" and "少走路" not in merged:
            merged.append("少走路")
        if constraint_set.soft.pace_preference == "high" and "高强度" not in merged:
            merged.append("高强度")

        for group in constraint_set.hard.traveler_groups:
            mapping = {
                "family": "亲子",
                "elderly": "老人同行",
                "couple": "情侣",
                "solo": "独行",
                "friends": "朋友出游",
            }
            label = mapping.get(group)
            if label and label not in merged:
                merged.append(label)

        for need in constraint_set.hard.accessibility_needs:
            mapping = {
                "limited_walking": "少走路",
                "wheelchair_access": "无障碍",
                "stroller_access": "婴儿车友好",
            }
            label = mapping.get(need)
            if label and label not in merged:
                merged.append(label)

        for poi in constraint_set.hard.must_visit_pois[:4]:
            tag = str(poi).strip()
            if tag not in merged:
                merged.append(tag)

        if "雨" in (user_input or "") and "雨天室内" not in merged:
            merged.append("雨天室内")

        return merged[:12]

    def _build_attractions_from_raw(self, attractions_raw: List[Dict[str, Any]]) -> List[Attraction]:
        """Fallback: build attraction markers directly from raw POI results when itinerary matching fails."""
        attractions: List[Attraction] = []
        visit_order = 1
        for item in attractions_raw:
            if not isinstance(item, dict):
                continue
            location = item.get("location") or {}
            lon = float(location.get("longitude") or 0)
            lat = float(location.get("latitude") or 0)
            if not lon or not lat:
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            attractions.append(
                Attraction(
                    id=item.get("id"),
                    name=name,
                    location=Location(longitude=lon, latitude=lat),
                    address=str(item.get("address") or ""),
                    type=str(item.get("type") or ""),
                    rating=str(item.get("rating") or ""),
                    cost=str(item.get("cost") or ""),
                    tel=str(item.get("tel") or ""),
                    visit_order=visit_order,
                    visit_duration_reason=str(item.get("visit_duration_reason") or "") or None,
                    visit_duration_source=str(item.get("visit_duration_source") or "") or None,
                    visit_duration_confidence=(
                        float(item.get("visit_duration_confidence"))
                        if item.get("visit_duration_confidence") not in (None, "", [])
                        else None
                    ),
                    social_heat_score=(
                        float(item.get("social_heat_score"))
                        if item.get("social_heat_score") not in (None, "", [])
                        else None
                    ),
                    social_source=str(item.get("social_source") or "") or None,
                    hot_comment=str(item.get("hot_comment") or "") or None,
                )
            )
            visit_order += 1
            if len(attractions) >= 10:
                break
        return attractions
    
    def _extract_attractions_from_itinerary(
        self,
        itinerary: List[DayItinerary],
        attractions_raw: List[Dict]
    ) -> List[Attraction]:
        """
        从行程中提取景点信息并匹配坐标
        
        Args:
            itinerary: 生成的行程列表
            attractions_raw: 原始景点数据
            
        Returns:
            景点列表（包含坐标信息）
        """
        attractions_map = {}
        
        # 建立景点名称到详细信息的映射
        for attr_raw in attractions_raw:
            if isinstance(attr_raw, dict) and "name" in attr_raw:
                attractions_map[attr_raw["name"]] = attr_raw
        
        attractions_list = []
        visit_order = 1
        
        # 遍历行程提取景点
        for day in itinerary:
            for activity in day.activities:
                # 判断是否为景点活动（排除用餐、交通等）
                if self._is_attraction_activity(activity.title):
                    # 尝试匹配已知景点 - 改进匹配逻辑
                    matched_attr = None
                    best_match_score = 0
                    
                    # 清理活动标题,去除"游览"、"参观"等前缀
                    clean_title = activity.title
                    for prefix in ["游览", "参观", "探访", "前往", "打卡"]:
                        clean_title = clean_title.replace(prefix, "")
                    clean_title = clean_title.strip()
                    
                    # 尝试匹配景点
                    for attr_name, attr_data in attractions_map.items():
                        # 计算匹配度
                        match_score = 0
                        
                        # 完全匹配
                        if attr_name == clean_title or clean_title == attr_name:
                            match_score = 100
                        # 互相包含
                        elif attr_name in clean_title:
                            match_score = 80
                        elif clean_title in attr_name:
                            match_score = 70
                        # 关键词匹配（去除"景区"、"风景区"等后缀）
                        else:
                            attr_core = attr_name.replace("景区", "").replace("风景区", "").replace("旅游区", "").strip()
                            title_core = clean_title.replace("景区", "").replace("风景区", "").replace("旅游区", "").strip()
                            if attr_core in title_core or title_core in attr_core:
                                match_score = 60
                        
                        if match_score > best_match_score:
                            best_match_score = match_score
                            matched_attr = attr_data
                    
                    print(f"🔍 活动匹配: '{activity.title}' -> '{matched_attr.get('name') if matched_attr else '未匹配'}' (得分: {best_match_score})")
                    
                    if matched_attr and best_match_score >= 60:
                        # 使用已知景点数据
                        location = matched_attr.get("location", {})
                        
                        # 确保字段类型正确（避免空列表等非字符串类型）
                        def safe_str(value, default=""):
                            """安全地将值转换为字符串"""
                            if value is None or value == [] or value == {}:
                                return default
                            return str(value) if not isinstance(value, str) else value
                        
                        attractions_list.append(Attraction(
                            id=matched_attr.get("id"),
                            name=activity.title,
                            location=Location(
                                longitude=location.get("longitude", 0),
                                latitude=location.get("latitude", 0)
                            ),
                            address=safe_str(matched_attr.get("address")),
                            type=safe_str(matched_attr.get("type")),
                            rating=safe_str(matched_attr.get("rating")),
                            cost=safe_str(matched_attr.get("cost")),
                            tel=safe_str(matched_attr.get("tel")),
                            visit_order=visit_order,
                            visit_time=activity.time,
                            duration=activity.duration,
                            visit_duration_reason=(
                                safe_str(activity.visit_duration_reason)
                                or safe_str(matched_attr.get("visit_duration_reason"))
                                or None
                            ),
                            visit_duration_source=(
                                safe_str(activity.visit_duration_source)
                                or safe_str(matched_attr.get("visit_duration_source"))
                                or None
                            ),
                            visit_duration_confidence=(
                                activity.visit_duration_confidence
                                if activity.visit_duration_confidence is not None
                                else (
                                    float(matched_attr.get("visit_duration_confidence"))
                                    if matched_attr.get("visit_duration_confidence") not in (None, "", [])
                                    else None
                                )
                            ),
                            social_heat_score=(
                                float(matched_attr.get("social_heat_score"))
                                if matched_attr.get("social_heat_score") not in (None, "", [])
                                else None
                            ),
                            social_source=(
                                safe_str(matched_attr.get("social_source")) or None
                            ),
                            hot_comment=(
                                safe_str(matched_attr.get("hot_comment")) or None
                            ),
                        ))
                        visit_order += 1
        
        return attractions_list
    
    def _is_attraction_activity(self, title: str) -> bool:
        """判断活动是否为景点活动"""
        # 排除用餐、交通、休息等非景点活动
        exclude_keywords = [
            "午餐", "晚餐", "早餐", "用餐", "美食",
            "返程", "出发", "前往", "交通",
            "休息", "入住", "退房", "酒店"
        ]
        
        for keyword in exclude_keywords:
            if keyword in title:
                return False
        
        return True
    
    def _generate_timeline(
        self,
        itinerary: List[DayItinerary],
        attractions: List[Attraction]
    ) -> List[DayTimeline]:
        """
        生成可视化时间轴数据
        
        Args:
            itinerary: 行程列表
            attractions: 景点列表
            
        Returns:
            时间轴数据列表
        """
        timeline_list = []
        
        # 建立景点名称到ID的映射
        attraction_map = {attr.name: attr.id for attr in attractions}
        
        for day in itinerary:
            timeline_items = []
            
            for activity in day.activities:
                # 判断活动类型
                icon_type = self._get_activity_icon_type(activity.title)
                
                # 查找关联的景点ID
                attraction_id = None
                for attr_name, attr_id in attraction_map.items():
                    if attr_name in activity.title or activity.title in attr_name:
                        attraction_id = attr_id
                        break
                
                timeline_items.append(TimelineItem(
                    time=activity.time,
                    title=activity.title,
                    description=activity.description,
                    location=activity.location,
                    duration=activity.duration,
                    icon_type=icon_type,
                    attraction_id=attraction_id
                ))
            
            timeline_list.append(DayTimeline(
                date=day.date,
                day_title=day.day_title,
                items=timeline_items
            ))
        
        return timeline_list
    
    def _get_activity_icon_type(self, title: str) -> str:
        """
        根据活动标题判断图标类型
        
        Args:
            title: 活动标题
            
        Returns:
            图标类型：activity/meal/transport/rest
        """
        if any(keyword in title for keyword in ["午餐", "晚餐", "早餐", "用餐", "美食", "小吃"]):
            return "meal"
        elif any(keyword in title for keyword in ["返程", "出发", "前往", "交通", "乘车", "步行"]):
            return "transport"
        elif any(keyword in title for keyword in ["休息", "入住", "退房", "酒店", "民宿"]):
            return "rest"
        else:
            return "activity"
        

    def _sort_itinerary_activities(self, itinerary: list) -> list:
        """
        强制对行程中的活动按时间进行升序排序
        """
        if not itinerary or not isinstance(itinerary, list):
            return itinerary
            
        for day in itinerary:
            if isinstance(day, dict) and "activities" in day and isinstance(day["activities"], list):
                day["activities"].sort(key=lambda x: str(x.get("time") or "99:99"))
            elif hasattr(day, "activities") and isinstance(day.activities, list):
                day.activities.sort(key=lambda x: str(getattr(x, "time", "99:99") or "99:99"))
                
        return itinerary
