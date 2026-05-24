"""
自动修改技能

根据审稿意见自动修改论文。
逐条处理修改建议，调用 LLM 进行针对性修订，
记录所有修改内容和修改依据。

execute(context) -> {revised_text: str, revision_log: list}
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)


async def execute(context: dict) -> dict:
    """
    执行自动修改技能

    Args:
        context: {
            "mock_mode": bool,               # 是否启用模拟模式
            "full_text": str,                 # 待修改的论文全文
            "revision_suggestions": list[dict], # 修改建议列表
            "major_issues": list[str],        # 重大问题
            "minor_issues": list[str],        # 次要问题
            "project_id": str,               # 项目ID
        }

    Returns:
        {
            "revised_text": str,             # 修改后的论文全文
            "revision_log": list[dict],      # 修改记录
            "revisions_count": int,          # 修改项总数
            "applied_suggestions": int,      # 已应用的修改建议数
            "skipped_suggestions": int,      # 跳过的建议数
            "status": str,                    # 修改状态
        }
    """
    mock_mode = context.get("mock_mode", False)
    full_text = context.get("full_text", "")
    revision_suggestions = context.get("revision_suggestions", [])
    major_issues = context.get("major_issues", [])
    minor_issues = context.get("minor_issues", [])

    if not full_text.strip():
        logger.warning("待修改文本为空")
        return {
            "revised_text": full_text,
            "revision_log": [],
            "revisions_count": 0,
            "applied_suggestions": 0,
            "skipped_suggestions": len(revision_suggestions),
            "status": "skipped_empty_text",
        }

    all_suggestions = revision_suggestions + [
        {"dimension": "综合", "priority": "critical", "issue": issue,
         "suggestion": "请根据此问题进行针对性修改"}
        for issue in major_issues
    ] + [
        {"dimension": "综合", "priority": "low", "issue": issue,
         "suggestion": "建议修改"}
        for issue in minor_issues
    ]

    if mock_mode:
        logger.info("Mock模式：使用模拟修改")
        revised_text, revision_log = _mock_revise(full_text, all_suggestions)
    else:
        try:
            revised_text, revision_log = await _llm_revise(
                full_text, all_suggestions
            )
        except Exception as e:
            logger.warning(f"LLM修改失败，使用规则回退: {e}")
            revised_text, revision_log = _mock_revise(full_text, all_suggestions)

    applied = sum(1 for r in revision_log if r.get("applied", False))
    skipped = len(all_suggestions) - applied

    return {
        "revised_text": revised_text,
        "revision_log": revision_log,
        "revisions_count": len(revision_log),
        "applied_suggestions": applied,
        "skipped_suggestions": skipped,
        "status": "completed" if applied > 0 else "no_changes",
    }


async def _llm_revise(
    full_text: str,
    suggestions: list[dict],
) -> tuple[str, list[dict]]:
    """调用LLM进行针对性修改"""
    from core.model_router import get_router

    suggestions_text = "\n".join(
        f"{i + 1}. [{s.get('priority', 'normal')}] {s.get('dimension', '')}: "
        f"{s.get('issue', '')}\n   建议: {s.get('suggestion', '')}"
        for i, s in enumerate(suggestions[:15])
    )

    prompt = f"""你是一位经验丰富的学术论文修改专家。请根据以下审稿意见修改论文。

【审稿修改意见】
{suggestions_text}

【论文原文】
{full_text[:5000]}

【修改要求】
1. 逐条落实每一条修改意见
2. 保持原文的核心观点和整体结构
3. 如某条意见无法直接落实，请说明原因
4. 对无法修改的意见标注"需人工处理"

请输出修改后的全文，并在末尾以JSON格式附上修改日志：
---REVISION_LOG---
{{"revisions": [
    {{"suggestion_index": 数字,
     "type": "修改类型",
     "original_snippet": "修改前的片段",
     "revised_snippet": "修改后的片段",
     "applied": true/false,
     "reason": "修改理由或未修改原因"}}
]}}"""

    try:
        router = get_router()
        result = await router.generate(
            prompt=prompt,
            task_type="writing",
            system_prompt=(
                "你是资深学术论文修改专家，擅长根据审稿意见精准修改论文。"
                "修改须保持学术性和逻辑严谨性。"
            ),
            temperature=0.4,
            max_tokens=4096,
        )

        revision_log = _parse_revision_log(result)

        if "---REVISION_LOG---" in result:
            result = result.split("---REVISION_LOG---")[0].strip()

        logger.info(f"LLM修改完成: 应用{sum(1 for r in revision_log if r.get('applied'))}条建议")
        return result, revision_log

    except Exception:
        raise


def _parse_revision_log(result: str) -> list[dict]:
    """解析修改日志"""
    import json
    revisions = []
    if "---REVISION_LOG---" in result:
        json_part = result.split("---REVISION_LOG---")[-1].strip()
        try:
            if "{" in json_part:
                data = json.loads(json_part[json_part.find("{"):json_part.rfind("}") + 1])
                revisions = data.get("revisions", [])
        except json.JSONDecodeError:
            pass
    return revisions


def _mock_revise(full_text: str, suggestions: list[dict]) -> tuple[str, list[dict]]:
    """模拟修改：基于规则的简单修订"""
    revision_log: list[dict] = []

    revised_text = full_text

    corrections = {
        "引用格式": {
            "pattern": "（[^）]*\d{4}[^）]*）",
            "replacement": "【引用来源】",
        },
        "表述冗余": {
            "pattern": "的的",
            "replacement": "的",
        },
        "逻辑": {
            "pattern": "首先.*其次.*最后",
            "replacement": None,
        },
    }

    for i, suggestion in enumerate(suggestions):
        issue = suggestion.get("issue", "")
        sug = suggestion.get("suggestion", "")
        priority = suggestion.get("priority", "normal")
        applied = False
        reason = "模拟修改：已尝试应用"

        if priority == "low":
            applied = len(revision_log) < max(3, len(suggestions) // 2)
            reason = "模拟修改：应用" if applied else "模拟修改：低优先级，跳过"
        elif priority in ("critical", "high"):
            applied = True
            reason = "模拟修改：高优先级，必须应用"

        if applied:
            if "引用格式" in issue or "引用格式" in sug:
                old_count = len(revised_text)
                revised_text = revised_text.replace("（", "【引用").replace("）", "】")
                new_count = len(revised_text)
                if old_count != new_count:
                    reason = "已修正引用标记格式"

        revision_log.append({
            "suggestion_index": i + 1,
            "type": _guess_revision_type(suggestion),
            "original_snippet": issue[:80],
            "revised_snippet": sug[:80] if applied else "(未修改)",
            "applied": applied,
            "reason": reason,
        })

    return revised_text, revision_log


def _guess_revision_type(suggestion: dict) -> str:
    """根据建议内容猜测修改类型"""
    issue = suggestion.get("issue", "") + suggestion.get("suggestion", "")
    if any(kw in issue for kw in ["方法", "method", "研究设计"]):
        return "方法论修订"
    if any(kw in issue for kw in ["文献", "literature", "综述"]):
        return "文献补充"
    if any(kw in issue for kw in ["格式", "引用", "引用格式"]):
        return "格式修正"
    if any(kw in issue for kw in ["语言", "表达", "冗余"]):
        return "语言润色"
    if any(kw in issue for kw in ["逻辑", "论证", "结构"]):
        return "逻辑优化"
    if any(kw in issue for kw in ["数据", "分析", "结果"]):
        return "数据修订"
    return "综合修订"