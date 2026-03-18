import pytest

from app.services.generation.gier_pipeline import GIERPipeline, GIERPipelineConfig


@pytest.mark.asyncio
async def test_gier_pipeline_runs_critique_and_revision_locally():
    pipeline = GIERPipeline(
        config=GIERPipelineConfig(
            enabled=True,
            use_llm_assist=False,
            max_revision_rounds=1,
            min_pass_threshold=80,
            fail_open=True,
        )
    )

    result = await pipeline.run(
        domain="travel",
        scene="travel_final_plan",
        instruction="生成旅行最终摘要",
        seed_text="这个方案完全没问题。",
        structured_context={
            "needs_confirmation_items": ["景点开放时间", "实时天气"],
            "failed_checks": ["weather_conflict"],
        },
    )

    stage_names = [stage.stage for stage in result.stages]
    assert result.enabled is True
    assert "draft_generation" in stage_names
    assert "uncertainty_exploration" in stage_names
    assert "candidate_refinement" in stage_names
    assert "self_critique" in stage_names
    assert "final_revision" in stage_names
    assert result.revision_rounds_used >= 1
    assert "基于当前信息判断" in result.final_text or "建议进一步确认" in result.final_text


@pytest.mark.asyncio
async def test_gier_pipeline_can_be_disabled():
    pipeline = GIERPipeline(
        config=GIERPipelineConfig(
            enabled=False,
            use_llm_assist=False,
            max_revision_rounds=1,
            min_pass_threshold=80,
            fail_open=True,
        )
    )

    result = await pipeline.run(
        domain="dining",
        scene="dining_recommendation_explanation",
        instruction="生成餐饮推荐解释",
        seed_text="优先推荐清淡菜品。",
        structured_context={},
    )

    assert result.enabled is False
    assert result.final_text == "优先推荐清淡菜品。"
    assert result.stages[0].metadata["bypassed"] is True
