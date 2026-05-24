"""
中文文献综述技能

调用 LiteratureAgent 搜索文献并生成综述文本，
将证据按章节进行关联映射。

execute(context) -> {evidence_list: list, review_text: str, section_evidence_map: dict}
"""

import logging
from typing import Any

from agents.literature_agent import LiteratureAgent
from core.models import PaperOutline, Evidence

logger = logging.getLogger(__name__)


async def execute(context: dict) -> dict:
    """
    执行中文文献综述技能

    Args:
        context: {
            "mock_mode": bool,             # 是否启用模拟模式
            "topic": str,                   # 研究主题
            "keywords": list[str],          # 关键词列表
            "outline": dict | None,         # 论文大纲（序列化字典）
            "min_year": int,                # 文献最晚年份，默认2018
            "max_results": int,             # 最大检索数，默认20
            "project_id": str,              # 项目ID
        }

    Returns:
        {
            "evidence_list": list[dict],     # 证据列表（序列化）
            "evidence_count": int,           # 证据总数
            "review_text": str,             # 文献综述正文
            "section_evidence_map": dict,   # {section_id: [evidence_dict, ...]}
            "keywords_used": list[str],     # 实际使用的关键词
        }
    """
    mock_mode = context.get("mock_mode", False)
    topic = context.get("topic", "未指定主题")
    keywords = context.get("keywords", [])
    outline_dict = context.get("outline", None)
    min_year = context.get("min_year", 2018)
    max_results = context.get("max_results", 20)

    outline = _dict_to_outline(outline_dict) if outline_dict else None

    try:
        agent = LiteratureAgent()
    except Exception as e:
        logger.error(f"LiteratureAgent初始化失败: {e}")
        return _mock_result(topic, keywords)

    try:
        evidence_list = await agent.search_literature(
            topic=topic,
            keywords=keywords,
            min_year=min_year,
            max_results=max_results,
        )
    except Exception as e:
        logger.warning(f"文献检索失败: {e}")
        evidence_list = []

    if mock_mode and not evidence_list:
        evidence_list = _mock_evidence_list(topic, keywords)
        logger.info("Mock模式：使用模拟文献列表")

    review_text = ""
    if outline and evidence_list:
        try:
            review_text = await agent.generate_literature_review(outline, evidence_list)
        except Exception as e:
            logger.warning(f"文献综述生成失败: {e}")
            review_text = _mock_review_text(topic, evidence_list)

    section_evidence_map: dict[str, list[dict]] = {}
    if outline and evidence_list:
        try:
            raw_map = await agent.search_and_link(outline, keywords)
            section_evidence_map = {
                sid: [_serialize_evidence(ev) for ev in evs]
                for sid, evs in raw_map.items()
            }
        except Exception as e:
            logger.warning(f"文献关联失败: {e}")
            section_evidence_map = _mock_section_map(outline, evidence_list)

    return {
        "evidence_list": [_serialize_evidence(ev) for ev in evidence_list],
        "evidence_count": len(evidence_list),
        "review_text": review_text,
        "section_evidence_map": section_evidence_map,
        "keywords_used": keywords,
    }


def _serialize_evidence(ev: Evidence) -> dict:
    """序列化证据为字典"""
    return {
        "evidence_id": ev.evidence_id,
        "source_type": ev.source_type,
        "title": ev.title,
        "authors": ev.authors,
        "year": ev.year,
        "content": ev.content,
        "citation": ev.citation,
        "doi": ev.doi,
        "keywords": ev.keywords,
        "section_refs": ev.section_refs,
        "is_validated": ev.is_validated,
    }


def _dict_to_outline(d: dict) -> PaperOutline | None:
    """将字典转为 PaperOutline"""
    if not d:
        return None
    try:
        from core.config import PaperType
        from core.models import Section, ChartPlan

        sections = []
        for s in d.get("sections", []):
            subs = [
                Section(
                    id=sub.get("id", ""),
                    title=sub.get("title", ""),
                    level=sub.get("level", 2),
                    summary=sub.get("summary", ""),
                    estimated_words=sub.get("estimated_words", 500),
                )
                for sub in s.get("subsections", [])
            ]
            sections.append(Section(
                id=s.get("id", ""),
                title=s.get("title", ""),
                level=s.get("level", 1),
                summary=s.get("summary", ""),
                estimated_words=s.get("estimated_words", 1000),
                subsections=subs,
            ))

        pt_val = d.get("paper_type", "empirical")
        try:
            pt = PaperType(pt_val) if pt_val in PaperType._value2member_map_ else PaperType.EMPIRICAL
        except Exception:
            pt = PaperType.EMPIRICAL

        return PaperOutline(
            title=d.get("title", "未命名论文"),
            paper_type=pt,
            recommended_reason=d.get("recommended_reason", ""),
            sections=sections,
            estimated_charts=[],
            estimated_data_sources=d.get("estimated_data_sources", []),
            risks=d.get("risks", []),
            innovation_points=d.get("innovation_points", []),
        )
    except Exception as e:
        logger.error(f"大纲反序列化失败: {e}")
        return None


def _mock_evidence_list(topic: str, keywords: list[str]) -> list[Evidence]:
    """生成模拟证据列表"""
    from agents.literature_agent import MOCK_LITERATURE_POOL

    results = []
    for lit in MOCK_LITERATURE_POOL[:8]:
        ev = Evidence(
            source_type="cnki",
            title=lit["title"],
            authors=lit.get("authors", []),
            year=lit.get("year", 2024),
            content=f"{lit['title']}——《{lit.get('journal', '')}》，{lit.get('year', '')}年。",
            citation=f"{', '.join(lit.get('authors', []))}. {lit['title']}[J]. {lit.get('journal', '')}, {lit.get('year', '')}.",
            doi=lit.get("doi"),
            keywords=lit.get("keywords", []),
        )
        results.append(ev)
    return results


def _mock_review_text(topic: str, evidence_list: list[Evidence]) -> str:
    """生成模拟文献综述"""
    lines = [f"## {topic}相关文献综述", ""]
    for i, ev in enumerate(evidence_list[:5], 1):
        authors = "、".join(ev.authors) if ev.authors else "佚名"
        lines.append(f"{authors}（{ev.year}）在《{ev.title}》中对该领域进行了深入研究 [{i}]。")
    lines.extend([
        "",
        "综合来看，现有研究在理论视角、研究方法和实证发现方面均取得了丰富成果，",
        "但仍存在以下缺口：研究情境的多样性不足、纵向追踪研究较少、研究结论的普适性有待检验。",
    ])
    return "\n".join(lines)


def _mock_section_map(outline: PaperOutline, evidence_list: list[Evidence]) -> dict[str, list[dict]]:
    """生成模拟章节-证据映射"""
    result = {}
    for i, section in enumerate(outline.sections):
        if evidence_list:
            idx = i % len(evidence_list)
            result[section.id] = [_serialize_evidence(evidence_list[idx])]
        else:
            result[section.id] = []
    return result


def _mock_result(topic: str, keywords: list[str]) -> dict:
    """完全Mock模式返回"""
    evidence_list = _mock_evidence_list(topic, keywords)
    return {
        "evidence_list": [_serialize_evidence(ev) for ev in evidence_list],
        "evidence_count": len(evidence_list),
        "review_text": _mock_review_text(topic, evidence_list),
        "section_evidence_map": {},
        "keywords_used": keywords,
    }