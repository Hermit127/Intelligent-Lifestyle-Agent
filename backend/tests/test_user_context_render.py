"""Tests for UserContextService rendering methods (pure logic, no DB)."""

import pytest
from app.services.user.user_context_service import UserContextService


class TestRenderDiningSnippet:
    def test_minimal(self):
        result = UserContextService._render_dining_snippet(
            profile={}, health={}, daily_status=None,
            dining_history=[], calorie_today=None, rag_context={},
        )
        assert "个性化知识库" in result
        assert "无已知过敏原" in result

    def test_allergies(self):
        result = UserContextService._render_dining_snippet(
            profile={"allergies": ["花生", "海鲜"]},
            health={}, daily_status=None,
            dining_history=[], calorie_today=None, rag_context={},
        )
        assert "花生" in result
        assert "海鲜" in result

    def test_dietary_preferences(self):
        result = UserContextService._render_dining_snippet(
            profile={"dietary_preferences": ["素食"]},
            health={}, daily_status=None,
            dining_history=[], calorie_today=None, rag_context={},
        )
        assert "素食" in result

    def test_health_data(self):
        result = UserContextService._render_dining_snippet(
            profile={},
            health={
                "gender": "male", "age": 30, "height_cm": 175,
                "weight_kg": 70, "activity_level": "moderate",
                "target_calories": 2000,
            },
            daily_status=None,
            dining_history=[], calorie_today=None, rag_context={},
        )
        assert "30岁" in result
        assert "175cm" in result
        assert "70kg" in result
        assert "2000千卡" in result
        assert "moderate" in result

    def test_daily_status(self):
        result = UserContextService._render_dining_snippet(
            profile={}, health={},
            daily_status={
                "status_list": ["训练日"],
                "mood": "开心",
                "energy_level": 8,
                "special_needs": "高蛋白",
            },
            dining_history=[], calorie_today=None, rag_context={},
        )
        assert "训练日" in result
        assert "开心" in result
        assert "8/10" in result
        assert "高蛋白" in result

    def test_calorie_today(self):
        result = UserContextService._render_dining_snippet(
            profile={}, health={}, daily_status=None,
            dining_history=[],
            calorie_today={"total_calories": 800, "target_calories": 2000},
            rag_context={},
        )
        assert "800千卡" in result
        assert "目标2000千卡" in result

    def test_dining_history(self):
        result = UserContextService._render_dining_snippet(
            profile={}, health={}, daily_status=None,
            dining_history=[
                {"date": "2025-05-01", "dishes": ["宫保鸡丁", "米饭"]},
                {"date": "2025-05-02", "dishes": ["沙拉"], "allergy_triggered": ["花生"]},
            ],
            calorie_today=None, rag_context={},
        )
        assert "宫保鸡丁" in result
        assert "花生" in result

    def test_rag_hits(self):
        result = UserContextService._render_dining_snippet(
            profile={}, health={}, daily_status=None,
            dining_history=[], calorie_today=None,
            rag_context={
                "preference_hits": [
                    {"score": 0.9, "content": "用户偏好辣食"},
                ],
                "history_hits": [
                    {"score": 0.8, "content": "上次点了川菜"},
                ],
            },
        )
        assert "偏好辣食" in result
        assert "川菜" in result


class TestRenderTravelSnippet:
    def test_minimal(self):
        result = UserContextService._render_travel_snippet(
            profile={}, health={}, daily_status=None,
            travel_history=[], rag_context={},
        )
        assert "个性化知识库" in result

    def test_allergies_for_travel(self):
        result = UserContextService._render_travel_snippet(
            profile={"allergies": ["海鲜"]},
            health={}, daily_status=None,
            travel_history=[], rag_context={},
        )
        assert "海鲜" in result
        assert "避开" in result

    def test_health_and_activity(self):
        result = UserContextService._render_travel_snippet(
            profile={},
            health={"age": 25, "activity_level": "active"},
            daily_status=None,
            travel_history=[], rag_context={},
        )
        assert "25岁" in result
        assert "活跃" in result

    def test_sedentary_level(self):
        result = UserContextService._render_travel_snippet(
            profile={},
            health={"activity_level": "sedentary"},
            daily_status=None,
            travel_history=[], rag_context={},
        )
        assert "久坐" in result

    def test_daily_status(self):
        result = UserContextService._render_travel_snippet(
            profile={}, health={},
            daily_status={"status_list": ["工作繁忙"]},
            travel_history=[], rag_context={},
        )
        assert "工作繁忙" in result

    def test_travel_history(self):
        result = UserContextService._render_travel_snippet(
            profile={}, health={}, daily_status=None,
            travel_history=[
                {
                    "destination": "杭州",
                    "start_date": "2025-04-01",
                    "end_date": "2025-04-03",
                    "title": "杭州三日游",
                },
            ],
            rag_context={},
        )
        assert "杭州" in result
        assert "2025-04-01" in result

    def test_rag_hits(self):
        result = UserContextService._render_travel_snippet(
            profile={}, health={}, daily_status=None,
            travel_history=[],
            rag_context={
                "preference_hits": [
                    {"score": 0.85, "content": "喜欢自然风光"},
                ],
            },
        )
        assert "自然风光" in result
