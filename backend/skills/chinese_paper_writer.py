"""
中文论文写作技能

调用 WriterAgent 分章节撰写论文正文。
每个章节独立写作，支持增量缓存，避免重复生成。
每个关键结论绑定 evidence_id。

execute(context) -> {sections: dict, full_text: str}
"""

import logging
from typing import Any

from agents.writer_agent import WriterAgent
from core.models import PaperOutline, Section, Evidence, ChartPlan

logger = logging.getLogger(__name__)


async def execute(context: dict) -> dict:
    """
    执行中文论文写作技能

    Args:
        context: {
            "mock_mode": bool,              # 是否启用模拟模式
            "outline": dict,                # 论文大纲（序列化字典）
            "evidence_map": dict | None,    # {section_id: [Evidence dict, ...]}
            "chart_plans": list[dict] | None, # 图表计划列表
            "write_section_ids": list[str] | None,  # 指定撰写的章节ID，None=全部
            "project_id": str,              # 项目ID
        }

    Returns:
        {
            "sections": dict,               # {section_id: section_text, ...}
            "full_text": str,               # 拼接后的完整论文正文
            "section_count": int,           # 已撰写章节数
            "total_words": int,             # 总字数
            "title": str,                   # 论文标题
        }
    """
    mock_mode = context.get("mock_mode", False)
    outline_dict = context.get("outline", {})
    evidence_map_raw = context.get("evidence_map", None)
    chart_plans_raw = context.get("chart_plans", None)
    write_section_ids = context.get("write_section_ids", None)

    outline = _dict_to_outline(outline_dict) if outline_dict else None

    if outline is None:
        logger.error("大纲为空，无法撰写")
        return {
            "sections": {},
            "full_text": "",
            "section_count": 0,
            "total_words": 0,
            "title": "大纲为空",
        }

    evidence_map: dict[str, list[Evidence]] | None = None
    if evidence_map_raw:
        evidence_map = {
            sid: [_dict_to_evidence(ed) for ed in evs]
            for sid, evs in evidence_map_raw.items()
        }

    chart_plans: list[ChartPlan] | None = None
    if chart_plans_raw:
        chart_plans = [
            ChartPlan(
                chart_type=c.get("chart_type", "table"),
                title=c.get("title", ""),
                description=c.get("description", ""),
                section_id=c.get("section_id", ""),
                chart_id=c.get("chart_id", ""),
            )
            for c in chart_plans_raw
        ]

    if mock_mode:
        logger.info("Mock模式：使用模拟写作")
        sections = _mock_write_sections(outline, write_section_ids)
    else:
        try:
            agent = WriterAgent()
            sections = {}
            for section in outline.sections:
                if write_section_ids and section.id not in write_section_ids:
                    continue
                try:
                    content = await agent.write_section(
                        section=section,
                        outline=outline,
                        evidence_map=evidence_map,
                        chart_plan=chart_plans,
                    )
                    sections[section.id] = content
                except Exception as e:
                    logger.warning(f"章节[{section.title}]撰写失败: {e}")
                    sections[section.id] = _fallback_section_text(section, outline)
        except Exception as e:
            logger.error(f"WriterAgent调用失败: {e}")
            sections = _mock_write_sections(outline, write_section_ids)

    full_text = _assemble_full_text(outline, sections)
    total_words = _count_chinese_words(full_text)

    return {
        "sections": sections,
        "full_text": full_text,
        "section_count": len(sections),
        "total_words": total_words,
        "title": outline.title,
    }


def _assemble_full_text(outline: PaperOutline, sections: dict) -> str:
    """拼接完整论文"""
    parts = [f"# {outline.title}\n"]
    parts.append(f"**论文类型**：{outline.paper_type.value if outline.paper_type else '未指定'}\n")
    parts.append("---\n")

    for section in outline.sections:
        content = sections.get(section.id, "")
        if content:
            parts.append(content)
            parts.append("\n---\n")

    return "\n".join(parts)


