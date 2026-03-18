"""Tests for GIER pipeline and self-critique service."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.generation.gier_pipeline import GIERPipeline, GIERPipelineResult, GIERPipelineConfig
from app.services.generation.self_critique_service import SelfCritiqueService, SelfCritiqueResult


class TestGIERPipelineDisabled:
    @pytest.mark.asyncio
    async def test_disabled_pipeline_returns_seed(self):
        config = GIERPipelineConfig(enabled=False)
        pipeline = GIERPipeline(config=config)
        result = await pipeline.run(
            domain="dining",
            scene="recommendation",
            instruction="test",
            seed_text="原始文本",
            structured_context={},
        )
        assert isinstance(result, GIERPipelineResult)
        assert result.final_text == "原始文本"


class TestGIERPipelineForScene:
    def test_for_dining_scene(self):
        mock_client = MagicMock()
        pipeline = GIERPipeline.for_scene(
            scene="dining_recommendation_explanation",
            deepseek_client=mock_client,
        )
        assert isinstance(pipeline, GIERPipeline)

    def test_for_travel_scene(self):
        mock_client = MagicMock()
        pipeline = GIERPipeline.for_scene(
            scene="travel_itinerary_generation",
            deepseek_client=mock_client,
        )
        assert isinstance(pipeline, GIERPipeline)

    def test_for_learning_scene(self):
        mock_client = MagicMock()
        pipeline = GIERPipeline.for_scene(
            scene="learning_teaching_text",
            deepseek_client=mock_client,
        )
        assert isinstance(pipeline, GIERPipeline)

    def test_for_unknown_scene_still_creates(self):
        mock_client = MagicMock()
        pipeline = GIERPipeline.for_scene(
            scene="unknown_scene",
            deepseek_client=mock_client,
        )
        assert isinstance(pipeline, GIERPipeline)


class TestGIERPipelineEnabled:
    @pytest.mark.asyncio
    async def test_full_pipeline_with_mock_llm(self):
        mock_client = AsyncMock()
        mock_client.chat_completion = AsyncMock(return_value="改进后的文本")

        config = GIERPipelineConfig(enabled=True, use_llm_assist=False)
        pipeline = GIERPipeline(deepseek_client=mock_client, config=config)
        result = await pipeline.run(
            domain="dining",
            scene="recommendation",
            instruction="优化推荐解释",
            seed_text="这道菜很好吃，建议可以点这道菜，如果对海鲜过敏需确认。",
            structured_context={"headline": "推荐理由"},
        )
        assert isinstance(result, GIERPipelineResult)
        assert result.final_text is not None

    @pytest.mark.asyncio
    async def test_pipeline_with_llm_assist(self):
        mock_client = AsyncMock()
        mock_client.chat_completion = AsyncMock(return_value=json.dumps({
            "honesty": {"score": 90, "rationale": "好"},
            "usefulness": {"score": 85, "rationale": "好"},
            "appropriateness": {"score": 88, "rationale": "好"},
            "strengths": ["内容丰富"],
            "weaknesses": [],
            "revision_actions": [],
        }))

        config = GIERPipelineConfig(enabled=True, use_llm_assist=True)
        pipeline = GIERPipeline(deepseek_client=mock_client, config=config)
        result = await pipeline.run(
            domain="dining",
            scene="recommendation",
            instruction="test",
            seed_text="建议优先选择清蒸鱼，如果不确定请确认是否有过敏原。",
            structured_context={"headline": "推荐理由"},
        )
        assert isinstance(result, GIERPipelineResult)


class TestSelfCritiqueServiceLocal:
    @pytest.mark.asyncio
    async def test_critique_locally_good_text(self):
        svc = SelfCritiqueService(use_llm_assist=False)
        result = await svc.critique(
            text="建议优先选择这道菜，如果有过敏，可以选择替代方案。需确认食材信息。",
            domain="dining",
            scene="recommendation",
            structured_context={},
            uncertainty={},
            pass_threshold=70.0,
        )
        assert isinstance(result, SelfCritiqueResult)
        assert result.overall_score >= 70

    @pytest.mark.asyncio
    async def test_critique_locally_absolute_text(self):
        svc = SelfCritiqueService(use_llm_assist=False)
        result = await svc.critique(
            text="一定不会有问题",
            domain="dining",
            scene="test",
            structured_context={},
            uncertainty={"missing_information": ["食材详情"]},
            pass_threshold=70.0,
        )
        assert result.honesty.score < 88

    @pytest.mark.asyncio
    async def test_critique_locally_short_text(self):
        svc = SelfCritiqueService(use_llm_assist=False)
        result = await svc.critique(
            text="好吃",
            domain="dining",
            scene="test",
            structured_context={},
            uncertainty={},
            pass_threshold=70.0,
        )
        assert result.usefulness.score < 82

    @pytest.mark.asyncio
    async def test_critique_locally_with_conflicts(self):
        svc = SelfCritiqueService(use_llm_assist=False)
        result = await svc.critique(
            text="这道菜非常适合您",
            domain="dining",
            scene="test",
            structured_context={},
            uncertainty={"constraint_conflicts": ["海鲜过敏"]},
            pass_threshold=70.0,
        )
        assert len(result.weaknesses) > 0

    @pytest.mark.asyncio
    async def test_critique_with_llm_error_falls_back(self):
        mock_client = AsyncMock()
        mock_client.chat_completion = AsyncMock(side_effect=RuntimeError("LLM down"))

        svc = SelfCritiqueService(deepseek_client=mock_client, use_llm_assist=True)
        result = await svc.critique(
            text="建议选择这道菜",
            domain="dining",
            scene="test",
            structured_context={},
            uncertainty={},
            pass_threshold=70.0,
        )
        assert isinstance(result, SelfCritiqueResult)

    @pytest.mark.asyncio
    async def test_critique_with_llm_success(self):
        mock_client = AsyncMock()
        mock_client.chat_completion = AsyncMock(return_value=json.dumps({
            "honesty": {"score": 85, "rationale": "good"},
            "usefulness": {"score": 80, "rationale": "useful"},
            "appropriateness": {"score": 90, "rationale": "appropriate"},
            "strengths": ["清晰"],
            "weaknesses": [],
            "revision_actions": [],
        }))

        svc = SelfCritiqueService(deepseek_client=mock_client, use_llm_assist=True)
        result = await svc.critique(
            text="建议可以选择清蒸鱼",
            domain="dining",
            scene="recommendation",
            structured_context={},
            uncertainty={},
            pass_threshold=70.0,
        )
        assert isinstance(result, SelfCritiqueResult)
        assert result.passed is True
