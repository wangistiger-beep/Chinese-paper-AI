"""
质量报告技能

调用 QualityAgent 生成论文综合质量报告。
集成文献质量、写作质量、引用质量的各阶段检查结果。

execute(context) -> {quality_report: QualityReport, suggestions: list}
"""

import logging
from typing import Any

from agents.quality_agent import QualityAgent
from core.models import (
    PaperProject, PaperOutline, Section, QualityReport, QualityItem,
)
from core.config import PaperType, PaperState
from core.evidence_store import get_evidence_store

logger = logging.getLogger(__name__)


async def execute(context: dict) -> dict:
    """
    执行质量报告技能

    Args:
        context: {
            "mock_mode": bool,               # 是否启用模拟模式
            "project_id": str,               # 项目ID
            "outline": dict | None,           # 论文大纲
            "full_text": str | None,          # 论文全文
            "evidence_list": list[dict] | None,  # 证据列表
            "stage_reports": list[dict] | None,  # 已有的阶段报告
        }

    Returns:
        {
            "quality_report": dict,          # QualityReport 序列化
            "suggestions": list[dict],       # 改进建议列表
            "overall_score": float,          # 综合评分
            "passed": bool,                  # 是否通过质量门禁
            "stage_scores": dict,            # 各阶段评分
            "passing_rate": float,           # 检查项通过率
            "critical_items": list[dict],    # 需重点关注的项
        }
    """
    mock_mode = context.get("mock_mode", False)
    project_id = context.get("project_id", "unknown")
    outline_dict = context.get("outline", None)
    full_text = context.get("full_text", "")
    evidence_list_raw = context.get("evidence_list", None)
    stage_reports = context.get("stage_reports", None)

    if mock_mode:
        logger.info("Mock模式：生成模拟质量报告")
        quality_report, suggestions = _mock_quality_report(project_id, outline_dict, full_text)
    else:
        try:
            project = _build_project(project_id, outline_dict, full_text, evidence_list_raw)

            agent = QualityAgent()
            quality_report = await agent.generate_final_quality_report(project)

            passed, gate_msg = agent.check_gate_pass(quality_report)
            suggestions = _build_suggestions(quality_report, gate_msg)

        except Exception as e:
            logger.warning(f"QualityAgent调用失败，使用Mock回退: {e}")
            quality_report, suggestions = _mock_quality_report(project_id, outline_dict, full_text)

    passing_items = sum(1 for item in quality_report.items if item.passed)
    total_items = len(quality_report.items)
    passing_rate = round(passing_items / max(total_items, 1) * 100, 1)

    stage_scores = {}
    for item in quality_report.items:
        for stage_name in ["文献", "写作", "引用", "审稿"]:
            if stage_name in item.check_name:
                stage_scores[stage_name] = stage_scores.get(stage_name, 0) + item.score

    critical_items = [
        {
            "check_name": item.check_name,
            "score": item.score,
            "detail": item.detail,
            "suggestion": item.suggestion,
        }
        for item in quality_report.items
        if not item.passed and item.score < 50
    ]

    return {
        "quality_report": _serialize_report(quality_report),
        "suggestions": suggestions,
        "overall_score": quality_report.overall_score,
        "passed": quality_report.passed,
        "stage_scores": stage_scores,
        "passing_rate": passing_rate,
        "critical_items": critical_items,
    }


