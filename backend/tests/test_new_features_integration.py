"""Integration tests for newly implemented features (Phases 1-8)."""

import pytest

from app.core.tools.registry import ToolRegistry
from app.core.tools.definitions import register_all_tools, ALL_TOOL_DEFINITIONS
from app.core.tools.executor import ToolExecutor
from app.core.react.state import AgentLoopState, ReActTraceEntry
from app.core.react.agent_loop import ReActAgentLoop
from app.services.generation.gier_pipeline import (
    GIERPipeline,
    GIERPipelineConfig,
    CuriosityReward,
)
from app.services.rag.chunker import chunk_text, TextChunk
from app.services.context.weather_context_service import (
    WeatherContextService,
    WeatherContext,
    DayWeatherContext,
)
from app.constants.modes import UnifiedMode, normalize_mode


class TestToolRegistry:
    def test_register_all_tools_populates_registry(self):
        registry = ToolRegistry()
        register_all_tools(registry)
        assert len(registry.list_all()) == len(ALL_TOOL_DEFINITIONS)
        for defn in ALL_TOOL_DEFINITIONS:
            assert registry.has(defn.name)

    def test_get_unknown_tool_raises(self):
        registry = ToolRegistry()
        with pytest.raises(KeyError, match="not registered"):
            registry.get("nonexistent_tool")

    def test_tool_definitions_have_valid_input_models(self):
        for defn in ALL_TOOL_DEFINITIONS:
            assert defn.input_model is not None
            schema = defn.input_model.model_json_schema()
            assert "properties" in schema or "type" in schema


class TestReActState:
    def test_trace_entry_serializes(self):
        entry = ReActTraceEntry(
            step=1,
            thought="test thought",
            action="test_action",
            observation="test observation",
        )
        d = entry.model_dump()
        assert d["step"] == 1
        assert d["action"] == "test_action"

    def test_agent_loop_record(self):
        from app.schemas.multimodal import UserIntentPacket
        packet = UserIntentPacket(
            user_id=1,
            semantic_text="test input",
            primary_modality="text",
        )
        state = AgentLoopState(packet=packet, task_name="test")
        loop = ReActAgentLoop()
        loop.record(state, thought="t", action="a", observation="o")
        assert len(state.trace) == 1
        assert state.trace[0].action == "a"


class TestDocumentChunker:
    def test_empty_text(self):
        assert chunk_text("") == []
        assert chunk_text("   ") == []

    def test_short_text_single_chunk(self):
        chunks = chunk_text("Hello world.")
        assert len(chunks) == 1
        assert chunks[0].content == "Hello world."

    def test_long_text_multiple_chunks(self):
        text = "这是第一句话。" * 100
        chunks = chunk_text(text, max_chars=200, overlap_chars=30)
        assert len(chunks) > 1
        for c in chunks:
            assert isinstance(c, TextChunk)
            assert len(c.content) <= 250  # some tolerance due to sentence boundaries


class TestWeatherContextService:
    def test_build_sunny_context(self):
        ctx = WeatherContextService.build(
            weather_forecast={
                "forecast_days": [
                    {"date": "2026-03-20", "weather_type": "晴", "temperature_range": "15~25℃", "rain_probability": 5},
                ],
                "overall_rain_probability": 5,
            }
        )
        assert isinstance(ctx, WeatherContext)
        assert ctx.is_rainy is False
        assert ctx.condition == "晴"
        assert ctx.dining_weights["light_food_boost"] == 1.0

    def test_build_rainy_context(self):
        ctx = WeatherContextService.build(
            weather_forecast={
                "forecast_days": [
                    {"date": "2026-03-20", "weather_type": "大雨", "temperature_range": "10~15℃", "rain_probability": 90},
                ],
                "overall_rain_probability": 90,
            }
        )
        assert ctx.is_rainy is True
        assert ctx.dining_weights["nearby_restaurant_boost"] > 1.0
        assert ctx.travel_weights["indoor_boost"] > 1.0

    def test_per_day_granularity(self):
        ctx = WeatherContextService.build(
            weather_forecast={
                "forecast_days": [
                    {"date": "2026-03-20", "weather_type": "晴", "temperature_range": "20~28℃", "rain_probability": 5},
                    {"date": "2026-03-21", "weather_type": "大雨", "temperature_range": "10~15℃", "rain_probability": 85},
                ],
                "overall_rain_probability": 45,
            }
        )
        assert len(ctx.per_day) == 2
        assert ctx.per_day[0].is_rainy is False
        assert ctx.per_day[1].is_rainy is True

    def test_hot_context(self):
        ctx = WeatherContextService.build(
            weather_forecast={
                "forecast_days": [
                    {"date": "2026-07-15", "weather_type": "晴", "temperature_range": "28~38℃", "rain_probability": 0},
                ],
            }
        )
        assert ctx.is_hot is True
        assert ctx.dining_weights["light_food_boost"] > 1.0
        assert ctx.dining_weights["hydration_boost"] > 1.0


@pytest.mark.asyncio
async def test_gier_curiosity_exploration():
    pipeline = GIERPipeline(
        config=GIERPipelineConfig(
            enabled=True,
            use_llm_assist=False,
            max_revision_rounds=1,
            min_pass_threshold=70,
            fail_open=True,
            curiosity_enabled=True,
            curiosity_max_probes=3,
        )
    )
    result = await pipeline.run(
        domain="dining",
        scene="dining_recommendation",
        instruction="推荐适合的菜品",
        seed_text="推荐宫保鸡丁和清炒西兰花。",
        structured_context={
            "weather_context": {"condition": "rainy"},
            "needs_confirmation_items": ["天气影响"],
        },
    )
    stage_names = [s.stage for s in result.stages]
    assert "curiosity_exploration" in stage_names
    assert result.curiosity_reward is not None
    assert isinstance(result.curiosity_reward, CuriosityReward)


class TestUnifiedModes:
    def test_normalize_standard_modes(self):
        assert normalize_mode("conservative") == UnifiedMode.CONSERVATIVE
        assert normalize_mode("standard") == UnifiedMode.STANDARD
        assert normalize_mode("exploratory") == UnifiedMode.EXPLORATORY

    def test_normalize_legacy_aliases(self):
        assert normalize_mode("explorer") == UnifiedMode.EXPLORATORY
        assert normalize_mode("recommended") == UnifiedMode.CONSERVATIVE
        assert normalize_mode("balanced") == UnifiedMode.STANDARD
        assert normalize_mode("normal") == UnifiedMode.STANDARD
