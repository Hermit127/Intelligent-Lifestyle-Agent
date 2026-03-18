"""Advanced tests for GIER pipeline: curiosity exploration, LLM-assisted paths, error handling."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.generation.gier_pipeline import GIERPipeline, GIERPipelineConfig
from app.services.generation.self_critique_service import SelfCritiqueResult, SelfCritiqueDimension


def _make_critique(**kwargs) -> SelfCritiqueResult:
    dim = SelfCritiqueDimension(score=80, rationale="ok")
    defaults = dict(
        honesty=dim, usefulness=dim, appropriateness=dim,
        overall_score=80.0, pass_threshold=75.0, passed=True,
    )
    defaults.update(kwargs)
    return SelfCritiqueResult(**defaults)


class TestProbeContext:
    def test_weather_probe(self):
        result = GIERPipeline._probe_context("天气情况如何", {"weather_context": {"temp": 25}})
        assert "天气信息已获取" in result

    def test_allergy_probe(self):
        result = GIERPipeline._probe_context("过敏源检查", {"allergies": ["花生"]})
        assert "过敏源" in result

    def test_budget_probe(self):
        result = GIERPipeline._probe_context("预算是多少", {"budget": 500})
        assert "预算信息" in result

    def test_preference_probe(self):
        result = GIERPipeline._probe_context("用户偏好", {"preferences": ["川菜"]})
        assert "用户偏好" in result

    def test_no_match(self):
        assert GIERPipeline._probe_context("其他问题", {}) is None


class TestBuildLocalDraft:
    def test_with_headline(self):
        result = GIERPipeline._build_local_draft(
            domain="dining", scene="recommendation",
            structured_context={"headline": "推荐", "summary": "好吃"},
            instruction="说明",
        )
        assert "推荐" in result

    def test_without_headline(self):
        result = GIERPipeline._build_local_draft(
            domain="dining", scene="recommendation",
            structured_context={},
            instruction="生成推荐",
        )
        assert "recommendation" in result


class TestExploreLocally:
    def test_with_failed_checks(self):
        result = GIERPipeline._explore_locally(
            structured_context={"failed_checks": ["预算超标", "时间冲突"]},
            draft_text="方案预计3000元",
        )
        assert len(result["constraint_conflicts"]) == 2
        assert len(result["possible_errors"]) >= 1

    def test_with_weather_conditions(self):
        result = GIERPipeline._explore_locally(
            structured_context={"weather_switch_conditions": True},
            draft_text="明天出发",
        )
        assert len(result["verification_needed"]) >= 1

    def test_with_blocked_dishes(self):
        result = GIERPipeline._explore_locally(
            structured_context={"blocked_dishes": ["花生鸡丁"]},
            draft_text="推荐菜品",
        )
        assert any("高风险候选" in v for v in result["verification_needed"])

    def test_with_needs_confirmation(self):
        result = GIERPipeline._explore_locally(
            structured_context={"needs_confirmation_items": ["确认出发日期"]},
            draft_text="行程规划",
        )
        assert "确认出发日期" in result["missing_information"]

    def test_empty_draft(self):
        result = GIERPipeline._explore_locally(
            structured_context={}, draft_text="",
        )
        assert any("没有可供修订" in e for e in result["possible_errors"])


class TestRefineLocally:
    def test_with_conflicts(self):
        result = GIERPipeline._refine_locally(
            draft_text="推荐方案",
            uncertainty={"constraint_conflicts": ["预算超出"]},
        )
        assert "约束冲突" in result

    def test_with_verification(self):
        result = GIERPipeline._refine_locally(
            draft_text="推荐方案",
            uncertainty={"verification_needed": ["确认天气"]},
        )
        assert "核实" in result

    def test_with_missing_info(self):
        result = GIERPipeline._refine_locally(
            draft_text="推荐方案",
            uncertainty={"missing_information": ["出发日期"]},
        )
        assert "缺少" in result

    def test_empty_uncertainty(self):
        result = GIERPipeline._refine_locally(
            draft_text="推荐方案", uncertainty={},
        )
        assert result == "推荐方案"

    def test_with_period_ending(self):
        result = GIERPipeline._refine_locally(
            draft_text="推荐方案。",
            uncertainty={"missing_information": ["日期"]},
        )
        assert result.endswith("。")
        assert "缺少" in result


class TestReviseLocally:
    def test_with_revision_actions(self):
        critique = _make_critique(revision_actions=["添加预算说明"])
        result = GIERPipeline._revise_locally(
            candidate_text="方案如下",
            uncertainty={},
            critique=critique,
        )
        assert "基于当前信息判断" in result

    def test_with_verification_needed(self):
        critique = _make_critique()
        result = GIERPipeline._revise_locally(
            candidate_text="方案如下",
            uncertainty={"verification_needed": ["确认天气"]},
            critique=critique,
        )
        assert "进一步确认" in result

    def test_with_constraint_conflicts(self):
        critique = _make_critique()
        result = GIERPipeline._revise_locally(
            candidate_text="方案如下",
            uncertainty={"constraint_conflicts": ["预算不符"]},
            critique=critique,
        )
        assert "约束冲突" in result

    def test_already_has_suggestion(self):
        critique = _make_critique()
        result = GIERPipeline._revise_locally(
            candidate_text="建议进一步确认天气情况",
            uncertainty={"verification_needed": ["确认天气"]},
            critique=critique,
        )
        assert result.count("进一步确认") >= 1


@pytest.mark.asyncio
class TestCuriosityExploration:
    async def test_curiosity_disabled(self):
        config = GIERPipelineConfig(curiosity_enabled=False)
        pipeline = GIERPipeline.__new__(GIERPipeline)
        pipeline.config = config
        pipeline.deepseek_client = MagicMock()

        result = await pipeline._curiosity_exploration(
            domain="dining", scene="test",
            structured_context={}, uncertainty={"missing_information": ["info"]},
            draft_text="test",
        )
        assert result.total_info_gain == 0

    async def test_curiosity_no_gaps(self):
        config = GIERPipelineConfig(curiosity_enabled=True)
        pipeline = GIERPipeline.__new__(GIERPipeline)
        pipeline.config = config
        pipeline.deepseek_client = MagicMock()

        result = await pipeline._curiosity_exploration(
            domain="dining", scene="test",
            structured_context={}, uncertainty={},
            draft_text="test",
        )
        assert len(result.probes) == 0

    async def test_curiosity_with_context_answer(self):
        config = GIERPipelineConfig(curiosity_enabled=True)
        pipeline = GIERPipeline.__new__(GIERPipeline)
        pipeline.config = config
        pipeline.deepseek_client = MagicMock()

        result = await pipeline._curiosity_exploration(
            domain="dining", scene="test",
            structured_context={"weather_context": {"temp": 25}},
            uncertainty={"missing_information": ["天气情况如何"]},
            draft_text="test",
        )
        assert len(result.probes) == 1
        assert result.probes[0].source == "context"
        assert result.total_info_gain > 0

    async def test_curiosity_with_llm_answer(self):
        config = GIERPipelineConfig(curiosity_enabled=True, use_llm_assist=True)
        pipeline = GIERPipeline.__new__(GIERPipeline)
        pipeline.config = config
        pipeline.deepseek_client = MagicMock()
        pipeline.deepseek_client.chat_completion = AsyncMock(return_value="有答案")

        result = await pipeline._curiosity_exploration(
            domain="dining", scene="test",
            structured_context={},
            uncertainty={"missing_information": ["某些信息"]},
            draft_text="test",
        )
        assert len(result.probes) == 1
        assert result.probes[0].source == "llm"

    async def test_curiosity_llm_unknown(self):
        config = GIERPipelineConfig(curiosity_enabled=True, use_llm_assist=True)
        pipeline = GIERPipeline.__new__(GIERPipeline)
        pipeline.config = config
        pipeline.deepseek_client = MagicMock()
        pipeline.deepseek_client.chat_completion = AsyncMock(return_value="UNKNOWN")

        result = await pipeline._curiosity_exploration(
            domain="dining", scene="test",
            structured_context={},
            uncertainty={"missing_information": ["无法确认"]},
            draft_text="test",
        )
        assert "无法确认" in result.remaining_uncertainties

    async def test_curiosity_llm_exception(self):
        config = GIERPipelineConfig(curiosity_enabled=True, use_llm_assist=True)
        pipeline = GIERPipeline.__new__(GIERPipeline)
        pipeline.config = config
        pipeline.deepseek_client = MagicMock()
        pipeline.deepseek_client.chat_completion = AsyncMock(side_effect=Exception("API error"))

        result = await pipeline._curiosity_exploration(
            domain="dining", scene="test",
            structured_context={},
            uncertainty={"missing_information": ["某些信息"]},
            draft_text="test",
        )
        assert "某些信息" in result.remaining_uncertainties

    async def test_curiosity_no_llm_assist(self):
        config = GIERPipelineConfig(curiosity_enabled=True, use_llm_assist=False)
        pipeline = GIERPipeline.__new__(GIERPipeline)
        pipeline.config = config
        pipeline.deepseek_client = MagicMock()

        result = await pipeline._curiosity_exploration(
            domain="dining", scene="test",
            structured_context={},
            uncertainty={"missing_information": ["something"]},
            draft_text="test",
        )
        assert "something" in result.remaining_uncertainties


@pytest.mark.asyncio
class TestGIERPipelineError:
    async def test_fail_open_returns_fallback(self):
        config = GIERPipelineConfig(fail_open=True, use_llm_assist=False)
        pipeline = GIERPipeline.__new__(GIERPipeline)
        pipeline.config = config
        pipeline.deepseek_client = MagicMock()

        pipeline.critique_service = MagicMock()
        pipeline.critique_service.critique = AsyncMock(side_effect=Exception("boom"))

        result = await pipeline.run(
            domain="dining", scene="test",
            instruction="test", seed_text="fallback text",
            structured_context={},
        )

        assert result.enabled is True
        assert result.final_text == "fallback text"
        assert result.passed is False


@pytest.mark.asyncio
class TestDraftGeneration:
    async def test_with_seed_text(self):
        config = GIERPipelineConfig()
        pipeline = GIERPipeline.__new__(GIERPipeline)
        pipeline.config = config
        pipeline.deepseek_client = MagicMock()

        result = await pipeline._draft_generation(
            domain="dining", scene="test",
            structured_context={}, instruction="test",
            seed_text="  种子文本  ", draft_prompt=None,
        )
        assert result == "种子文本"

    async def test_with_llm_draft(self):
        config = GIERPipelineConfig(use_llm_assist=True)
        pipeline = GIERPipeline.__new__(GIERPipeline)
        pipeline.config = config
        pipeline.deepseek_client = MagicMock()
        pipeline.deepseek_client.chat_completion = AsyncMock(return_value="LLM生成文本")

        result = await pipeline._draft_generation(
            domain="dining", scene="test",
            structured_context={}, instruction="test",
            seed_text=None, draft_prompt="请生成推荐文本",
        )
        assert result == "LLM生成文本"

    async def test_local_draft_fallback(self):
        config = GIERPipelineConfig(use_llm_assist=False)
        pipeline = GIERPipeline.__new__(GIERPipeline)
        pipeline.config = config
        pipeline.deepseek_client = MagicMock()

        result = await pipeline._draft_generation(
            domain="dining", scene="recommendation",
            structured_context={"headline": "标题"},
            instruction="说明",
            seed_text=None, draft_prompt=None,
        )
        assert "标题" in result
