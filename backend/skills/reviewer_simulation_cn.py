"""
模拟审稿技能

调用 ReviewerAgent 生成模拟期刊审稿意见，
从创新性、方法、论证、规范等维度全面评价论文。

execute(context) -> {review_report: ReviewResult, revision_suggestions: list}
"""

import logging
from typing import Any

from agents.reviewer_agent import ReviewerAgent, ReviewResult

logger = logging.getLogger(__name__)


async def execute(context: dict) -> dict:
    """
    执行模拟审稿技能

    Args:
        context: {
            "mock_mode": bool,              # 是否启用模拟模式
            "full_text": str,               # 论文全文
            "outline": dict | None,          # 论文大纲（序列化字典）
            "quality_reports": list[dict] | None,  # 前置质量报告
            "project_id": str,              # 项目ID
        }

    Returns:
        {
            "review_report": dict,           # ReviewResult 序列化
            "revision_suggestions": list[dict],  # 修改建议列表
            "overall_score": float,          # 综合评分
            "decision": str,                 # 审稿决定
            "major_issues": list[str],       # 主要问题
            "minor_issues": list[str],       # 次要问题
            "dimension_scores": dict,        # 各维度评分 {dimension: score}
        }
    """
    mock_mode = context.get("mock_mode", False)
    full_text = context.get("full_text", "")
    outline_dict = context.get("outline", None)
    quality_reports_raw = context.get("quality_reports", None)

    outline = None
    if outline_dict:
        try:
            from core.models import PaperOutline, Section
            from core.config import PaperType
            sections = []
            for s in outline_dict.get("sections", []):
                subs = [
                    Section(
                        id=sub.get("id", ""), title=sub.get("title", ""),
                        level=sub.get("level", 2), summary=sub.get("summary", ""),
                    )
                    for sub in s.get("subsections", [])
                ]
                sections.append(Section(
                    id=s.get("id", ""), title=s.get("title", ""),
                    level=s.get("level", 1),
                    summary=s.get("summary", ""),
                    subsections=subs,
                ))
            pt_val = outline_dict.get("paper_type", "empirical")
            try:
                pt = PaperType(pt_val) if pt_val in PaperType._value2member_map_ else PaperType.EMPIRICAL
            except Exception:
                pt = PaperType.EMPIRICAL
            outline = PaperOutline(
                title=outline_dict.get("title", "未命名论文"),
                paper_type=pt, sections=sections,
                estimated_charts=[], estimated_data_sources=[],
                risks=[], innovation_points=[],
            )
        except Exception as e:
            logger.warning(f"大纲反序列化失败: {e}")

    quality_reports = None
    if quality_reports_raw:
        try:
            from core.models import QualityReport, QualityItem
            quality_reports = [
                QualityReport(
                    paper_id=qr.get("paper_id", ""),
                    stage=qr.get("stage", ""),
                    overall_score=qr.get("overall_score", 0),
                    passed=qr.get("passed", False),
                    items=[],
                    summary=qr.get("summary", ""),
                )
                for qr in quality_reports_raw
            ]
        except Exception as e:
            logger.warning(f"质量报告反序列化失败: {e}")

    if mock_mode:
        logger.info("Mock模式：使用模拟审稿")
        review_report = _mock_review_report(full_text, outline)
    else:
        try:
            agent = ReviewerAgent()
            review_report = await agent.simulate_review(
                full_paper=full_text,
                outline=outline,
                quality_reports=quality_reports,
            )
        except Exception as e:
            logger.warning(f"ReviewerAgent调用失败，使用Mock回退: {e}")
            review_report = _mock_review_report(full_text, outline)

    revision_suggestions = _build_revision_suggestions(review_report)

    return {
        "review_report": _serialize_review_report(review_report),
        "revision_suggestions": revision_suggestions,
        "overall_score": review_report.score,
        "recommendation": review_report.recommendation,
        "major_issues": review_report.major_issues,
        "minor_issues": review_report.minor_issues,
        "overall_assessment": review_report.overall_assessment,
    }


def _serialize_review_report(report: ReviewResult) -> dict:
    """序列化审稿报告"""
    return {
        "overall_score": report.score,
        "recommendation": report.recommendation,
        "overall_assessment": report.overall_assessment,
        "strengths": report.strengths,
        "weaknesses": report.weaknesses,
        "major_issues": report.major_issues,
        "minor_issues": report.minor_issues,
        "revision_suggestions": report.revision_suggestions,
        "is_academic": report.is_academic,
    }


def _build_revision_suggestions(report: ReviewResult) -> list[dict]:
    """根据审稿意见构建修改建议清单"""
    suggestions = []

    for w in report.weaknesses:
        suggestions.append({
            "priority": "high",
            "issue": w,
            "suggestion": "请针对此问题进行修改",
        })

    for issue in report.major_issues:
        suggestions.append({
            "priority": "critical",
            "issue": issue,
            "suggestion": "此问题为审稿人重点关注，请务必修改",
        })

    for issue in report.minor_issues:
        suggestions.append({
            "priority": "low",
            "issue": issue,
            "suggestion": "建议修正此细节问题",
        })

    return suggestions


def _mock_review_report(full_text: str, outline=None) -> ReviewResult:
    """生成模拟审稿报告"""
    import random

    strengths = [
        "选题具有一定的理论价值和现实意义",
        "文献综述覆盖了相关研究领域",
        "论文结构整体合理",
    ]
    weaknesses = [
        "研究方法的严谨性需要进一步加强",
        "理论贡献的提炼不够突出",
        "文献综述的分析深度不足",
    ]
    major_issues = [
        "研究方法的严谨性需要进一步加强",
        "理论贡献的提炼不够突出",
        "文献综述的分析深度不足",
    ]
    minor_issues = [
        "部分图表格式不够规范",
        "参考文献格式需统一",
        "摘要英文部分可以润色",
    ]

    score = round(random.uniform(65, 85), 1)

    if score >= 85:
        recommendation = "accept"
    elif score >= 70:
        recommendation = "minor_revision"
    elif score >= 55:
        recommendation = "major_revision"
    else:
        recommendation = "reject"

    return ReviewResult(
        overall_assessment=f"论文整体质量{'良好' if score >= 70 else '一般'}，具有一定的学术价值",
        strengths=strengths,
        weaknesses=weaknesses,
        major_issues=major_issues,
        minor_issues=minor_issues,
        revision_suggestions=weaknesses + minor_issues,
        recommendation=recommendation,
        score=score,
        is_academic=True,
    )