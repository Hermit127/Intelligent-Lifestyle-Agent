"""
用户上下文服务 (RAG-like)
聚合用户个人资料、历史记录、每日状态等，生成结构化上下文注入 AI 提示词。
"""
from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict, List, Optional

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, DailyStatusRecord
from app.models.dining import MenuAnalysis
from app.models.travel import TravelPlan
from app.models.calorie_tracking import DailyCalorieRecord
from app.services.rag.retriever import PreferenceRetriever


class UserContextService:
    """构建用户个性化上下文，用于增强 AI 推理质量。"""

    # ------------------------------------------------------------------
    # 公共入口
    # ------------------------------------------------------------------

    @staticmethod
    async def build_dining_context(
        user_id: int,
        db: AsyncSession,
        query_text: Optional[str] = None,
    ) -> Dict[str, Any]:
        """为餐饮分析构建完整用户上下文。

        Returns:
            {
                "profile": {...},       # 基础档案
                "health": {...},        # 健康数据
                "daily_status": {...},  # 今日状态
                "dining_history": [...],# 近期用餐记录
                "calorie_today": {...}, # 今日卡路里摄入
                "prompt_snippet": str,  # 可直接拼入 system prompt 的文本
            }
        """
        user = await UserContextService._get_user(user_id, db)
        if not user:
            return {"prompt_snippet": ""}

        profile = UserContextService._extract_profile(user)
        health = UserContextService._extract_health(user)
        daily_status = await UserContextService._get_today_status(user_id, db)
        dining_history = await UserContextService._get_recent_dining(user_id, db, limit=5)
        calorie_today = await UserContextService._get_today_calories(user_id, db)
        rag_context = await PreferenceRetriever().retrieve(
            user_id=user_id,
            db=db,
            query_text=query_text or "dining preferences and history",
            domain="dining",
        )

        snippet = UserContextService._render_dining_snippet(
            profile, health, daily_status, dining_history, calorie_today, rag_context,
        )

        return {
            "profile": profile,
            "health": health,
            "daily_status": daily_status,
            "dining_history": dining_history,
            "calorie_today": calorie_today,
            "retrieval_hits": rag_context,
            "resolved_constraints": rag_context.get("resolved_constraints", []),
            "prompt_snippet": snippet,
        }

    @staticmethod
    async def build_travel_context(
        user_id: int,
        db: AsyncSession,
        query_text: Optional[str] = None,
    ) -> Dict[str, Any]:
        """为旅游规划构建完整用户上下文。

        Returns:
            {
                "profile": {...},
                "health": {...},
                "daily_status": {...},
                "travel_history": [...],
                "prompt_snippet": str,
            }
        """
        user = await UserContextService._get_user(user_id, db)
        if not user:
            return {"prompt_snippet": ""}

        profile = UserContextService._extract_profile(user)
        health = UserContextService._extract_health(user)
        daily_status = await UserContextService._get_today_status(user_id, db)
        travel_history = await UserContextService._get_recent_travel(user_id, db, limit=5)
        dining_history = await UserContextService._get_recent_dining(user_id, db, limit=5)
        calorie_today = await UserContextService._get_today_calories(user_id, db)
        rag_context = await PreferenceRetriever().retrieve(
            user_id=user_id,
            db=db,
            query_text=query_text or "travel preferences and history",
            domain="travel",
        )

        snippet = UserContextService._render_travel_snippet(
            profile, health, daily_status, travel_history, rag_context,
        )

        return {
            "profile": profile,
            "health": health,
            "daily_status": daily_status,
            "travel_history": travel_history,
            "dining_history": dining_history,
            "calorie_today": calorie_today,
            "retrieval_hits": rag_context,
            "resolved_constraints": rag_context.get("resolved_constraints", []),
            "prompt_snippet": snippet,
        }

    # ------------------------------------------------------------------
    # 私有：数据提取
    # ------------------------------------------------------------------

    @staticmethod
    async def _get_user(user_id: int, db: AsyncSession) -> Optional[User]:
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    @staticmethod
    def _extract_profile(user: User) -> Dict[str, Any]:
        def _json_list(raw_value: Any) -> List[str]:
            if not raw_value:
                return []
            if isinstance(raw_value, list):
                return raw_value
            try:
                value = json.loads(raw_value)
                return value if isinstance(value, list) else []
            except (json.JSONDecodeError, TypeError):
                return []

        return {
            "nickname": user.nickname or user.username,
            "allergies": _json_list(user.allergies),
            "dietary_preferences": _json_list(user.dietary_preferences),
            "health_goals": _json_list(getattr(user, "health_goals", None)),
            "medical_restrictions": _json_list(getattr(user, "medical_restrictions", None)),
            "forbidden_foods": _json_list(getattr(user, "forbidden_foods", None)),
        }

    @staticmethod
    def _extract_health(user: User) -> Dict[str, Any]:
        age = None
        if user.birth_date:
            today = date.today()
            age = today.year - user.birth_date.year - (
                (today.month, today.day) < (user.birth_date.month, user.birth_date.day)
            )
        profile = UserContextService._extract_profile(user)

        return {
            "height_cm": user.height_cm,
            "weight_kg": user.weight_kg,
            "gender": user.gender,
            "age": age,
            "activity_level": user.activity_level,
            "target_calories": user.target_calories,
            "health_goals": profile.get("health_goals") or [],
            "medical_restrictions": profile.get("medical_restrictions") or [],
            "forbidden_foods": profile.get("forbidden_foods") or [],
        }

    @staticmethod
    async def _get_today_status(
        user_id: int, db: AsyncSession,
    ) -> Optional[Dict[str, Any]]:
        today = date.today()
        result = await db.execute(
            select(DailyStatusRecord)
            .where(
                DailyStatusRecord.user_id == user_id,
                DailyStatusRecord.date == today,
            )
            .order_by(desc(DailyStatusRecord.created_at))
            .limit(1)
        )
        rec = result.scalar_one_or_none()
        if not rec:
            return None

        status_list: List[str] = []
        if rec.status_list:
            try:
                status_list = json.loads(rec.status_list)
            except (json.JSONDecodeError, TypeError):
                pass

        return {
            "status_list": status_list,
            "mood": rec.mood,
            "energy_level": rec.energy_level,
            "special_needs": rec.special_needs,
        }

    @staticmethod
    async def _get_recent_dining(
        user_id: int, db: AsyncSession, limit: int = 5,
    ) -> List[Dict[str, Any]]:
        result = await db.execute(
            select(MenuAnalysis)
            .where(MenuAnalysis.user_id == user_id)
            .order_by(desc(MenuAnalysis.created_at))
            .limit(limit)
        )
        records = result.scalars().all()
        history: List[Dict[str, Any]] = []
        for rec in records:
            dishes: List[str] = []
            if rec.dishes:
                try:
                    raw = json.loads(rec.dishes)
                    if isinstance(raw, list):
                        dishes = [
                            d.get("name", str(d)) if isinstance(d, dict) else str(d)
                            for d in raw
                        ]
                except (json.JSONDecodeError, TypeError):
                    pass

            warnings: List[str] = []
            if rec.allergy_warnings:
                try:
                    raw_w = json.loads(rec.allergy_warnings)
                    if isinstance(raw_w, list):
                        for w in raw_w:
                            if isinstance(w, dict):
                                warnings.append(w.get("dish_name", ""))
                except (json.JSONDecodeError, TypeError):
                    pass

            history.append({
                "date": rec.created_at.strftime("%Y-%m-%d") if rec.created_at else "",
                "dishes": dishes,
                "allergy_triggered": warnings,
            })
        return history

    @staticmethod
    async def _get_recent_travel(
        user_id: int, db: AsyncSession, limit: int = 5,
    ) -> List[Dict[str, Any]]:
        result = await db.execute(
            select(TravelPlan)
            .where(TravelPlan.user_id == user_id)
            .order_by(desc(TravelPlan.created_at))
            .limit(limit)
        )
        plans = result.scalars().all()
        history: List[Dict[str, Any]] = []
        for p in plans:
            history.append({
                "date": p.created_at.strftime("%Y-%m-%d") if p.created_at else "",
                "destination": p.destination,
                "title": p.title,
                "start_date": str(p.start_date) if p.start_date else None,
                "end_date": str(p.end_date) if p.end_date else None,
            })
        return history

    @staticmethod
    async def _get_today_calories(
        user_id: int, db: AsyncSession,
    ) -> Optional[Dict[str, Any]]:
        today = date.today()
        result = await db.execute(
            select(DailyCalorieRecord)
            .where(
                DailyCalorieRecord.user_id == user_id,
                DailyCalorieRecord.date == today,
            )
            .limit(1)
        )
        rec = result.scalar_one_or_none()
        if not rec:
            return None
        return {
            "total_calories": rec.consumed_calories if hasattr(rec, "consumed_calories") else None,
            "target_calories": rec.target_calories if hasattr(rec, "target_calories") else None,
            "consumed_protein_g": rec.consumed_protein_g if hasattr(rec, "consumed_protein_g") else 0,
            "consumed_carbs_g": rec.consumed_carbs_g if hasattr(rec, "consumed_carbs_g") else 0,
            "consumed_fat_g": rec.consumed_fat_g if hasattr(rec, "consumed_fat_g") else 0,
        }

    # ------------------------------------------------------------------
    # 私有：渲染 prompt 片段
    # ------------------------------------------------------------------

    @staticmethod
    def _render_dining_snippet(
        profile: Dict, health: Dict, daily_status: Optional[Dict],
        dining_history: List[Dict], calorie_today: Optional[Dict],
        rag_context: Dict[str, Any],
    ) -> str:
        lines: List[str] = ["【用户个性化知识库 — 仅用于内部推理，不要原样输出给用户】"]

        # 过敏原
        if profile.get("allergies"):
            lines.append(f"⚠️ 过敏原: {', '.join(profile['allergies'])}")
        else:
            lines.append("⚠️ 过敏原: 无已知过敏原")

        # 饮食偏好
        if profile.get("dietary_preferences"):
            lines.append(f"🍽️ 饮食偏好: {', '.join(profile['dietary_preferences'])}")

        # 健康档案
        health_parts: List[str] = []
        if health.get("gender"):
            health_parts.append(f"性别={health['gender']}")
        if health.get("age"):
            health_parts.append(f"年龄={health['age']}岁")
        if health.get("height_cm"):
            health_parts.append(f"身高={health['height_cm']}cm")
        if health.get("weight_kg"):
            health_parts.append(f"体重={health['weight_kg']}kg")
        if health.get("activity_level"):
            lines.append(f"🏃 活动水平: {health['activity_level']}")
        if health_parts:
            lines.append(f"🩺 身体数据: {', '.join(health_parts)}")
        if health.get("target_calories"):
            lines.append(f"🎯 每日卡路里目标: {health['target_calories']}千卡")

        # 今日状态
        if daily_status and daily_status.get("status_list"):
            lines.append(f"📋 今日状态: {', '.join(daily_status['status_list'])}")
            if daily_status.get("mood"):
                lines.append(f"   心情: {daily_status['mood']}")
            if daily_status.get("energy_level"):
                lines.append(f"   精力: {daily_status['energy_level']}/10")
            if daily_status.get("special_needs"):
                lines.append(f"   特殊需求: {daily_status['special_needs']}")

        # 今日卡路里
        if calorie_today:
            total = calorie_today.get("total_calories")
            target = calorie_today.get("target_calories")
            if total is not None:
                msg = f"🔥 今日已摄入: {total}千卡"
                if target:
                    msg += f" / 目标{target}千卡"
                lines.append(msg)

        # 近期用餐
        if dining_history:
            lines.append("📖 近期用餐记录:")
            for rec in dining_history[:3]:
                dish_str = ", ".join(rec["dishes"][:5]) if rec.get("dishes") else "无记录"
                warn = ""
                if rec.get("allergy_triggered"):
                    warn = f" [⚠️触发过敏: {', '.join(rec['allergy_triggered'])}]"
                lines.append(f"  - {rec.get('date', '?')}: {dish_str}{warn}")

        hits = rag_context.get("preference_hits", [])
        if hits:
            lines.append("🧠 语义检索命中的偏好事实:")
            for hit in hits[:3]:
                lines.append(f"  - ({hit['score']:.3f}) {hit['content']}")
        history_hits = rag_context.get("history_hits", [])
        if history_hits:
            lines.append("📚 语义检索命中的历史案例:")
            for hit in history_hits[:2]:
                lines.append(f"  - ({hit['score']:.3f}) {hit['content']}")

        return "\n".join(lines)

    @staticmethod
    def _render_travel_snippet(
        profile: Dict, health: Dict, daily_status: Optional[Dict],
        travel_history: List[Dict],
        rag_context: Dict[str, Any],
    ) -> str:
        lines: List[str] = ["【用户个性化知识库 — 仅用于内部推理，请据此优化规划】"]

        if profile.get("allergies"):
            lines.append(f"⚠️ 过敏原: {', '.join(profile['allergies'])}（请在餐饮安排中避开）")

        if profile.get("dietary_preferences"):
            lines.append(f"🍽️ 饮食偏好: {', '.join(profile['dietary_preferences'])}")

        # 健康与体力
        health_parts: List[str] = []
        if health.get("age"):
            health_parts.append(f"{health['age']}岁")
        if health.get("activity_level"):
            level_map = {
                "sedentary": "久坐", "light": "轻度活动",
                "moderate": "中等活动", "active": "活跃",
                "very_active": "高强度活动",
            }
            health_parts.append(level_map.get(health["activity_level"], health["activity_level"]))
        if health_parts:
            lines.append(f"🩺 体力参考: {', '.join(health_parts)}")

        if daily_status and daily_status.get("status_list"):
            lines.append(f"📋 今日状态: {', '.join(daily_status['status_list'])}")

        # 旅行历史
        if travel_history:
            lines.append("📖 近期旅行记录（避免推荐重复目的地/景点）:")
            for rec in travel_history[:3]:
                date_range = ""
                if rec.get("start_date") and rec.get("end_date"):
                    date_range = f" ({rec['start_date']}~{rec['end_date']})"
                lines.append(f"  - {rec.get('destination', '?')}{date_range}: {rec.get('title', '')}")

        hits = rag_context.get("preference_hits", [])
        if hits:
            lines.append("🧠 语义检索命中的偏好事实:")
            for hit in hits[:3]:
                lines.append(f"  - ({hit['score']:.3f}) {hit['content']}")
        history_hits = rag_context.get("history_hits", [])
        if history_hits:
            lines.append("📚 语义检索命中的历史案例:")
            for hit in history_hits[:2]:
                lines.append(f"  - ({hit['score']:.3f}) {hit['content']}")

        return "\n".join(lines)
