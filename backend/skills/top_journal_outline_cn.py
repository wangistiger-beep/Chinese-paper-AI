"""
中文顶刊大纲生成技能

调用 TopJournalOutlineAgent 生成符合中文高水平期刊风格的大纲，
并对每个大章节生成通俗化解释，帮助研究者理解章节定位。

execute(context) -> {outline: PaperOutline, explanations: dict}
"""

import logging
from typing import Any, Optional

from agents.outline_agent import TopJournalOutlineAgent
from core.config import PaperType, PAPER_TYPE_LABELS

logger = logging.getLogger(__name__)


async def execute(context: dict) -> dict:
    """
    执行中文顶刊大纲生成技能

    Args:
        context: {
            "mock_mode": bool,            # 是否启用模拟模式
            "intent": dict,                # 意图解析结果 {topic, keywords, subjects, ...}
            "paper_type": str,             # 论文类型
            "constraints": dict | None,    # 额外约束条件
            "project_id": str,             # 项目ID
        }

    Returns:
        {
            "outline": dict,              # PaperOutline 序列化结果
            "explanations": dict,         # {section_id: "通俗化解释", ...}
            "paper_type": str,            # 论文类型
            "paper_type_label": str,      # 论文类型中文标签
            "total_words": int,           # 预估总字数
            "section_count": int,         # 总章节数
        }
    """
    mock_mode = context.get("mock_mode", False)
    intent = context.get("intent", {})
    paper_type = context.get("paper_type", "empirical")
    constraints = context.get("constraints", None)

    if mock_mode:
        logger.info("Mock模式：使用预设大纲")
        outline = _mock_outline(intent, paper_type)
        explanations = _build_mock_explanations(outline)
    else:
        try:
            agent = TopJournalOutlineAgent()
            outline = await agent.generate_outline(intent, paper_type, constraints)
            explanations = _build_explanations(outline)
        except Exception as e:
            logger.warning(f"Agent调用失败，使用Mock回退: {e}")
            outline = _mock_outline(intent, paper_type)
            explanations = _build_mock_explanations(outline)

    outline_dict = _serialize_outline(outline)
    paper_type_label = PAPER_TYPE_LABELS.get(paper_type, paper_type)
    total_words = _calc_total_words(outline)
    section_count = len(outline_dict.get("sections", []))

    return {
        "outline": outline_dict,
        "explanations": explanations,
        "paper_type": paper_type,
        "paper_type_label": paper_type_label,
        "total_words": total_words,
        "section_count": section_count,
    }


def _build_explanations(outline) -> dict:
    """为每个大章节生成通俗化解释"""
    explanations = {}
    for section in outline.sections:
        explanation = (
            f"「{section.title}」这一章主要是"
            f"为整篇论文{'开个好头' if '引言' in section.title else ''}"
            f"{'回顾前人的研究成果' if '文献' in section.title else ''}"
            f"{'说明你是怎么设计研究的' if '设计' in section.title or '方法' in section.title else ''}"
            f"{'展示你的数据和分析结果' if '分析' in section.title or '结果' in section.title else ''}"
            f"{'总结你的发现和对实践的启发' if '结论' in section.title or '讨论' in section.title else ''}"
            f"。预计写 {section.estimated_words} 字左右。"
        )
        explanations[section.id] = explanation
    return explanations


def _serialize_outline(outline) -> dict:
    """将 PaperOutline 序列化为字典"""
    sections = []
    for sec in outline.sections:
        sub_list = [
            {
                "id": sub.id,
                "title": sub.title,
                "level": sub.level,
                "summary": sub.summary,
                "estimated_words": sub.estimated_words,
            }
            for sub in sec.subsections
        ]
        sections.append({
            "id": sec.id,
            "title": sec.title,
            "level": sec.level,
            "summary": sec.summary,
            "estimated_words": sec.estimated_words,
            "subsections": sub_list,
        })

    return {
        "title": outline.title,
        "paper_type": outline.paper_type.value if outline.paper_type else "unknown",
        "recommended_reason": outline.recommended_reason,
        "sections": sections,
        "estimated_charts": [
            {"chart_id": c.chart_id, "chart_type": c.chart_type,
             "title": c.title, "description": c.description}
            for c in (outline.estimated_charts or [])
        ],
        "estimated_data_sources": outline.estimated_data_sources or [],
        "risks": outline.risks or [],
        "innovation_points": outline.innovation_points or [],
    }


