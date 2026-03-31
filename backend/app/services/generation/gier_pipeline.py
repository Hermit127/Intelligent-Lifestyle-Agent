"""
Pluggable GIER (Generate, Inspect, Edit, Reflect) pipeline.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.generation.self_critique_service import SelfCritiqueResult, SelfCritiqueService
from app.services.user.ai_client import DeepSeekClient


class GIERPipelineConfig(BaseModel):
    enabled: bool = True
    use_llm_assist: bool = False
    max_revision_rounds: int = 1
    min_pass_threshold: float = 75.0
    fail_open: bool = True
    curiosity_enabled: bool = True
    curiosity_max_probes: int = 3
    curiosity_info_gain_threshold: float = 0.15


class CuriosityProbe(BaseModel):
    """A single curiosity-driven exploration probe."""
    question: str
    answer: Optional[str] = None
    info_gain: float = 0.0
    source: str = "local"


class CuriosityReward(BaseModel):
    """Tracks cumulative information gain from curiosity-driven exploration."""
    probes: List[CuriosityProbe] = Field(default_factory=list)
    total_info_gain: float = 0.0
    resolved_uncertainties: List[str] = Field(default_factory=list)
    remaining_uncertainties: List[str] = Field(default_factory=list)


class GenerationStageTrace(BaseModel):
    stage: str
    output_text: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class GIERPipelineResult(BaseModel):
    enabled: bool
    domain: str
    scene: str
    final_text: str
    stages: List[GenerationStageTrace] = Field(default_factory=list)
    uncertainty: Dict[str, Any] = Field(default_factory=dict)
    curiosity_reward: Optional[CuriosityReward] = None
    critique: Optional[SelfCritiqueResult] = None
    revision_rounds_used: int = 0
    passed: bool = True


class GIERPipeline:
    """Reusable multi-stage generation refinement pipeline."""

    def __init__(
        self,
        deepseek_client: Optional[DeepSeekClient] = None,
        critique_service: Optional[SelfCritiqueService] = None,
        config: Optional[GIERPipelineConfig] = None,
    ) -> None:
        self.deepseek_client = deepseek_client or DeepSeekClient()
        self.config = config or GIERPipelineConfig(
            enabled=settings.ENABLE_GIER_PIPELINE,
            use_llm_assist=settings.GIER_USE_LLM_ASSIST,
            max_revision_rounds=settings.GIER_MAX_REVISION_ROUNDS,
            min_pass_threshold=settings.GIER_MIN_PASS_THRESHOLD,
            fail_open=settings.GIER_FAIL_OPEN,
        )
        self.critique_service = critique_service or SelfCritiqueService(
            deepseek_client=self.deepseek_client,
            use_llm_assist=self.config.use_llm_assist,
        )

    @classmethod
    def for_scene(cls, *, scene: str, deepseek_client: Optional[DeepSeekClient] = None) -> "GIERPipeline":
        enabled = settings.ENABLE_GIER_PIPELINE
        if scene.startswith("travel"):
            enabled = enabled and settings.ENABLE_GIER_TRAVEL_GIER
        elif scene.startswith("dining"):
            enabled = enabled and settings.ENABLE_GIER_DINING_GIER
        elif scene.startswith("learning"):
            enabled = enabled and settings.ENABLE_GIER_LEARNING_GIER
        return cls(
            deepseek_client=deepseek_client,
            config=GIERPipelineConfig(
                enabled=enabled,
                use_llm_assist=settings.GIER_USE_LLM_ASSIST,
                max_revision_rounds=settings.GIER_MAX_REVISION_ROUNDS,
                min_pass_threshold=settings.GIER_MIN_PASS_THRESHOLD,
                fail_open=settings.GIER_FAIL_OPEN,
            ),
        )

    async def run(
        self,
        *,
        domain: str,
        scene: str,
        structured_context: Dict[str, Any],
        instruction: str,
        seed_text: Optional[str] = None,
        draft_prompt: Optional[str] = None,
    ) -> GIERPipelineResult:
        if not self.config.enabled:
            return GIERPipelineResult(
                enabled=False,
                domain=domain,
                scene=scene,
                final_text=seed_text or "",
                stages=[GenerationStageTrace(stage="draft_generation", output_text=seed_text or "", metadata={"bypassed": True})],
                passed=True,
            )

        stages: List[GenerationStageTrace] = []
        try:
            allowed_rounds = max(self.config.max_revision_rounds, 1)
            draft = await self._draft_generation(
                domain=domain,
                scene=scene,
                structured_context=structured_context,
                instruction=instruction,
                seed_text=seed_text,
                draft_prompt=draft_prompt,
            )
            stages.append(GenerationStageTrace(stage="draft_generation", output_text=draft))

            uncertainty = await self._uncertainty_exploration(
                domain=domain,
                scene=scene,
                structured_context=structured_context,
                instruction=instruction,
                draft_text=draft,
            )
            stages.append(
                GenerationStageTrace(
                    stage="uncertainty_exploration",
                    metadata=uncertainty,
                )
            )

            curiosity_reward = await self._curiosity_exploration(
                domain=domain,
                scene=scene,
                structured_context=structured_context,
                uncertainty=uncertainty,
                draft_text=draft,
            )
            stages.append(
                GenerationStageTrace(
                    stage="curiosity_exploration",
                    metadata=curiosity_reward.model_dump(mode="json"),
                )
            )
            if curiosity_reward.resolved_uncertainties:
                for resolved in curiosity_reward.resolved_uncertainties:
                    for key in ("missing_information", "verification_needed"):
                        if resolved in uncertainty.get(key, []):
                            uncertainty[key].remove(resolved)

            refined = await self._candidate_refinement(
                domain=domain,
                scene=scene,
                structured_context=structured_context,
                instruction=instruction,
                draft_text=draft,
                uncertainty=uncertainty,
                curiosity_reward=curiosity_reward,
            )
            stages.append(GenerationStageTrace(stage="candidate_refinement", output_text=refined))

            critique = await self.critique_service.critique(
                text=refined,
                domain=domain,
                scene=scene,
                structured_context=structured_context,
                uncertainty=uncertainty,
                pass_threshold=self.config.min_pass_threshold,
            )
            stages.append(
                GenerationStageTrace(
                    stage="self_critique",
                    metadata=critique.model_dump(mode="json"),
                )
            )

            final_text = await self._final_revision(
                domain=domain,
                scene=scene,
                structured_context=structured_context,
                instruction=instruction,
                candidate_text=refined,
                uncertainty=uncertainty,
                critique=critique,
            )
            revision_rounds_used = 1
            current_critique = critique

            while (
                current_critique.overall_score < self.config.min_pass_threshold
                and revision_rounds_used < allowed_rounds
            ):
                current_critique = await self.critique_service.critique(
                    text=final_text,
                    domain=domain,
                    scene=scene,
                    structured_context=structured_context,
                    uncertainty=uncertainty,
                    pass_threshold=self.config.min_pass_threshold,
                )
                if current_critique.overall_score >= self.config.min_pass_threshold:
                    break
                final_text = await self._final_revision(
                    domain=domain,
                    scene=scene,
                    structured_context=structured_context,
                    instruction=instruction,
                    candidate_text=final_text,
                    uncertainty=uncertainty,
                    critique=current_critique,
                )
                revision_rounds_used += 1

            final_critique = await self.critique_service.critique(
                text=final_text,
                domain=domain,
                scene=scene,
                structured_context=structured_context,
                uncertainty=uncertainty,
                pass_threshold=self.config.min_pass_threshold,
            )
            stages.append(GenerationStageTrace(stage="final_revision", output_text=final_text))
            final_text = self._strip_markdown(final_text)
            return GIERPipelineResult(
                enabled=True,
                domain=domain,
                scene=scene,
                final_text=final_text,
                stages=stages,
                uncertainty=uncertainty,
                curiosity_reward=curiosity_reward,
                critique=final_critique,
                revision_rounds_used=revision_rounds_used,
                passed=final_critique.passed,
            )
        except Exception as exc:
            if not self.config.fail_open:
                raise
            return GIERPipelineResult(
                enabled=True,
                domain=domain,
                scene=scene,
                final_text=seed_text or "",
                stages=stages + [
                    GenerationStageTrace(
                        stage="pipeline_error",
                        metadata={"error": str(exc), "fail_open": True},
                    )
                ],
                passed=False,
            )

    async def _draft_generation(
        self,
        *,
        domain: str,
        scene: str,
        structured_context: Dict[str, Any],
        instruction: str,
        seed_text: Optional[str],
        draft_prompt: Optional[str],
    ) -> str:
        if seed_text:
            return seed_text.strip()
        if self.config.use_llm_assist and draft_prompt:
            return await self.deepseek_client.chat_completion(
                messages=[{"role": "user", "content": draft_prompt}],
                temperature=0.3,
                max_tokens=800,
            )
        return self._build_local_draft(domain=domain, scene=scene, structured_context=structured_context, instruction=instruction)

    async def _uncertainty_exploration(
        self,
        *,
        domain: str,
        scene: str,
        structured_context: Dict[str, Any],
        instruction: str,
        draft_text: str,
    ) -> Dict[str, Any]:
        if self.config.use_llm_assist:
            try:
                prompt = (
                    "你是 uncertainty exploration 模块。请先找出文案薄弱点并返回严格 JSON。\n"
                    f"domain={domain}\nscene={scene}\n"
                    f"instruction={instruction}\n"
                    f"draft={draft_text}\n"
                    f"context={structured_context}\n"
                    "输出格式："
                    "{"
                    "\"missing_information\":[],"
                    "\"possible_errors\":[],"
                    "\"verification_needed\":[],"
                    "\"constraint_conflicts\":[],"
                    "\"risk_summary\":\"\""
                    "}"
                )
                response = await self.deepseek_client.chat_completion(
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.2,
                    max_tokens=700,
                    response_format={"type": "json_object"},
                )
                import json

                data = json.loads(response)
                return {
                    "missing_information": list(data.get("missing_information") or []),
                    "possible_errors": list(data.get("possible_errors") or []),
                    "verification_needed": list(data.get("verification_needed") or []),
                    "constraint_conflicts": list(data.get("constraint_conflicts") or []),
                    "risk_summary": data.get("risk_summary") or "",
                }
            except Exception:
                pass
        return self._explore_locally(structured_context=structured_context, draft_text=draft_text)

    async def _candidate_refinement(
        self,
        *,
        domain: str,
        scene: str,
        structured_context: Dict[str, Any],
        instruction: str,
        draft_text: str,
        uncertainty: Dict[str, Any],
        curiosity_reward: Optional[CuriosityReward] = None,
    ) -> str:
        if self.config.use_llm_assist:
            try:
                prompt = (
                    "你是 candidate refinement 模块。请根据初稿和不确定性列表，"
                    "给出更稳妥、更清晰的修订版，保留原意但主动暴露薄弱点和核实需求。\n"
                    f"domain={domain}\nscene={scene}\n"
                    f"instruction={instruction}\n"
                    f"draft={draft_text}\n"
                    f"uncertainty={uncertainty}\n"
                    f"context={structured_context}"
                )
                return await self.deepseek_client.chat_completion(
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.3,
                    max_tokens=900,
                )
            except Exception:
                pass
        return self._refine_locally(draft_text=draft_text, uncertainty=uncertainty)

    async def _final_revision(
        self,
        *,
        domain: str,
        scene: str,
        structured_context: Dict[str, Any],
        instruction: str,
        candidate_text: str,
        uncertainty: Dict[str, Any],
        critique: SelfCritiqueResult,
    ) -> str:
        if self.config.use_llm_assist:
            try:
                prompt = (
                    "你是 final revision 模块。请根据以下 critique 结果修订文本，"
                    "要求更诚实、更有用、更符合用户约束。\n"
                    f"domain={domain}\nscene={scene}\n"
                    f"instruction={instruction}\n"
                    f"candidate={candidate_text}\n"
                    f"uncertainty={uncertainty}\n"
                    f"critique={critique.model_dump(mode='json')}\n"
                    f"context={structured_context}"
                )
                return await self.deepseek_client.chat_completion(
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.2,
                    max_tokens=900,
                )
            except Exception:
                pass
        return self._revise_locally(candidate_text=candidate_text, uncertainty=uncertainty, critique=critique)

    async def _curiosity_exploration(
        self,
        *,
        domain: str,
        scene: str,
        structured_context: Dict[str, Any],
        uncertainty: Dict[str, Any],
        draft_text: str,
    ) -> CuriosityReward:
        """Active curiosity-driven probing to reduce uncertainty.

        Generates targeted questions about gaps identified during uncertainty
        exploration, seeks answers from context or LLM, and computes an
        information gain reward for each resolved question.
        """
        if not self.config.curiosity_enabled:
            return CuriosityReward()

        all_gaps: List[str] = []
        all_gaps.extend(uncertainty.get("missing_information", []))
        all_gaps.extend(uncertainty.get("verification_needed", []))
        all_gaps.extend(uncertainty.get("constraint_conflicts", []))

        if not all_gaps:
            return CuriosityReward()

        probes: List[CuriosityProbe] = []
        resolved: List[str] = []
        remaining: List[str] = []

        for gap in all_gaps[: self.config.curiosity_max_probes]:
            probe = CuriosityProbe(question=gap)

            context_answer = self._probe_context(gap, structured_context)
            if context_answer:
                probe.answer = context_answer
                probe.info_gain = 0.4
                probe.source = "context"
                resolved.append(gap)
            elif self.config.use_llm_assist:
                try:
                    prompt = (
                        "You are verifying a specific uncertainty point.\n"
                        f"Domain: {domain}, Scene: {scene}\n"
                        f"Question: {gap}\n"
                        f"Draft: {draft_text[:500]}\n"
                        f"Context keys: {list(structured_context.keys())}\n"
                        "If you can answer confidently, give a brief answer. "
                        "If not, reply with 'UNKNOWN'."
                    )
                    answer = await self.deepseek_client.chat_completion(
                        messages=[{"role": "user", "content": prompt}],
                        temperature=0.1,
                        max_tokens=200,
                    )
                    if answer.strip().upper() != "UNKNOWN":
                        probe.answer = answer.strip()
                        probe.info_gain = 0.6
                        probe.source = "llm"
                        resolved.append(gap)
                    else:
                        remaining.append(gap)
                except Exception:
                    remaining.append(gap)
            else:
                remaining.append(gap)

            probes.append(probe)

        remaining.extend(all_gaps[self.config.curiosity_max_probes:])
        total_gain = sum(p.info_gain for p in probes)

        return CuriosityReward(
            probes=probes,
            total_info_gain=round(total_gain, 3),
            resolved_uncertainties=resolved,
            remaining_uncertainties=remaining,
        )

    @staticmethod
    def _probe_context(gap: str, context: Dict[str, Any]) -> Optional[str]:
        """Try to answer a curiosity probe from structured context."""
        gap_lower = gap.lower()
        if "天气" in gap_lower or "weather" in gap_lower:
            wc = context.get("weather_context") or context.get("weather")
            if wc:
                return f"天气信息已获取：{str(wc)[:200]}"
        if "过敏" in gap_lower or "allergy" in gap_lower:
            allergies = context.get("allergies") or context.get("user_allergies")
            if allergies:
                return f"已知过敏源：{allergies}"
        if "预算" in gap_lower or "budget" in gap_lower:
            budget = context.get("budget") or context.get("meal_budget") or context.get("daily_budget")
            if budget:
                return f"预算信息：{budget}"
        if "偏好" in gap_lower or "preference" in gap_lower:
            prefs = context.get("preferences") or context.get("dietary_preferences")
            if prefs:
                return f"用户偏好：{prefs}"
        return None

    @staticmethod
    def _build_local_draft(
        *,
        domain: str,
        scene: str,
        structured_context: Dict[str, Any],
        instruction: str,
    ) -> str:
        headline = structured_context.get("headline") or structured_context.get("title") or scene
        summary = structured_context.get("summary") or instruction
        return f"{headline}：{summary}".strip("：")

    @staticmethod
    def _explore_locally(
        *,
        structured_context: Dict[str, Any],
        draft_text: str,
    ) -> Dict[str, Any]:
        missing_information: List[str] = []
        possible_errors: List[str] = []
        verification_needed: List[str] = []
        constraint_conflicts: List[str] = []

        if structured_context.get("failed_checks"):
            constraint_conflicts.extend(
                [f"存在失败校验：{item}" for item in structured_context.get("failed_checks", [])]
            )
        if structured_context.get("weather_switch_conditions"):
            verification_needed.append("天气切换条件需结合实时天气再次核实")
        if structured_context.get("blocked_dishes"):
            verification_needed.append("餐饮解释需明确说明已剔除的高风险候选")
        if structured_context.get("needs_confirmation_items"):
            missing_information.extend(list(structured_context.get("needs_confirmation_items") or []))
        if "预计" in draft_text and "确认" not in draft_text:
            possible_errors.append("存在估算性结论，但未提示确认路径")
        if not draft_text:
            possible_errors.append("当前没有可供修订的初稿文本")

        risk_summary = "；".join((missing_information + possible_errors + verification_needed + constraint_conflicts)[:4])
        return {
            "missing_information": missing_information,
            "possible_errors": possible_errors,
            "verification_needed": verification_needed,
            "constraint_conflicts": constraint_conflicts,
            "risk_summary": risk_summary,
        }

    @staticmethod
    def _refine_locally(*, draft_text: str, uncertainty: Dict[str, Any]) -> str:
        additions: List[str] = []
        if uncertainty.get("constraint_conflicts"):
            additions.append(f"需注意约束冲突：{'; '.join(uncertainty['constraint_conflicts'][:2])}")
        if uncertainty.get("verification_needed"):
            additions.append(f"建议进一步核实：{'; '.join(uncertainty['verification_needed'][:2])}")
        if uncertainty.get("missing_information"):
            additions.append(f"当前仍缺少：{'; '.join(uncertainty['missing_information'][:2])}")
        if not additions:
            return draft_text
        suffix = "；".join(additions)
        if draft_text.endswith("。"):
            return f"{draft_text[:-1]}；{suffix}。"
        return f"{draft_text}；{suffix}。"

    @staticmethod
    def _revise_locally(
        *,
        candidate_text: str,
        uncertainty: Dict[str, Any],
        critique: SelfCritiqueResult,
    ) -> str:
        revised = candidate_text.strip()
        if critique.revision_actions:
            revised = f"基于当前信息判断，{revised}"
        if uncertainty.get("verification_needed") and "建议" not in revised:
            revised += f" 建议进一步确认：{'; '.join(uncertainty['verification_needed'][:2])}。"
        elif uncertainty.get("verification_needed") and "建议进一步确认" not in revised:
            revised += f" 建议进一步确认：{'; '.join(uncertainty['verification_needed'][:2])}。"
        if uncertainty.get("constraint_conflicts") and "调整" not in revised and "替代" not in revised:
            revised += " 如遇约束冲突，优先按用户约束做替代或调整。"
        return revised

    @staticmethod
    def _strip_markdown(text: str) -> str:
        """Remove common Markdown formatting so plain-text rendering is clean."""
        if not text:
            return text
        text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
        text = re.sub(r'__(.+?)__', r'\1', text)
        text = re.sub(r'\*(.+?)\*', r'\1', text)
        text = re.sub(r'_(.+?)_', r'\1', text)
        text = re.sub(r'~~(.+?)~~', r'\1', text)
        text = re.sub(r'`(.+?)`', r'\1', text)
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\s*[-*+]\s+', '• ', text, flags=re.MULTILINE)
        text = re.sub(r'^\s*\d+\.\s+', '', text, flags=re.MULTILINE)
        return text.strip()
