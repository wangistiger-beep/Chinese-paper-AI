"""
小白问答技能

调用 BeginnerGuideAgent 生成结构化引导问题，
验证用户回答的完整性，支持分步推进。

execute(context) -> {questions: list, current_group: int}
"""

import logging
from typing import Any

from agents.beginner_guide_agent import BeginnerGuideAgent

logger = logging.getLogger(__name__)

DEFAULT_MOCK_QUESTIONS: list[dict] = [
    {
        "group_id": "g1_basic_direction",
        "group_title": "论文基本方向（Mock）",
        "questions": [
            {
                "id": "q1_1",
                "question_text": "你大概想写什么方向的研究论文？",
                "explanation": "说说你脑海中的大致方向就好。",
                "type": "text",
                "options": [],
                "allow_uncertain": True,
            },
            {
                "id": "q1_2",
                "question_text": "你希望通过这篇论文解决什么问题？",
                "explanation": "给个大概方向就行。",
                "type": "text",
                "options": [],
                "allow_uncertain": True,
            },
            {
                "id": "q1_3",
                "question_text": "你的学科背景是什么？",
                "explanation": "帮助我们推荐合适的期刊和写作风格。",
                "type": "choice",
                "options": [
                    {"label": "教育学", "value": "education", "description": ""},
                    {"label": "管理学", "value": "management", "description": ""},
                    {"label": "经济学", "value": "economics", "description": ""},
                    {"label": "工学/理学", "value": "engineering_science", "description": ""},
                    {"label": "其他/不确定", "value": "other", "description": ""},
                ],
                "allow_uncertain": True,
            },
        ],
    },
]


async def execute(context: dict) -> dict:
    """
    执行小白问答技能

    Args:
        context: {
            "mock_mode": bool,            # 是否启用模拟模式
            "current_group": int,          # 当前问答组索引 (0-based)
            "previous_answers": list[dict], # 已有回答 [{question_id, answer}, ...]
            "project_id": str,             # 项目ID
        }

    Returns:
        {
            "questions": list[dict],       # 完整问答列表
            "current_group": int,          # 当前组索引
            "group_title": str,            # 当前组标题
            "current_questions": list[dict], # 当前组的问题列表
            "total_groups": int,           # 总组数
            "is_last_group": bool,         # 是否为最后一组
            "validation": dict,            # 回答完整性验证结果
        }
    """
    mock_mode = context.get("mock_mode", False)
    current_group = context.get("current_group", 0)
    previous_answers = context.get("previous_answers", [])

    if mock_mode:
        questions = DEFAULT_MOCK_QUESTIONS
        logger.info("Mock模式：使用预设问题列表")
    else:
        try:
            agent = BeginnerGuideAgent()
            questions = agent.get_questionnaire()
        except Exception as e:
            logger.warning(f"Agent 初始化失败，使用Mock回退: {e}")
            questions = DEFAULT_MOCK_QUESTIONS

    total_groups = len(questions)
    is_last_group = current_group >= total_groups - 1

    current_group_data = questions[current_group] if current_group < total_groups else questions[-1]
    current_questions = current_group_data.get("questions", [])

    validation = _validate_answers(current_group_data, previous_answers, current_group)

    return {
        "questions": questions,
        "current_group": current_group,
        "group_title": current_group_data.get("group_title", ""),
        "current_questions": current_questions,
        "total_groups": total_groups,
        "is_last_group": is_last_group,
        "validation": validation,
    }


def _validate_answers(
    group_data: dict,
    previous_answers: list[dict],
    group_index: int,
) -> dict:
    """验证当前组回答的完整性"""
    answered_ids = {
        a.get("question_id", "") for a in previous_answers
        if a.get("answer", "").strip()
    }

    required_ids = []
    optional_ids = []

    for q in group_data.get("questions", []):
        qid = q["id"]
        if q.get("allow_uncertain", True):
            optional_ids.append(qid)
        else:
            required_ids.append(qid)

    missing_required = [qid for qid in required_ids if qid not in answered_ids]
    answered_optional = sum(1 for qid in optional_ids if qid in answered_ids)

    total = len(required_ids) + len(optional_ids)
    answered_total = (len(required_ids) - len(missing_required)) + answered_optional

    return {
        "answered_count": answered_total,
        "total_count": total,
        "completion_ratio": round(answered_total / max(total, 1), 2),
        "missing_required": missing_required,
        "can_proceed": len(missing_required) == 0,
        "hint": (
            f"还有 {len(missing_required)} 个必答问题未完成"
            if missing_required else "当前组回答完整，可以进入下一组"
        ),
    }