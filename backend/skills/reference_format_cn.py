"""
参考文献格式化技能

格式化引用为 GB7714 标准格式，校验引用完整性。
检测正文中引用标记与实际参考文献的匹配关系。

execute(context) -> {formatted_references: str, missing_citations: list}
"""

import logging
import re
from typing import Any

from core.evidence_store import get_evidence_store
from core.models import Evidence

logger = logging.getLogger(__name__)

GB7714_FORMATS = {
    "J": "{authors}. {title}[J]. {journal}, {year}{volume}{pages}.",
    "M": "{authors}. {title}[M]. {publisher}, {year}.",
    "D": "{authors}. {title}[D]. {institution}, {year}.",
    "C": "{authors}. {title}[C]//{book_title}. {publisher}, {year}{pages}.",
    "N": "{authors}. {title}[N]. {newspaper}, {date}({edition}).",
    "EB": "{authors}. {title}[EB/OL]. [{date}]. {url}.",
}


async def execute(context: dict) -> dict:
    """
    执行参考文献格式化技能

    Args:
        context: {
            "mock_mode": bool,              # 是否启用模拟模式
            "evidence_list": list[dict],    # 证据列表
            "full_text": str | None,        # 论文全文（用于检测引用匹配）
            "citation_style": str,          # 引用格式，默认 "gb7714"
            "project_id": str,              # 项目ID
        }

    Returns:
        {
            "formatted_references": str,     # 格式化后的参考文献全文（含编号）
            "reference_list": list[str],     # 逐条参考文献
            "reference_count": int,          # 参考文献总数
            "missing_citations": list[dict], # 正文引用但缺文献的记录
            "uncited_references": list[str], # 有文献但正文未引用的
            "format_issues": list[dict],     # 格式问题
        }
    """
    mock_mode = context.get("mock_mode", False)
    evidence_list_raw = context.get("evidence_list", [])
    full_text = context.get("full_text", "")
    citation_style = context.get("citation_style", "gb7714")

    evidence_list = [_dict_to_evidence(d) for d in evidence_list_raw] if evidence_list_raw else []

    if not evidence_list:
        logger.warning("证据列表为空，跳过格式化")
        return {
            "formatted_references": "",
            "reference_list": [],
            "reference_count": 0,
            "missing_citations": [],
            "uncited_references": [],
            "format_issues": [],
        }

    format_issues: list[dict] = []
    reference_list: list[str] = []

    for i, ev in enumerate(evidence_list, 1):
        citation = ev.citation

        if not _validate_gb7714(citation):
            format_issues.append({
                "index": i,
                "evidence_id": ev.evidence_id,
                "title": ev.title,
                "issue": "格式不符合GB7714标准",
                "current": citation,
            })
            citation = _reformat_gb7714(ev)

        reference_list.append(f"[{i}] {citation}")

    formatted_references = "\n".join(reference_list)

    missing_citations, uncited_refs = _check_citation_consistency(
        full_text, evidence_list
    )

    return {
        "formatted_references": formatted_references,
        "reference_list": reference_list,
        "reference_count": len(reference_list),
        "missing_citations": missing_citations,
        "uncited_references": uncited_refs,
        "format_issues": format_issues,
    }


def _validate_gb7714(citation: str) -> bool:
    """验证引用是否符合 GB7714 基本格式"""

    if not citation or len(citation) < 10:
        return False

    marks = ["[J]", "[M]", "[D]", "[C]", "[N]", "[EB/OL]"]
    if not any(mark in citation for mark in marks):
        return False

    if "." not in citation or "," not in citation:
        return False

    if not re.search(r'\d{4}', citation):
        return False

    return True


def _reformat_gb7714(ev: Evidence) -> str:
    """重建GB7714格式引用"""
    authors_str = ", ".join(ev.authors) if ev.authors else "佚名"
    journal = ev.keywords[0] if ev.keywords else ""
    year = ev.year
    return f"{authors_str}. {ev.title}[J]. {journal}, {year}."


def _check_citation_consistency(
    full_text: str,
    evidence_list: list[Evidence],
) -> tuple[list[dict], list[str]]:
    """检查正文引用与参考文献的一致性"""
    missing_citations: list[dict] = []
    uncited_refs: list[str] = []

    if not full_text:
        return missing_citations, uncited_refs

    cited_ids = set()
    for ev in evidence_list:
        if f"【引用{ev.evidence_id}】" in full_text:
            cited_ids.add(ev.evidence_id)
        if f"[{ev.evidence_id}]" in full_text:
            cited_ids.add(ev.evidence_id)

    all_refs = re.findall(r'\[(\d+)\]', full_text)
    max_ref_count = max(len(evidence_list), len(all_refs))

    for i in range(1, max_ref_count + 1):
        if str(i) in all_refs or f"[{i}]" in full_text:
            if i > len(evidence_list):
                missing_citations.append({
                    "citation_index": i,
                    "issue": f"正文引用了 [{i}]，但参考文献列表中不存在",
                })

    uncited_ids = [e.evidence_id for e in evidence_list if e.evidence_id not in cited_ids]
    if uncited_ids:
        uncited = []
        for ev in evidence_list:
            if ev.evidence_id in uncited_ids:
                uncited.append(f"{ev.title} ({ev.evidence_id})")
        uncited_refs = uncited

    return missing_citations, uncited_refs


def _dict_to_evidence(d: dict) -> Evidence:
    """将字典转为 Evidence 对象"""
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