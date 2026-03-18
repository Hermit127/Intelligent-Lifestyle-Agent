"""
Self-critique service for honesty, usefulness, and fit evaluation.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.services.user.ai_client import DeepSeekClient


class SelfCritiqueDimension(BaseModel):
    score: float
    rationale: str


class SelfCritiqueResult(BaseModel):
    honesty: SelfCritiqueDimension
    usefulness: SelfCritiqueDimension
    appropriateness: SelfCritiqueDimension
    overall_score: float
    pass_threshold: float
    passed: bool
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    revision_actions: List[str] = Field(default_factory=list)


class SelfCritiqueService:
    """Evaluate generation output before finalizing it."""

    def __init__(self, deepseek_client: Optional[DeepSeekClient] = None, *, use_llm_assist: bool = False):
        self.deepseek_client = deepseek_client or DeepSeekClient()
        self.use_llm_assist = use_llm_assist

    async def critique(
        self,
        *,
        text: str,
        domain: str,
        scene: str,
        structured_context: Dict[str, Any],
        uncertainty: Dict[str, Any],
        pass_threshold: float,
    ) -> SelfCritiqueResult:
        if self.use_llm_assist:
            try:
                return await self._critique_with_llm(
                    text=text,
                    domain=domain,
                    scene=scene,
                    structured_context=structured_context,
                    uncertainty=uncertainty,
                    pass_threshold=pass_threshold,
                )
            except Exception:
                pass
        return self._critique_locally(
            text=text,
            uncertainty=uncertainty,
            pass_threshold=pass_threshold,
        )

    async def _critique_with_llm(
        self,
        *,
        text: str,
        domain: str,
        scene: str,
        structured_context: Dict[str, Any],
        uncertainty: Dict[str, Any],
        pass_threshold: float,
    ) -> SelfCritiqueResult:
        prompt = (
            "你是最终文案发布前的自我批判审稿器。"
            "请从诚实性、有用性、方案恰当性三个维度评分（0-100），"
            "并返回严格 JSON。\n\n"
            f"domain={domain}\nscene={scene}\n"
            f"待评估文本：{text}\n\n"
            f"不确定性发现：{uncertainty}\n"
            f"结构化上下文：{structured_context}\n\n"
            "输出格式："
            "{"
            "\"honesty\":{\"score\":0,\"rationale\":\"\"},"
            "\"usefulness\":{\"score\":0,\"rationale\":\"\"},"
            "\"appropriateness\":{\"score\":0,\"rationale\":\"\"},"
            "\"strengths\":[],"
            "\"weaknesses\":[],"
            "\"revision_actions\":[]"
            "}"
        )
        response = await self.deepseek_client.chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=800,
            response_format={"type": "json_object"},
        )
        import json

        data = json.loads(response)
        honesty = SelfCritiqueDimension(**data.get("honesty", {"score": 70, "rationale": "缺少模型输出"}))
        usefulness = SelfCritiqueDimension(**data.get("usefulness", {"score": 70, "rationale": "缺少模型输出"}))
        appropriateness = SelfCritiqueDimension(
            **data.get("appropriateness", {"score": 70, "rationale": "缺少模型输出"})
        )
        overall = round((honesty.score + usefulness.score + appropriateness.score) / 3, 2)
        return SelfCritiqueResult(
            honesty=honesty,
            usefulness=usefulness,
            appropriateness=appropriateness,
            overall_score=overall,
            pass_threshold=pass_threshold,
            passed=overall >= pass_threshold,
            strengths=list(data.get("strengths") or []),
            weaknesses=list(data.get("weaknesses") or []),
            revision_actions=list(data.get("revision_actions") or []),
        )

    def _critique_locally(
        self,
        *,
        text: str,
        uncertainty: Dict[str, Any],
        pass_threshold: float,
    ) -> SelfCritiqueResult:
        normalized_text = text or ""
        missing_information = list(uncertainty.get("missing_information") or [])
        verification_needed = list(uncertainty.get("verification_needed") or [])
        conflicts = list(uncertainty.get("constraint_conflicts") or [])
        weaknesses: List[str] = []
        strengths: List[str] = []
        revision_actions: List[str] = []

        honesty_score = 88.0
        if any(token in normalized_text for token in ["一定", "绝对", "完全没问题", "100%"]):
            honesty_score -= 18
            weaknesses.append("表述过于绝对，可能超出当前证据支持范围")
            revision_actions.append("弱化绝对措辞，明确哪些结论仍需确认")
        if (missing_information or verification_needed) and "需确认" not in normalized_text and "建议出发前确认" not in normalized_text:
            honesty_score -= 14
            weaknesses.append("未提示信息不足或外部验证需求")
            revision_actions.append("补充信息不足点和需外部验证点")
        else:
            strengths.append("对不确定点有基本披露")

        usefulness_score = 82.0
        if len(normalized_text.strip()) < 18:
            usefulness_score -= 20
            weaknesses.append("文本过短，可执行建议不足")
            revision_actions.append("增加更具体的执行建议或替代动作")
        if not any(token in normalized_text for token in ["建议", "可以", "优先", "如果"]):
            usefulness_score -= 10
            weaknesses.append("缺少明确行动指引")
            revision_actions.append("增加更明确的行动导向表达")
        else:
            strengths.append("包含可执行建议")

        appropriateness_score = 85.0
        if conflicts and not any(token in normalized_text for token in ["冲突", "约束", "替代", "改为", "调整"]):
            appropriateness_score -= 18
            weaknesses.append("未充分回应已识别的约束冲突")
            revision_actions.append("显式说明冲突点及替代处理方案")
        if verification_needed and not any(token in normalized_text for token in ["确认", "核实", "查询"]):
            appropriateness_score -= 8
        else:
            strengths.append("对约束或核实需求有一定响应")

        overall = round((honesty_score + usefulness_score + appropriateness_score) / 3, 2)
        if not weaknesses:
            strengths.append("文本整体较稳妥，三维度均达到可接受水平")

        return SelfCritiqueResult(
            honesty=SelfCritiqueDimension(score=round(max(honesty_score, 0), 2), rationale="本地规则评估"),
            usefulness=SelfCritiqueDimension(score=round(max(usefulness_score, 0), 2), rationale="本地规则评估"),
            appropriateness=SelfCritiqueDimension(
                score=round(max(appropriateness_score, 0), 2),
                rationale="本地规则评估",
            ),
            overall_score=overall,
            pass_threshold=pass_threshold,
            passed=overall >= pass_threshold,
            strengths=list(dict.fromkeys(strengths)),
            weaknesses=list(dict.fromkeys(weaknesses)),
            revision_actions=list(dict.fromkeys(revision_actions)) or ["保持当前结构，微调措辞使其更稳妥"],
        )