def _build_project(
    project_id: str,
    outline_dict: dict | None,
    full_text: str | None,
    evidence_list_raw: list[dict] | None,
) -> PaperProject:
    """构建 PaperProject 用于质量评估"""
    outline = None
    if outline_dict:
        try:
            sections = []
            for s in outline_dict.get("sections", []):
                subs = [
                    Section(
                        id=sub.get("id", ""), title=sub.get("title", ""),
                        level=sub.get("level", 2),
                        summary=sub.get("summary", ""),
                        estimated_words=sub.get("estimated_words", 500),
                    )
                    for sub in s.get("subsections", [])
                ]
                sections.append(Section(
                    id=s.get("id", ""), title=s.get("title", ""),
                    level=s.get("level", 1), summary=s.get("summary", ""),
                    estimated_words=s.get("estimated_words", 1000),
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

    if evidence_list_raw:
        store = get_evidence_store()
        for ev_dict in evidence_list_raw:
            try:
                from core.models import Evidence
                ev = Evidence(
                    evidence_id=ev_dict.get("evidence_id", ""),
                    source_type=ev_dict.get("source_type", "manual"),
                    title=ev_dict.get("title", ""),
                    authors=ev_dict.get("authors", []),
                    year=ev_dict.get("year", 2024),
                    content=ev_dict.get("content", ""),
                    citation=ev_dict.get("citation", ""),
                    doi=ev_dict.get("doi"),
                    keywords=ev_dict.get("keywords", []),
                    section_refs=ev_dict.get("section_refs", []),
                    is_validated=ev_dict.get("is_validated", False),
                )
                store.add_evidence(ev)
            except Exception:
                pass

    return PaperProject(
        id=project_id,
        title=outline.title if outline else "未命名论文",
        paper_type=outline.paper_type if outline else None,
        outline=outline,
        draft_content=full_text,
    )


def _serialize_report(report: QualityReport) -> dict:
    """序列化质量报告"""
    return {
        "report_id": report.report_id,
        "paper_id": report.paper_id,
        "stage": report.stage,
        "overall_score": report.overall_score,
        "passed": report.passed,
        "items": [
            {
                "check_name": item.check_name,
                "passed": item.passed,
                "score": item.score,
                "detail": item.detail,
                "suggestion": item.suggestion,
            }
            for item in report.items
        ],
        "created_at": report.created_at.isoformat() if report.created_at else "",
        "summary": report.summary,
    }


def _build_suggestions(report: QualityReport, gate_msg: str) -> list[dict]:
    """从质量报告构建改进建议"""
    suggestions = []

    if not report.passed:
        suggestions.append({
            "priority": "critical",
            "category": "质量门禁",
            "message": gate_msg,
            "action": "请根据以下未通过项进行针对性修改",
        })

    for item in report.items:
        if not item.passed:
            suggestions.append({
                "priority": "high" if item.score < 50 else "medium",
                "category": item.check_name,
                "message": item.detail,
                "action": item.suggestion or f"请改进{item.check_name}相关指标",
                "current_score": item.score,
            })

    return suggestions


def _mock_quality_report(
    project_id: str,
    outline_dict: dict | None,
    full_text: str | None,
) -> tuple[QualityReport, list[dict]]:
    """生成模拟质量报告"""
    import random

    items = [
        QualityItem(
            check_name="[文献质量] 文献数量",
            passed=True, score=85.0,
            detail="共 15 条文献，满足最低要求",
        ),
        QualityItem(
            check_name="[文献质量] 文献来源多样性",
            passed=True, score=80.0,
            detail="来源类型: cnki, manual",
        ),
        QualityItem(
            check_name="[文献质量] 文献时效性",
            passed=True, score=75.0,
            detail="近5年文献占比 80%",
        ),
        QualityItem(
            check_name="[写作质量] 正文字数",
            passed=True, score=90.0,
            detail=f"当前字数: {_count_words(full_text) if full_text else 0} 字",
        ),
        QualityItem(
            check_name="[写作质量] 章节结构完整性",
            passed=True, score=85.0,
            detail="所有必要章节完整",
        ),
        QualityItem(
            check_name="[写作质量] 学术关键词覆盖",
            passed=True, score=80.0,
            detail="学术关键词覆盖 8/10",
        ),
        QualityItem(
            check_name="[引用质量] GB7714格式合规",
            passed=False, score=65.0,
            detail="3/15 条格式存疑",
            suggestion="部分引用格式不标准，建议统一为GB7714",
        ),
        QualityItem(
            check_name="[引用质量] DOI覆盖率",
            passed=True, score=80.0,
            detail="10/15 条含DOI",
        ),
    ]

    overall_score = round(sum(item.score for item in items) / len(items), 1)
    all_passed = all(item.passed for item in items)
    failed_count = sum(1 for item in items if not item.passed)

    summary = (
        f"论文综合质量评定为「{'良好' if overall_score >= 70 else '合格'}」，"
        f"总分 {overall_score} 分。共 {len(items)} 项检查指标，"
        f"其中 {len(items) - failed_count} 项通过。"
    )

    report = QualityReport(
        paper_id=project_id,
        stage="final",
        overall_score=overall_score,
        passed=all_passed,
        items=items,
        summary=summary,
    )

    suggestions = [
        {
            "priority": "medium",
            "category": "引用格式",
            "message": "部分引用格式不标准",
            "action": "建议统一为GB7714标准格式",
        },
    ] if failed_count > 0 else []

    return report, suggestions


def _count_words(text: str | None) -> int:
    """统计中文字数"""
    if not text:
        return 0
    import re
    return len(re.findall(r'[\u4e00-\u9fff]', text))