def _count_chinese_words(text: str) -> int:
    """统计中文字数"""
    import re
    chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
    total = len(chinese_chars) + len(re.findall(r'[a-zA-Z0-9]+', text))
    return total


def _fallback_section_text(section: Section, outline: PaperOutline) -> str:
    """回退章节文本"""
    lines = [
        f"## {section.title}\n",
        section.summary or f"本章围绕'{section.title}'展开分析。\n",
    ]
    for i, sub in enumerate(section.subsections):
        lines.append(f"### {sub.title}\n")
        lines.append(f"{sub.summary or '（待补充内容）'}\n")
    return "\n".join(lines)


def _mock_write_sections(outline: PaperOutline, write_section_ids: list[str] | None) -> dict:
    """生成模拟章节内容"""
    sections = {}
    for section in outline.sections:
        if write_section_ids and section.id not in write_section_ids:
            continue
        sections[section.id] = _mock_section_content(section, outline)
    return sections


def _mock_section_content(section: Section, outline: PaperOutline) -> str:
    """生成单个章节的模拟内容"""
    lines = [f"## {section.title}\n"]
    lines.append(f"（本章为模拟生成内容）\n")
    lines.append(f"围绕'{outline.title}'这一研究主题，本节就{section.title}展开系统论述。\n")

    if section.subsections:
        for i, sub in enumerate(section.subsections, 1):
            lines.append(f"### （{_number_to_chinese(i)}）{sub.title}\n")
            word_count = sub.estimated_words
            mock_paragraphs = max(1, word_count // 200)
            for _ in range(mock_paragraphs):
                lines.append(
                    f"本研究基于现有理论框架，对{sub.title}的相关问题进行了深入分析。"
                    f"研究发现，该领域的研究已积累了丰富的成果，但仍存在若干值得进一步探讨的"
                    f"关键问题。通过系统梳理与理论推演，本研究提出了相应的分析视角和研究命题。\n"
                )
    else:
        word_count = section.estimated_words
        mock_paragraphs = max(1, word_count // 200)
        for _ in range(mock_paragraphs):
            lines.append(
                f"针对{section.title}这一核心议题，本研究从理论与实践两个层面展开讨论。"
                f"在理论层面，已有学者提出了多种分析框架，为本研究提供了重要的理论支撑。"
                f"在实践层面，相关案例和数据为本研究的论证提供了实证基础。\n"
            )

    return "\n".join(lines)


def _dict_to_outline(d: dict) -> PaperOutline | None:
    """将字典转为 PaperOutline"""
    if not d:
        return None
    try:
        from core.config import PaperType

        sections = []
        for s in d.get("sections", []):
            subs = [
                Section(
                    id=sub.get("id", ""), title=sub.get("title", ""),
                    level=sub.get("level", 2), summary=sub.get("summary", ""),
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

        pt_val = d.get("paper_type", "empirical")
        try:
            pt = PaperType(pt_val) if pt_val in PaperType._value2member_map_ else PaperType.EMPIRICAL
        except Exception:
            pt = PaperType.EMPIRICAL

        return PaperOutline(
            title=d.get("title", "未命名论文"), paper_type=pt,
            sections=sections,
            estimated_charts=[], estimated_data_sources=[],
            risks=[], innovation_points=[],
        )
    except Exception as e:
        logger.error(f"大纲反序列化失败: {e}")
        return None


def _dict_to_evidence(d: dict) -> Evidence:
    """将字典转为 Evidence"""
    return Evidence(
        evidence_id=d.get("evidence_id", ""),
        source_type=d.get("source_type", "manual"),
        title=d.get("title", ""),
        authors=d.get("authors", []),
        year=d.get("year", 2024),
        content=d.get("content", ""),
        citation=d.get("citation", ""),
        doi=d.get("doi"),
        keywords=d.get("keywords", []),
        section_refs=d.get("section_refs", []),
        is_validated=d.get("is_validated", False),
    )


def _number_to_chinese(n: int) -> str:
    """数字转中文序号"""
    chinese = "零一二三四五六七八九十"
    if n <= 10:
        return chinese[n]
    return str(n)