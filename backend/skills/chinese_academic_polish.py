"""
中文论文学术润色技能

对论文全文进行学术化润色，优化用词、句式、逻辑连贯性。
调用 LLM 进行深层次语言优化，记录所有修改变更。

execute(context) -> {polished_text: str, changes_log: list}
"""

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)


async def execute(context: dict) -> dict:
    """
    执行中文论文学术润色技能

    Args:
        context: {
            "mock_mode": bool,              # 是否启用模拟模式
            "full_text": str,               # 待润色的论文全文
            "polish_level": str,            # 润色级别: "light" | "standard" | "deep"
            "focus_areas": list[str] | None, # 重点关注领域
            "project_id": str,              # 项目ID
        }

    Returns:
        {
            "polished_text": str,           # 润色后的全文
            "changes_log": list[dict],      # 修改记录
            "changes_count": int,           # 修改总数
            "original_words": int,          # 原文字数
            "polished_words": int,          # 润色后字数
            "polish_level": str,            # 使用的润色级别
        }
    """
    mock_mode = context.get("mock_mode", False)
    full_text = context.get("full_text", "")
    polish_level = context.get("polish_level", "standard")
    focus_areas = context.get("focus_areas", None)

    original_words = _count_chinese_words(full_text)

    if not full_text.strip():
        logger.warning("待润色文本为空")
        return {
            "polished_text": full_text,
            "changes_log": [],
            "changes_count": 0,
            "original_words": 0,
            "polished_words": 0,
            "polish_level": polish_level,
        }

    if mock_mode:
        logger.info("Mock模式：使用规则润色")
        polished_text, changes_log = _mock_polish(full_text, polish_level)
    else:
        try:
            polished_text, changes_log = await _llm_polish(
                full_text, polish_level, focus_areas
            )
        except Exception as e:
            logger.warning(f"LLM润色失败，使用规则润色回退: {e}")
            polished_text, changes_log = _mock_polish(full_text, polish_level)

    polished_words = _count_chinese_words(polished_text)

    return {
        "polished_text": polished_text,
        "changes_log": changes_log,
        "changes_count": len(changes_log),
        "original_words": original_words,
        "polished_words": polished_words,
        "polish_level": polish_level,
    }


async def _llm_polish(
    full_text: str,
    polish_level: str,
    focus_areas: list[str] | None,
) -> tuple[str, list[dict]]:
    """调用LLM进行学术润色"""
    from core.model_router import get_router

    level_instructions = {
        "light": "仅修正明显的语病、错别字和格式错误，尽量保持原文风格",
        "standard": "优化句式结构，提升用词学术性，增强段落间逻辑连贯性",
        "deep": "全面重构表达方式，使用高水平学术语言，优化论证层次和逻辑递进",
    }

    instruction = level_instructions.get(polish_level, level_instructions["standard"])

    prompt = f"""请对以下中文学术论文进行润色。

【润色级别】{polish_level} - {instruction}

【重点关注】{', '.join(focus_areas) if focus_areas else '语法、用词、句式、逻辑连贯性'}

【润色要求】
1. 保持原文的核心观点和论证结构不变
2. 修正语法错误、用词不当、句式不流畅之处
3. 增强学术表达的规范性和专业性
4. 确保段落间逻辑过渡自然
5. 统一术语和概念的使用

【原文】
{full_text[:5000]}

请输出润色后的全文，并在末尾以JSON格式附上修改日志：
---CHANGES---
{{"changes": [{{"location": "位置描述", "original": "原文片段", "revised": "修改后片段", "reason": "修改原因"}}]}}"""

    try:
        router = get_router()
        result = await router.generate(
            prompt=prompt,
            task_type="polishing",
            system_prompt=(
                "你是中文核心期刊资深文字编辑，擅长学术论文的语言润色。"
                "要求在保持原意的基础上，提升表达的学术性、规范性和流畅度。"
            ),
            temperature=0.3,
            max_tokens=4096,
        )

        changes_log = _parse_changes(result)

        if "---CHANGES---" in result:
            result = result.split("---CHANGES---")[0].strip()

        logger.info(f"LLM润色完成: 原{_count_chinese_words(full_text)}字 → 新{_count_chinese_words(result)}字")
        return result, changes_log

    except Exception:
        raise


def _parse_changes(result: str) -> list[dict]:
    """解析修改日志"""
    import json
    changes = []
    if "---CHANGES---" in result:
        json_part = result.split("---CHANGES---")[-1].strip()
        try:
            if "{" in json_part:
                data = json.loads(json_part[json_part.find("{"):json_part.rfind("}") + 1])
                changes = data.get("changes", [])
        except json.JSONDecodeError:
            pass
    return changes


def _mock_polish(full_text: str, polish_level: str) -> tuple[str, list[dict]]:
    """模拟润色：基于规则的文本优化"""
    changes_log: list[dict] = []

    result = full_text

    replacements = [
        ("进行.研究", "开展研究", "学术表达更规范"),
        ("很多", "诸多", "提升用词学术性"),
        ("所以", "因此", "增强逻辑衔接"),
        ("但是", "然而", "提升用词学术性"),
        ("大家认为", "学界普遍认为", "提升表达严谨性"),
        ("我觉得", "本研究认为", "符合学术写作规范"),
        ("很重要", "具有重要的理论意义与实践价值", "提升表达深度"),
        ("可以看出来", "由此可知", "增强逻辑表达"),
        ("不一样", "存在显著差异", "提升学术规范性"),
    ]

    for original, replacement, reason in replacements:
        if original in result:
            result = result.replace(original, replacement)
            changes_log.append({
                "location": "全文",
                "original": original,
                "revised": replacement,
                "reason": reason,
            })

    if polish_level == "deep":
        lines = result.split("\n")
        new_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                if "。" in stripped and len(stripped) > 80:
                    sentences = stripped.split("。")
                    sentences = [s + "。" for s in sentences if s.strip()]
                    new_lines.extend(sentences)
                else:
                    new_lines.append(line)
            else:
                new_lines.append(line)
        result = "\n".join(new_lines)
        changes_log.append({
            "location": "全文",
            "original": "长句合并",
            "revised": "拆分长句，优化阅读节奏",
            "reason": "深度润色：改善句子长度和可读性",
        })

    return result, changes_log


def _count_chinese_words(text: str) -> int:
    """统计中文字数"""
    chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
    return len(chinese_chars) + len(re.findall(r'[a-zA-Z0-9]+', text))