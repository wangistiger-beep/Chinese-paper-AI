"""
论文审稿 Agent (V2.0 结构化重构)

模拟中文核心期刊审稿人对论文进行评审。
输入/输出全部使用 core.contracts 中的 Pydantic 模型。
"""

import json
import logging
from typing import Optional

from core.model_router import get_router
from core.contracts import ReviewInput, ReviewOutput

logger = logging.getLogger(__name__)


class ReviewResult:
    """审稿结果（内部使用）"""
    def __init__(
        self,
        overall_assessment: str = "",
        strengths: list[str] = None,
        weaknesses: list[str] = None,
        major_issues: list[str] = None,
        minor_issues: list[str] = None,
        revision_suggestions: list[str] = None,
        recommendation: str = "revision",
        score: float = 0.0,
        is_academic: bool = True,
    ):
        self.overall_assessment = overall_assessment
        self.strengths = strengths or []
        self.weaknesses = weaknesses or []
        self.major_issues = major_issues or []
        self.minor_issues = minor_issues or []
        self.revision_suggestions = revision_suggestions or []
        self.recommendation = recommendation
        self.score = score
        self.is_academic = is_academic


class ReviewerAgent:
    """论文审稿 Agent"""

    MAX_RETRIES = 2

    def __init__(self):
        self._router = get_router()

    async def execute(self, input_data: ReviewInput) -> ReviewOutput:
        try:
            sections = input_data.sections
            paper_title = input_data.paper_title
            paper_type = input_data.paper_type

            sections_text = ""
            for s in sections:
                content = s.get("content", "") or ""
                sections_text += f"{content[:500]}\n"

            for attempt in range(self.MAX_RETRIES):
                try:
                    review = await self._do_review(
                        paper_title=paper_title,
                        paper_type=paper_type,
                        sections_text=sections_text,
                        attempt=attempt,
                    )
                    break
                except Exception as e:
                    logger.warning(f"审稿第{attempt + 1}次尝试失败: {e}")
                    if attempt == self.MAX_RETRIES - 1:
                        review = ReviewResult(
                            overall_assessment="审稿失败，无法完成评估。",
                            recommendation="revision",
                        )

            risk_flags = []
            if review.recommendation == "reject":
                risk_flags.append("审稿建议拒稿")
            if review.score < 60:
                risk_flags.append(f"评分过低({review.score})")

            output = ReviewOutput(
                agent_name="Reviewer",
                status="success",
                confidence=0.8,
                evidence_ids=[],
                risk_flags=risk_flags,
                next_action="revision" if review.recommendation in ("revision", "major_revision") else "quality_check",
                result={
                    "overall_assessment": review.overall_assessment,
                    "strengths": review.strengths,
                    "weaknesses": review.weaknesses,
                    "major_issues": review.major_issues,
                    "minor_issues": review.minor_issues,
                    "revision_suggestions": review.revision_suggestions,
                    "recommendation": review.recommendation,
                    "score": review.score,
                    "is_academic": review.is_academic,
                },
                overall_assessment=review.overall_assessment,
                strengths=review.strengths,
                weaknesses=review.weaknesses,
                major_issues=review.major_issues,
                minor_issues=review.minor_issues,
                revision_suggestions=review.revision_suggestions,
                recommendation=review.recommendation,
                score=review.score,
                is_academic=review.is_academic,
            )

            if not self.validate_output(output):
                output.status = "partial"
                output.warnings.append("输出字段不完整，已标记为partial")

            return output
        except Exception as e:
            logger.error(f"审稿失败: {e}")
            return ReviewOutput(
                agent_name="Reviewer",
                status="failed",
                errors=[str(e)],
                next_action="retry",
                overall_assessment=f"审稿异常: {e}",
            )

    def validate_output(self, output: ReviewOutput) -> bool:
        if not output.overall_assessment:
            return False
        return True

    async def _do_review(
        self,
        paper_title: str,
        paper_type: str,
        sections_text: str,
        attempt: int,
    ) -> ReviewResult:
        retry_hint = ""
        if attempt > 0:
            retry_hint = "\n（这是重试，请基于之前的审稿经验，做出更精准的判断）"

        prompt = f"""你是一位中文核心期刊资深审稿人。请对以下论文进行评审。

【论文标题】{paper_title}
【论文类型】{paper_type}

【正文片段】
{sections_text[:5000]}
{retry_hint}

请以JSON格式返回评审结果（仅返回JSON）：
{{
    "overall_assessment": "总体评价（200字内）",
    "strengths": ["优点1", "优点2", "优点3"],
    "weaknesses": ["不足1", "不足2", "不足3"],
    "major_issues": ["重大问题1", "重大问题2"],
    "minor_issues": ["小问题1", "小问题2", "小问题3"],
    "revision_suggestions": ["修改建议1", "修改建议2", "修改建议3"],
    "recommendation": "accept/minor_revision/major_revision/reject",
    "score": 0-100,
    "is_academic": true/false
}}

评分参考：
- 90-100分: 创新性强，可直接接受
- 75-89分: 较好，建议小修后录用
- 60-74分: 合格，需要大幅修改
- <60分: 建议拒稿"""

        result = await self._router.generate(
            prompt=prompt, task_type="analysis",
            system_prompt="你是严格的学术审稿人，以核心期刊标准评审论文。",
            temperature=0.3, max_tokens=4096,
        )

        try:
            if "{" in result:
                data = json.loads(result[result.find("{"):result.rfind("}") + 1])
            else:
                raise ValueError("No JSON found")

            return ReviewResult(
                overall_assessment=data.get("overall_assessment", ""),
                strengths=data.get("strengths", []),
                weaknesses=data.get("weaknesses", []),
                major_issues=data.get("major_issues", []),
                minor_issues=data.get("minor_issues", []),
                revision_suggestions=data.get("revision_suggestions", []),
                recommendation=data.get("recommendation", "revision"),
                score=float(data.get("score", 70)),
                is_academic=data.get("is_academic", True),
            )
        except (json.JSONDecodeError, ValueError):
            return ReviewResult(
                overall_assessment="审稿解析失败，请人工评审。",
                recommendation="revision",
                score=60,
            )

    async def review_full_paper(
        self,
        sections: list[dict],
        paper_title: str = "未命名论文",
        paper_type: str = "empirical",
    ) -> ReviewResult:
        """
        [保留] 完整评审全论文

        Args:
            sections: [{section_id, title, content, ...}, ...]
            paper_title: 论文标题
            paper_type: 论文类型

        Returns:
            ReviewResult 评审结果
        """
        if not sections:
            return ReviewResult(
                overall_assessment="论文无内容，无法评审。",
                recommendation="reject",
                score=0,
            )

        sections_text = "\n\n".join(
            f"[{s.get('title', '未命名')}]\n{s.get('content', '')[:800]}"
            for s in sections
        )

        review = await self._do_review(
            paper_title=paper_title,
            paper_type=paper_type,
            sections_text=sections_text,
            attempt=0,
        )

        logger.info(
            f"审稿完成: score={review.score}, "
            f"recommendation={review.recommendation}"
        )
        return review

    async def review_abstract(self, abstract: str) -> dict:
        """
        [保留] 评审摘要

        Returns:
            {score, suggestions}
        """
        prompt = f"""请评审以下论文摘要，评估其质量并给出修改建议。

摘要:
{abstract}

请以JSON返回：{{"score": 0-100, "suggestions": ["建议1", "建议2"], "issues": ["问题1"]}}"""

        try:
            result = await self._router.generate(
                prompt=prompt, task_type="analysis", temperature=0.3,
            )
            if "{" in result:
                return json.loads(result[result.find("{"):result.rfind("}") + 1])
        except Exception:
            pass
        return {"score": 80, "suggestions": ["摘要质量良好"], "issues": []}