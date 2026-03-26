"""
紧急服务推荐
识别用户突发或高需求场景，推荐周边紧急服务
"""
import asyncio
import json
from typing import List, Dict, Tuple, Optional, Any
from datetime import datetime
from openai import AsyncOpenAI
from app.core.config import settings
from app.services.travel.amap_service import AMapService
from app.schemas.map_services import (
    EmergencyScenario,
    EmergencyService,
    EmergencyServiceRequest,
    EmergencyServiceResponse,
    EmergencyRoutePlan,
    EmergencyRouteLeg,
    EmergencyRouteStop,
    Location
)


class EmergencyServiceRecommendationService:
    """紧急服务推荐服务类"""

    VALID_SERVICE_TYPES = {
        "hospital",
        "pharmacy",
        "convenience_store",
        "gas_station",
        "police_station",
    }
    
    def __init__(self):
        self.amap_service = AMapService()
        # 使用主力模型（默认豆包）进行场景识别
        self.ai_client = AsyncOpenAI(
            api_key=settings.DOUBAO_API_KEY or settings.DEEPSEEK_API_KEY,
            base_url=settings.DOUBAO_API_BASE or settings.DEEPSEEK_API_BASE,
        )
    
    async def recommend_emergency_services(
        self,
        request: EmergencyServiceRequest
    ) -> EmergencyServiceResponse:
        """
        推荐紧急服务主流程
        
        1. 识别紧急场景
        2. 确定需要的服务类型
        3. 搜索周边服务点
        4. 排序和过滤（优先营业中的）
        5. 生成紧急提示
        """
        # 1. 识别紧急场景
        scenario = await self._identify_emergency_scenario(
            user_input=request.user_input,
            current_time=request.current_time
        )
        explicit_types = self._extract_explicit_service_types(request.user_input)

        forced_types = [t for t in (request.force_service_types or []) if t in self.VALID_SERVICE_TYPES]
        excluded_types = {t for t in (request.exclude_service_types or []) if t in self.VALID_SERVICE_TYPES}
        scenario_forbidden = {t for t in (scenario.forbidden_service_types or []) if t in self.VALID_SERVICE_TYPES}

        if forced_types:
            target_service_types = [t for t in forced_types if t not in excluded_types and t not in scenario_forbidden]
        elif explicit_types:
            # 用户明确提到的需求优先于 AI 场景识别。
            target_service_types = [
                t for t in explicit_types
                if t not in excluded_types and t not in scenario_forbidden
            ]
        else:
            target_service_types = [
                t for t in scenario.service_types
                if t in self.VALID_SERVICE_TYPES and t not in excluded_types and t not in scenario_forbidden
            ]

        if not target_service_types:
            target_service_types = [scenario.primary_service_type] if scenario.primary_service_type in self.VALID_SERVICE_TYPES else ["convenience_store"]

        is_night = self._is_night_time(request.current_time)
        # 仅夜间强制营业过滤，避免白天因商户营业信息缺失导致结果被清空。
        require_open = bool(request.strict_filtering and is_night)
        radius_plan = self._build_radius_plan(
            base_radius=request.radius,
            has_explicit_demand=bool(explicit_types or forced_types),
        )

        filtered_services: List[Dict] = []
        filter_stats: Dict[str, Any] = {}
        effective_radius = request.radius
        all_services: List[Dict] = []

        # 2. 分层扩圈搜索，优先满足明确需求。
        for current_radius in radius_plan:
            results = await asyncio.gather(*[
                self.amap_service.search_emergency_services(
                    location=(request.user_location.longitude, request.user_location.latitude),
                    service_type=service_type,
                    radius=current_radius,
                    only_open=False,
                    limit=12,
                    current_time=request.current_time,
                )
                for service_type in target_service_types
            ])

            all_services = []
            for services in results:
                all_services.extend(services)

            filtered_services, filter_stats = self._filter_and_deduplicate_services(
                services=all_services,
                allowed_types=set(target_service_types),
                require_open=require_open,
                strict_filtering=request.strict_filtering,
            )

            # 若夜间营业过滤后无结果，自动降级为不过滤营业状态，避免空结果。
            if not filtered_services and require_open:
                filtered_services, relaxed_stats = self._filter_and_deduplicate_services(
                    services=all_services,
                    allowed_types=set(target_service_types),
                    require_open=False,
                    strict_filtering=request.strict_filtering,
                )
                filter_stats = {
                    **(relaxed_stats or {}),
                    "open_filter_relaxed": True,
                }

            if filtered_services:
                effective_radius = current_radius
                break
        
        # 3. 排序和打分
        ranked_services = self._rank_emergency_services(
            services=filtered_services,
            scenario=scenario,
            is_night=is_night,
        )
        diversified_services = self._diversify_services(
            ranked_services=ranked_services,
            target_service_types=target_service_types,
            limit=10,
        )
        
        # 4. 生成推荐理由
        for service in diversified_services:
            service.recommendation_reason = self._generate_recommendation_reason(
                service=service,
                scenario=scenario
            )
        
        # 5. 生成紧急提示
        emergency_tips = self._generate_emergency_tips(scenario, diversified_services)
        route_plan = await self._build_multi_service_route(
            user_location=request.user_location,
            services=diversified_services,
            target_service_types=target_service_types,
        )
        
        return EmergencyServiceResponse(
            success=True,
            scenario=scenario,
            services=diversified_services,
            emergency_tips=emergency_tips,
            total_count=len(diversified_services),
            search_radius=effective_radius,
            filter_stats={
                **(filter_stats or {}),
                "radius_plan": radius_plan,
                "effective_radius": effective_radius,
                "explicit_types": explicit_types,
                "final_target_types": target_service_types,
            },
            route_plan=route_plan,
        )
    
    async def _identify_emergency_scenario(
        self,
        user_input: str,
        current_time: Optional[str] = None
    ) -> EmergencyScenario:
        """
        使用AI识别紧急场景
        
        Args:
            user_input: 用户描述的场景
            current_time: 当前时间
            
        Returns:
            识别的场景对象
        """
        # 判断是否夜间
        is_night = self._is_night_time(current_time)
        time_context = "现在是夜间时段" if is_night else "现在是白天时段"
        
        prompt = f"""你是一个紧急场景识别专家。请分析用户的情况，判断需要什么紧急服务。

用户描述：{user_input}
时间背景：{time_context}

请识别以下信息（以JSON格式返回）：
1. scenario_type: 场景类型（如"生病"、"手机没电"、"车辆缺油"等）
2. severity: 严重程度（"high"高/"medium"中/"low"低）
3. service_types: 需要的服务类型数组，可选值：["hospital", "pharmacy", "convenience_store", "gas_station", "police_station"]
   - hospital: 医院（严重生病、受伤）
   - pharmacy: 药店（轻微不适、需要买药）
   - convenience_store: 便利店（手机没电、需要日用品、饿了但不是正餐时间）
   - gas_station: 加油站（车辆缺油）
    - police_station: 警察局（交通事故、纠纷、财物或人身安全风险）
4. keywords: 关键词数组（从用户输入中提取的关键词）
5. time_sensitive: 是否时间敏感（true/false）
6. description: 场景描述（一句话概括用户的情况）
7. primary_service_type: 主服务类型（必须属于service_types）
8. forbidden_service_types: 禁止服务类型数组（可为空）
9. confidence: 0到1的识别置信度

注意：
- 根据severity合理选择服务类型，high应该推荐医院，medium/low可以推荐药店
- 如果描述中出现事故、冲突、治安风险，可同时推荐 police_station
- 如果是夜间，优先考虑24小时营业的场所
- service_types至少要有一个
- service_types 只能使用白名单值，不能输出其他类型
- 只返回合法JSON，不要markdown代码块

只返回JSON，不要其他解释。"""

        try:
            response = await self.ai_client.chat.completions.create(
                model=settings.DOUBAO_MODEL or settings.REACT_LLM_MODEL,
                messages=[
                    {"role": "system", "content": "你是一个专业的紧急场景识别助手，只返回JSON格式的结果。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            content = response.choices[0].message.content.strip()
            scenario_data = self._extract_json(content)
            normalized = self._normalize_scenario_data(scenario_data, user_input=user_input)
            return EmergencyScenario(**normalized)
            
        except Exception as e:
            print(f"识别紧急场景失败: {e}")
            return self._rule_based_scenario(user_input)
    
    def _rank_emergency_services(
        self,
        services: List[Dict],
        scenario: EmergencyScenario,
        is_night: bool
    ) -> List[EmergencyService]:
        """
        对紧急服务点进行排序和打分
        
        排序因素：
        1. 营业状态（营业中优先，尤其是夜间）
        2. 距离（越近越好）
        3. 场景匹配度（医院 > 药店，对于高严重度场景）
        """
        scored_services = []
        
        for s in services:
            score = 0.0
            
            # 营业状态分数（非常重要，尤其是夜间）
            is_open = s.get("open_status", {}).get("is_open", False)
            if is_open:
                score += 100  # 营业中的服务点获得很高的分数
                if is_night:
                    score += 50  # 夜间营业加更多分
            
            # 距离分数（5km内，越近分数越高）
            distance_km = s["distance"] / 1000.0
            if distance_km <= 0.5:
                score += 50
            elif distance_km <= 1:
                score += 40
            elif distance_km <= 2:
                score += 30
            elif distance_km <= 3:
                score += 20
            elif distance_km <= 5:
                score += 10
            
            # 场景匹配度分数
            service_type = s["service_type"]
            if scenario.severity == "high":
                # 高严重度：医院优先
                if service_type == "hospital":
                    score += 50
                elif service_type == "pharmacy":
                    score += 20
                elif service_type == "police_station":
                    score += 35
            elif scenario.severity == "medium":
                # 中等严重度：药店和便利店都可以
                if service_type == "pharmacy":
                    score += 30
                elif service_type == "convenience_store":
                    score += 25
                elif service_type == "police_station":
                    score += 25
            elif service_type == "police_station":
                score += 15
            
            # 时间敏感度加分
            if scenario.time_sensitive and is_open:
                score += 30
            
            service = EmergencyService(
                id=s["id"],
                name=s["name"],
                address=s["address"],
                location=Location(
                    longitude=s["location"]["longitude"],
                    latitude=s["location"]["latitude"]
                ),
                distance=s["distance"],
                tel=s.get("tel"),
                service_type=service_type,
                open_status=s.get("open_status"),
                priority_score=score
            )
            
            scored_services.append(service)
        
        # 按分数降序排序
        scored_services.sort(key=lambda x: x.priority_score, reverse=True)
        
        return scored_services
    
    def _generate_recommendation_reason(
        self,
        service: EmergencyService,
        scenario: EmergencyScenario
    ) -> str:
        """
        生成推荐理由
        
        Args:
            service: 服务点信息
            scenario: 场景信息
            
        Returns:
            推荐理由文本
        """
        reasons = []
        
        # 距离信息
        distance_km = service.distance / 1000.0
        if distance_km < 0.5:
            reasons.append(f"距离极近，仅{int(service.distance)}米")
        elif distance_km < 1:
            reasons.append(f"距离很近，约{distance_km:.1f}公里")
        else:
            reasons.append(f"距离约{distance_km:.1f}公里")
        
        # 营业状态（最重要）
        if service.open_status and service.open_status.get("is_open"):
            reasons.append("营业中")
        else:
            reasons.append("可能未营业，建议电话确认")
        
        # 服务类型说明
        type_descriptions = {
            "hospital": "可提供医疗救治",
            "pharmacy": "可购买药品",
            "convenience_store": "24小时便利店",
            "gas_station": "提供加油服务",
            "police_station": "可获得报警与治安协助",
        }
        if service.service_type in type_descriptions:
            reasons.append(type_descriptions[service.service_type])
        
        # 联系方式
        if service.tel:
            reasons.append(f"电话：{service.tel}")
        
        return "；".join(reasons)
    
    def _generate_emergency_tips(
        self,
        scenario: EmergencyScenario,
        services: List[EmergencyService]
    ) -> List[str]:
        """
        生成紧急提示
        
        Args:
            scenario: 场景信息
            services: 服务点列表
            
        Returns:
            提示列表
        """
        tips = []
        
        # 根据严重程度给出建议
        if scenario.severity == "high":
            tips.append("⚠️ 情况紧急，建议立即前往最近的医院或拨打120急救电话")
            if services and services[0].tel:
                tips.append(f"最近医院电话：{services[0].tel}")
        elif scenario.severity == "medium":
            tips.append("建议前往附近药店或便利店")
            if scenario.time_sensitive:
                tips.append("如果是夜间，请注意查看营业时间")
        else:
            tips.append("为您推荐了附近的服务点，可根据需要选择")
        
        # 营业中的服务点数量
        open_services = [s for s in services if s.open_status and s.open_status.get("is_open")]
        if open_services:
            tips.append(f"找到{len(open_services)}家营业中的服务点")
        else:
            tips.append("⚠️ 当前时段可能部分服务点未营业，建议提前电话确认")
        
        # 距离提示
        if services:
            nearest = services[0]
            distance_km = nearest.distance / 1000.0
            if distance_km < 1:
                tips.append(f"最近的{self._get_service_name(nearest.service_type)}距离您仅{distance_km:.1f}公里")
            else:
                tips.append(f"最近的{self._get_service_name(nearest.service_type)}距离约{distance_km:.1f}公里")
        
        # 特定场景的额外提示
        if "hospital" in scenario.service_types:
            tips.append("💡 如果情况危急，请立即拨打120急救电话")
        
        if "gas_station" in scenario.service_types:
            tips.append("💡 建议提前查看加油站的油品类型和价格")

        if "police_station" in scenario.service_types:
            tips.append("💡 如涉及人身或财产安全，请优先报警并保留现场证据")
        
        return tips
    
    def _get_service_name(self, service_type: str) -> str:
        """获取服务类型的中文名称"""
        names = {
            "hospital": "医院",
            "pharmacy": "药店",
            "convenience_store": "便利店",
            "gas_station": "加油站",
            "police_station": "警察局"
        }
        return names.get(service_type, "服务点")
    
    def _is_night_time(self, current_time: Optional[str] = None) -> bool:
        """
        判断是否为夜间时段（22:00-6:00）
        
        Args:
            current_time: 当前时间字符串（格式：HH:MM 或 完整时间字符串）
            
        Returns:
            是否为夜间
        """
        if not current_time:
            # 使用系统时间
            now = datetime.now()
            hour = now.hour
        else:
            try:
                # 尝试解析时间
                if ":" in current_time:
                    time_str = current_time.split()[0] if " " in current_time else current_time
                    hour = int(time_str.split(":")[0])
                else:
                    return False
            except Exception:
                return False
        
        # 22:00-6:00 为夜间
        return hour >= 22 or hour < 6

    def _extract_json(self, content: str) -> Dict[str, Any]:
        text = (content or "").strip()
        if "```json" in text:
            text = text.split("```json", 1)[1].split("```", 1)[0].strip()
        elif "```" in text:
            text = text.split("```", 1)[1].split("```", 1)[0].strip()
        elif "{" in text and "}" in text:
            text = text[text.find("{"): text.rfind("}") + 1]
        return json.loads(text)

    def _normalize_scenario_data(self, data: Dict[str, Any], user_input: str) -> Dict[str, Any]:
        if not isinstance(data, dict):
            raise ValueError("scenario data must be object")

        service_types = [
            str(x).strip() for x in (data.get("service_types") or [])
            if str(x).strip() in self.VALID_SERVICE_TYPES
        ]
        if not service_types:
            service_types = ["convenience_store"]

        primary = str(data.get("primary_service_type") or "").strip()
        if primary not in service_types:
            primary = service_types[0]

        forbidden = [
            str(x).strip() for x in (data.get("forbidden_service_types") or [])
            if str(x).strip() in self.VALID_SERVICE_TYPES and str(x).strip() not in service_types
        ]

        severity = str(data.get("severity") or "medium").strip().lower()
        if severity not in {"high", "medium", "low"}:
            severity = "medium"

        confidence = data.get("confidence")
        try:
            confidence = float(confidence)
        except Exception:
            confidence = 0.6
        confidence = min(max(confidence, 0.0), 1.0)

        keywords = [str(x).strip() for x in (data.get("keywords") or []) if str(x).strip()]
        if not keywords:
            keywords = [user_input[:12]]

        return {
            "scenario_type": str(data.get("scenario_type") or "其他需求").strip() or "其他需求",
            "severity": severity,
            "service_types": service_types,
            "keywords": keywords,
            "time_sensitive": bool(data.get("time_sensitive", False)),
            "description": str(data.get("description") or user_input).strip() or user_input,
            "primary_service_type": primary,
            "forbidden_service_types": forbidden,
            "confidence": confidence,
        }

    def _rule_based_scenario(self, user_input: str) -> EmergencyScenario:
        text = (user_input or "").lower()
        if any(k in text for k in ["发烧", "头疼", "头痛", "受伤", "胸痛", "昏迷"]):
            return EmergencyScenario(
                scenario_type="身体不适",
                severity="high",
                service_types=["hospital", "pharmacy"],
                keywords=["医疗", "急救"],
                time_sensitive=True,
                description=user_input,
                primary_service_type="hospital",
                forbidden_service_types=["gas_station"],
                confidence=0.7,
            )
        if any(k in text for k in ["没电", "充电", "充电宝"]):
            return EmergencyScenario(
                scenario_type="设备供电",
                severity="medium",
                service_types=["convenience_store"],
                keywords=["充电", "便利店"],
                time_sensitive=True,
                description=user_input,
                primary_service_type="convenience_store",
                forbidden_service_types=["gas_station", "hospital"],
                confidence=0.68,
            )
        if any(k in text for k in ["没油", "加油", "油量", "燃油"]):
            return EmergencyScenario(
                scenario_type="车辆补给",
                severity="medium",
                service_types=["gas_station"],
                keywords=["加油站"],
                time_sensitive=True,
                description=user_input,
                primary_service_type="gas_station",
                forbidden_service_types=["hospital", "pharmacy"],
                confidence=0.72,
            )
        if any(k in text for k in ["事故", "撞", "追尾", "剐蹭", "报警", "危险", "抢劫", "纠纷"]):
            return EmergencyScenario(
                scenario_type="事故与安全",
                severity="high",
                service_types=["hospital", "gas_station", "police_station"],
                keywords=["事故", "报警", "救助"],
                time_sensitive=True,
                description=user_input,
                primary_service_type="hospital",
                forbidden_service_types=[],
                confidence=0.78,
            )
        return EmergencyScenario(
            scenario_type="其他需求",
            severity="medium",
            service_types=["convenience_store"],
            keywords=[user_input[:12] if user_input else "应急"],
            time_sensitive=False,
            description=user_input,
            primary_service_type="convenience_store",
            forbidden_service_types=[],
            confidence=0.55,
        )

    def _diversify_services(
        self,
        ranked_services: List[EmergencyService],
        target_service_types: List[str],
        limit: int = 10,
    ) -> List[EmergencyService]:
        """优先保证多类型覆盖，再按评分补齐。"""
        selected: List[EmergencyService] = []
        selected_ids = set()

        for service_type in target_service_types:
            candidate = next(
                (s for s in ranked_services if s.service_type == service_type and s.id not in selected_ids),
                None,
            )
            if candidate:
                selected.append(candidate)
                selected_ids.add(candidate.id)

        for item in ranked_services:
            if len(selected) >= limit:
                break
            if item.id in selected_ids:
                continue
            selected.append(item)
            selected_ids.add(item.id)

        return selected[:limit]

    async def _build_multi_service_route(
        self,
        user_location: Location,
        services: List[EmergencyService],
        target_service_types: List[str],
    ) -> Optional[EmergencyRoutePlan]:
        """按服务类型串联多站点，生成完整应急路线。"""
        ordered_types = [t for t in target_service_types if t in self.VALID_SERVICE_TYPES]
        if not ordered_types or not services:
            return None

        chosen_stops: List[EmergencyService] = []
        chosen_ids = set()
        for service_type in ordered_types:
            candidate = next(
                (s for s in services if s.service_type == service_type and s.id not in chosen_ids),
                None,
            )
            if candidate:
                chosen_stops.append(candidate)
                chosen_ids.add(candidate.id)

        if not chosen_stops:
            return None

        legs: List[EmergencyRouteLeg] = []
        total_distance = 0
        total_duration = 0

        prev_name = "当前位置"
        prev_coord = (user_location.longitude, user_location.latitude)
        for stop in chosen_stops:
            current_coord = (stop.location.longitude, stop.location.latitude)
            route = await self.amap_service.calculate_route(
                origin=prev_coord,
                destination=current_coord,
            )

            leg_distance = int(route.get("distance", 0)) if route else int(stop.distance)
            leg_duration = int(route.get("duration", 0)) if route else 0
            total_distance += leg_distance
            total_duration += leg_duration

            legs.append(
                EmergencyRouteLeg(
                    origin_name=prev_name,
                    destination_name=stop.name,
                    distance=leg_distance,
                    duration=leg_duration,
                    strategy="driving",
                )
            )

            prev_name = stop.name
            prev_coord = current_coord

        return EmergencyRoutePlan(
            ordered_service_types=[s.service_type for s in chosen_stops],
            stops=[
                EmergencyRouteStop(
                    service_id=s.id,
                    service_name=s.name,
                    service_type=s.service_type,
                    address=s.address,
                    location=s.location,
                )
                for s in chosen_stops
            ],
            legs=legs,
            total_distance=total_distance,
            total_duration=total_duration,
        )

    def _filter_and_deduplicate_services(
        self,
        services: List[Dict],
        allowed_types: set,
        require_open: bool,
        strict_filtering: bool,
    ) -> Tuple[List[Dict], Dict[str, Any]]:
        if not strict_filtering:
            return services, {
                "strict_filtering": False,
                "before_count": len(services),
                "after_count": len(services),
                "filtered_reasons": {},
            }

        reasons = {"type_mismatch": 0, "closed_or_unknown": 0, "duplicate": 0}
        dedup_map: Dict[str, Dict] = {}

        for item in services:
            service_type = str(item.get("service_type", "")).strip()
            if service_type not in allowed_types:
                reasons["type_mismatch"] += 1
                continue

            open_status = item.get("open_status", {}) or {}
            is_open = bool(open_status.get("is_open", False))
            if require_open and not is_open:
                reasons["closed_or_unknown"] += 1
                continue

            poi_id = str(item.get("id") or "")
            if not poi_id:
                continue

            existing = dedup_map.get(poi_id)
            if existing:
                reasons["duplicate"] += 1
                if int(item.get("distance", 999999)) < int(existing.get("distance", 999999)):
                    dedup_map[poi_id] = item
                continue
            dedup_map[poi_id] = item

        filtered = list(dedup_map.values())
        return filtered, {
            "strict_filtering": True,
            "before_count": len(services),
            "after_count": len(filtered),
            "filtered_reasons": reasons,
            "allowed_types": sorted(list(allowed_types)),
            "require_open": require_open,
        }

    def _extract_explicit_service_types(self, user_input: str) -> List[str]:
        text = (user_input or "").lower()
        if not text.strip():
            return []

        keyword_map = {
            "hospital": ["医院", "急诊", "看病", "发烧", "头疼", "受伤", "120", "hospital", "er"],
            "pharmacy": ["药店", "药房", "买药", "退烧药", "pharmacy"],
            "gas_station": ["加油", "加油站", "没油", "油量", "燃油", "gas", "fuel"],
            "police_station": ["报警", "警察", "派出所", "公安", "事故", "纠纷", "抢劫", "police"],
            "convenience_store": ["便利店", "商店", "超市", "买水", "充电宝", "convenience"],
        }

        matched: List[str] = []
        for service_type, keywords in keyword_map.items():
            if any(k in text for k in keywords):
                matched.append(service_type)

        priority = ["hospital", "pharmacy", "gas_station", "police_station", "convenience_store"]
        return [t for t in priority if t in matched]

    def _build_radius_plan(self, base_radius: int, has_explicit_demand: bool) -> List[int]:
        start = max(1000, int(base_radius or 5000))
        if has_explicit_demand:
            candidates = [start, max(start, 8000), max(start * 2, 12000), 20000]
        else:
            candidates = [start, max(start, 8000), 12000]

        plan: List[int] = []
        for r in candidates:
            value = min(max(int(r), 1000), 30000)
            if value not in plan:
                plan.append(value)
        return plan