def _calc_total_words(outline) -> int:
    """递归计算总预估字数"""
    return sum(s.total_estimated_words for s in outline.sections) if hasattr(outline, 'sections') else 8000


def _mock_outline(intent: dict, paper_type: str) -> Any:
    """生成Mock大纲"""
    from core.models import PaperOutline, Section, ChartPlan

    topic = intent.get("topic", "未命名研究")
    keywords = intent.get("keywords", [])

    mock_sections = [
        Section(id="sec_1", title="引言", level=1, estimated_words=800,
                summary="阐述研究背景、问题提出与研究目的"),
        Section(id="sec_2", title="文献综述与理论基础", level=1, estimated_words=2000,
                summary="梳理国内外相关研究，构建理论框架",
                subsections=[
                    Section(id="sec_2_1", title="理论基础", level=2, estimated_words=700),
                    Section(id="sec_2_2", title="研究现状", level=2, estimated_words=700),
                    Section(id="sec_2_3", title="研究假设", level=2, estimated_words=600),
                ]),
        Section(id="sec_3", title="研究设计", level=1, estimated_words=1500,
                summary="说明样本、变量、模型与数据收集过程"),
        Section(id="sec_4", title="实证分析与结果", level=1, estimated_words=2000,
                summary="呈现数据分析和假设检验结果"),
        Section(id="sec_5", title="结论与讨论", level=1, estimated_words=1500,
                summary="总结研究发现、理论贡献与实践启示"),
    ]

    try:
        pt = PaperType(paper_type) if paper_type in PaperType._value2member_map_ else PaperType.EMPIRICAL
    except Exception:
        pt = PaperType.EMPIRICAL

    return PaperOutline(
        title=f"{topic}的实证研究",
        paper_type=pt,
        recommended_reason=f"根据研究主题 '{topic}'，推荐使用实证研究范式",
        sections=mock_sections,
        estimated_charts=[
            ChartPlan(chart_type="table", title="描述性统计与相关性矩阵"),
            ChartPlan(chart_type="table", title="回归结果汇总"),
            ChartPlan(chart_type="flowchart", title="理论框架图"),
        ],
        estimated_data_sources=["调查问卷数据", "统计年鉴"],
        risks=["样本代表性需验证", "内生性问题需注意"],
        innovation_points=["构建了整合分析框架", "多方法交叉验证"],
    )


def _build_mock_explanations(outline) -> dict:
    """为Mock大纲生成通俗解释"""
    simple_explanations = {
        "引言": "引言是论文的'开场白'，告诉读者你为什么要做这个研究、要解决什么问题。",
        "文献综述": "文献综述是'站在巨人的肩膀上'，梳理别人已经做了什么，找到你的研究空间。",
        "研究设计": "研究设计说明你打算怎么做——用谁的数据、测什么变量、用什么统计方法。",
        "实证分析": "实证分析是'用数据说话'，展示你的统计结果，验证你的猜想是否正确。",
        "结论与讨论": "结论与讨论是'交答卷'，总结你发现了什么、有什么理论意义和实践价值。",
    }
    explanations = {}
    for section in outline.sections:
        matched = ""
        for key, val in simple_explanations.items():
            if key in section.title:
                matched = val
                break
        explanations[section.id] = matched or f"「{section.title}」是论文的重要组成部分。"
    return explanations