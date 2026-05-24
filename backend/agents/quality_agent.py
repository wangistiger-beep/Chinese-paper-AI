"""
论文质量评估 Agent (V2.0 结构化重构)

系统性评估论文的多个维度质量，输出结构化评分。
输入/输出全部使用 core.contracts 中的 Pydantic 模型。
"""

import json
import logging
from typing import Optional

from core.model_router import get_router
from core.contracts import QualityInput, QualityOutput

logger = logging.getLogger(__name__)


class QualityCheckResult:
    """质量检查结果（内部使用）"""
    def __init__(
        self,
        sections: list[dict] = None,
        reference_count: int = 0,
        word_count: int = 0,
    ):
        self.sections = sections or []
        self.reference_count = reference_count
        self.word_count = word_count
        self.academic_depth_score = 0
        self.logic_score = 0
        self.innovation_score = 0
        self.language_score = 0
        self.citation_score = 0
        self.structure_score = 0
        self.overall_score = 0
        self.academic_depth_issues: list[str] = []
        self.logic_issues: list[str] = []
        self.innovation_issues: list[str] = []
        self.language_issues: list[str] = []
        self.citation_issues: list[str] = []
        self.structure_issues: list[str] = []
        self.summary: str = ""
        self.grade: str = "未评级"


class QualityAgent:
    """论文质量评估 Agent"""

    MAX_RETRIES = 2
    DIMENSION_WEIGHTS = {
        "academic_depth": 0.25,
        "logic": 0.20,
        "innovation": 0.20,
        "language": 0.15,
        "citation": 0.15,
        "structure": 0.05,
    }

    def __init__(self):
        self._router = get_router()

    async def execute(self, input_data: QualityInput) -> QualityOutput:
        try:
            sections = input_data.sections
            paper_title = input_data.paper_title
            reference_count = input_data.reference_count
            word_count = input_data.word_count

            for attempt in range(self.MAX_RETRIES):
                try:
                    result = await self._do_quality_check(
                        sections=sections,
                        paper_title=paper_title,
                        reference_count=reference_count,
                        word_count=word_count,
                        attempt=attempt,
                    )
                    break
                except Exception as e:
                    logger.warning(f"质量评估第{attempt + 1}次尝试失败: {e}")
                    if attempt == self.MAX_RETRIES - 1:
                        result = self._default_quality_result(sections, reference_count, word_count)

            overall_score = self._calc_overall_score(result)

            risk_flags = []
            if overall_score < 60:
                risk_flags.append(f"综合评分过低({overall_score})，建议大幅修改")
            if reference_count < 10:
                risk_flags.append(f"参考文献过少({reference_count})")

            quality_detail = {
                "academic_depth": {
                    "score": result.academic_depth_score,
                    "issues": result.academic_depth_issues,
                },
                "logic": {
                    "score": result.logic_score,
                    "issues": result.logic_issues,
                },
                "innovation": {
                    "score": result.innovation_score,
                    "issues": result.innovation_issues,
                },
                "language": {
                    "score": result.language_score,
                    "issues": result.language_issues,
                },
                "citation": {
                    "score": result.citation_score,
                    "issues": result.citation_issues,
                },
                "structure": {
                    "score": result.structure_score,
                    "issues": result.structure_issues,
                },
            }

            output = QualityOutput(
                agent_name="Quality",
                status="success",
                confidence=0.7,
                evidence_ids=[],
                risk_flags=risk_flags,
                next_action="export" if overall_score >= 70 else "revision",
                result=quality_detail,
                dimensions=quality_detail,
                scores={
                    "academic_depth": result.academic_depth_score,
                    "logic": result.logic_score,
                    "innovation": result.innovation_score,
                    "language": result.language_score,
                    "citation": result.citation_score,
                    "structure": result.structure_score,
                    "overall": overall_score,
                },
                weighted_score=overall_score,
                summary=result.summary,
                grade=result.grade,
                overall_issues=self._collect_all_issues(result),
                recommendation=self._gen_recommendation(overall_score),
            )

            if not self.validate_output(output):
                output.status = "partial"
                output.warnings.append("输出字段不完整，已标记为partial")

            return output
        except Exception as e:
            logger.error(f"质量评估失败: {e}")
            return QualityOutput(
                agent_name="Quality",
                status="failed",
                errors=[str(e)],
                next_action="retry",
                summary=f"质量评估异常: {e}",
            )

    def validate_output(self, output: QualityOutput) -> bool:
        if not output.summary:
            return False
        if output.weighted_score == 0:
            return False
        return True

    async def _do_quality_check(
        self,
        sections: list[dict],
        paper_title: str,
        reference_count: int,
        word_count: int,
        attempt: int,
    ) -> QualityCheckResult:
        sections_text = ""
        for s in sections:
            sections_text += f"\n[{s.get('title', '')}]\n{s.get('content', '')[:600]}\n"

        retry_hint = ""
        if attempt > 0:
            retry_hint = "\n（这是重试，请更加严格和精准地评估）"

        prompt = f"""请对以下论文进行多维质量评估。

【论文标题】{paper_title}
【总字数】{word_count}
【参考文献数】{reference_count}

【正文摘要】
{sections_text[:5000]}
{retry_hint}

从以下6个维度评估（每维度0-100分），并列出每个维度的主要问题。
请以JSON格式返回（仅返回JSON）：
{{
    "academic_depth": {{"score": 0-100, "issues": ["问题1", "问题2"]}},
    "logic": {{"score": 0-100, "issues": ["问题1"]}},
    "innovation": {{"score": 0-100, "issues": ["问题1"]}},
    "language": {{"score": 0-100, "issues": ["问题1"]}},
    "citation": {{"score": 0-100, "issues": ["问题1"]}},
    "structure": {{"score": 0-100, "issues": ["问题1"]}},
    "summary": "总体质量总结（150字内）"
}}

维度说明：
- academic_depth: 学术深度——理论深度、分析是否透彻、是否有独立见解
- logic: 逻辑性——章节间逻辑是否连贯、论证是否有断层
- innovation: 创新性——观点是否新颖、对现有研究的推进程度
- language: 语言——学术中文是否规范、语句是否流畅
- citation: 引注——文献引用是否充分、格式是否规范
- structure: 结构——章节安排是否合理、比例是否协调"""

        result = await self._router.generate(
            prompt=prompt, task_type="analysis",
            system_prompt="你是严格的质量评估专家，以核心期刊标准评估论文质量。",
            temperature=0.2, max_tokens=4096,
        )

        try:
            if "{" in result:
                data = json.loads(result[result.find("{"):result.rfind("}") + 1])
            else:
                raise ValueError("No JSON found")
        except (json.JSONDecodeError, ValueError):
            return self._default_quality_result(sections, reference_count, word_count)

        qr = QualityCheckResult(
            sections=sections,
            reference_count=reference_count,
            word_count=word_count,
        )

        dims = {
            "academic_depth": ("academic_depth_score", "academic_depth_issues"),
            "logic": ("logic_score", "logic_issues"),
            "innovation": ("innovation_score", "innovation_issues"),
            "language": ("language_score", "language_issues"),
            "citation": ("citation_score", "citation_issues"),
            "structure": ("structure_score", "structure_issues"),
        }

        for dim_name, (score_attr, issues_attr) in dims.items():
            dim_data = data.get(dim_name, {})
            if isinstance(dim_data, dict):
                setattr(qr, score_attr, int(dim_data.get("score", 60)))
                setattr(qr, issues_attr, dim_data.get("issues", []))

        qr.summary = data.get("summary", "综合质量评估完成。")
        qr.grade = self._score_to_grade(self._calc_overall_score(qr))

        return qr

    def _default_quality_result(
        self, sections: list[dict], reference_count: int, word_count: int
    ) -> QualityCheckResult:
        qr = QualityCheckResult(
            sections=sections,
            reference_count=reference_count,
            word_count=word_count,
        )
        qr.academic_depth_score = 60
        qr.logic_score = 60
        qr.innovation_score = 55
        qr.language_score = 70
        qr.citation_score = 65
        qr.structure_score = 70
        qr.summary = "（质量评估因技术原因未能完成，返回默认值。）"
        qr.grade = self._score_to_grade(self._calc_overall_score(qr))
        return qr

    def _calc_overall_score(self, qr: QualityCheckResult) -> float:
        return round(
            qr.academic_depth_score * self.DIMENSION_WEIGHTS["academic_depth"]
            + qr.logic_score * self.DIMENSION_WEIGHTS["logic"]
            + qr.innovation_score * self.DIMENSION_WEIGHTS["innovation"]
            + qr.language_score * self.DIMENSION_WEIGHTS["language"]
            + qr.citation_score * self.DIMENSION_WEIGHTS["citation"]
            + qr.structure_score * self.DIMENSION_WEIGHTS["structure"],
            1,
        )

    def _score_to_grade(self, score: float) -> str:
        if score >= 90:
            return "优秀（建议投稿核心期刊）"
        elif score >= 80:
            return "良好（建议投稿普通学报）"
        elif score >= 70:
            return "中等（需要修改后投稿）"
        elif score >= 60:
            return "合格（建议大幅修改）"
        else:
            return "不合格（建议重写或更换选题）"

    def _collect_all_issues(self, qr: QualityCheckResult) -> list[str]:
        all_issues = []
        for issues in [
            qr.academic_depth_issues,
            qr.logic_issues,
            qr.innovation_issues,
            qr.language_issues,
            qr.citation_issues,
            qr.structure_issues,
        ]:
            all_issues.extend(issues)
        return all_issues

    def _gen_recommendation(self, score: float) -> str:
        if score >= 85:
            return "建议直接投稿核心期刊"
        elif score >= 70:
            return "建议修改后投稿普通学报"
        elif score >= 60:
            return "建议大幅修改，可考虑内部审稿后再投稿"
        else:
            return "建议重新选题或重写全文"

    async def check_quality(
        self,
        sections: list[dict],
        paper_title: str = "",
        reference_count: int = 0,
        word_count: int = 0,
    ) -> QualityCheckResult:
        """
        [保留] 多维论文质量检查

        Args:
            sections: [{section_id, title, content}, ...]
            paper_title: 论文标题
            reference_count: 参考文献数
            word_count: 字数

        Returns:
            QualityCheckResult
        """
        if not sections:
            return QualityCheckResult(
                sections=[],
                reference_count=reference_count,
                word_count=word_count,
            )

        result = await self._do_quality_check(
            sections=sections,
            paper_title=paper_title,
            reference_count=reference_count,
            word_count=word_count,
            attempt=0,
        )

        overall = self._calc_overall_score(result)
        result.grade = self._score_to_grade(overall)

        logger.info(
            f"质量检查完成: overall={overall}, grade={result.grade}"
        )
        return result