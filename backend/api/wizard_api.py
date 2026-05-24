"""
小白问答API - 新手引导问答流程
"""

import json
import os
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.config import PaperState
from core.models import PaperProject, WizardAnswer
from core.workflow_engine import get_workflow_engine

from agents.beginner_guide_agent import BeginnerGuideAgent
from agents.intent_parser_agent import IntentParserAgent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/wizard", tags=["小白问答"])

_ANSWERS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "storage", "wizard_answers",
)
os.makedirs(_ANSWERS_DIR, exist_ok=True)

_guide_agent = BeginnerGuideAgent()
_intent_agent = IntentParserAgent()

QUESTIONNAIRE = _guide_agent.get_questionnaire()
TOTAL_GROUPS = len(QUESTIONNAIRE)


def _current_group_index(project: PaperProject) -> int:
    """根据已回答的问题数量计算当前所在组"""
    answered_ids = {a.question_id for a in project.wizard_answers}
    for i, group in enumerate(QUESTIONNAIRE):
        group_qids = {q["id"] for q in group["questions"]}
        if not group_qids.issubset(answered_ids):
            return i
    return TOTAL_GROUPS - 1


def _save_answers(project_id: str, answers: list[WizardAnswer]) -> None:
    """持久化问答记录"""
    filepath = os.path.join(_ANSWERS_DIR, f"{project_id}.json")
    data = [a.model_dump(mode="json") for a in answers]
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _load_answers(project_id: str) -> list[WizardAnswer]:
    """加载问答记录"""
    filepath = os.path.join(_ANSWERS_DIR, f"{project_id}.json")
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [WizardAnswer(**item) for item in data]


class WizardStartResponse(BaseModel):
    """开始问答响应"""
    project_id: str
    current_group: int
    group_title: str
    questions: list[dict]
    total_groups: int
    progress_percent: float


class AnswerRequest(BaseModel):
    """提交答案请求"""
    question_id: str = Field(..., description="问题ID")
    answer: str = Field(..., description="用户回答")
    user_comment: Optional[str] = Field(default=None, description="补充说明")


class AnswerResponse(BaseModel):
    """提交答案响应"""
    success: bool
    answered_count: int
    is_group_complete: bool
    next_group: Optional[int] = None
    next_group_title: Optional[str] = None
    next_questions: Optional[list[dict]] = None
    is_all_complete: bool = False
    progress_percent: float = 0.0


@router.post("/start", response_model=WizardStartResponse)
async def start_wizard():
    """
    开始问答流程：
    创建新项目，返回 project_id 和第一组问题
    """
    workflow = get_workflow_engine()

    project = PaperProject(
        title="未命名论文",
        state=PaperState.BEGINNER_WIZARD,
    )
    workflow.register_project(project)
    logger.info(f"新项目创建: {project.id}")

    first_group = QUESTIONNAIRE[0]

    return WizardStartResponse(
        project_id=project.id,
        current_group=0,
        group_title=first_group["group_title"],
        questions=first_group["questions"],
        total_groups=TOTAL_GROUPS,
        progress_percent=0.0,
    )


@router.get("/{project_id}/questions")
async def get_questions(project_id: str):
    """获取当前组问题"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    if project.state not in [PaperState.START, PaperState.BEGINNER_WIZARD, PaperState.INTENT_PARSED]:
        raise HTTPException(
            status_code=400,
            detail=f"当前状态不支持问答: {project.state.value}",
        )

    group_idx = _current_group_index(project)
    if group_idx >= TOTAL_GROUPS:
        raise HTTPException(status_code=400, detail="所有问题已回答完毕")

    group = QUESTIONNAIRE[group_idx]
    answered = len(project.wizard_answers)
    total_questions = sum(len(g["questions"]) for g in QUESTIONNAIRE)

    return {
        "project_id": project_id,
        "current_group": group_idx,
        "group_title": group["group_title"],
        "questions": group["questions"],
        "total_groups": TOTAL_GROUPS,
        "is_last_group": group_idx == TOTAL_GROUPS - 1,
        "answered_count": answered,
        "total_questions": total_questions,
        "progress_percent": round(answered / max(total_questions, 1) * 100, 1),
    }


@router.post("/{project_id}/answer", response_model=AnswerResponse)
async def submit_answer(project_id: str, req: AnswerRequest):
    """提交当前问题答案"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    current_group_idx = _current_group_index(project)

    # 标准化回答
    translated = _guide_agent.translate_answer(req.question_id, req.answer)

    # 记录答案
    wizard_answer = WizardAnswer(
        step_id=f"group_{current_group_idx}",
        question_id=req.question_id,
        answer=translated,
        user_comment=req.user_comment,
    )
    project.wizard_answers.append(wizard_answer)
    project.state = PaperState.BEGINNER_WIZARD
    project.updated_at = datetime.now()

    _save_answers(project_id, project.wizard_answers)

    # 计算进度
    total_questions = sum(len(g["questions"]) for g in QUESTIONNAIRE)
    answered_count = len(project.wizard_answers)

    # 判断当前组是否完成
    current_group = QUESTIONNAIRE[current_group_idx]
    current_group_qids = {q["id"] for q in current_group["questions"]}
    answered_qids = {a.question_id for a in project.wizard_answers}
    is_group_complete = current_group_qids.issubset(answered_qids)

    next_group = None
    next_group_title = None
    next_questions = None
    is_all_complete = False

    if is_group_complete:
        next_group = current_group_idx + 1
        if next_group < TOTAL_GROUPS:
            next_group_data = QUESTIONNAIRE[next_group]
            next_group_title = next_group_data["group_title"]
            next_questions = next_group_data["questions"]
        else:
            is_all_complete = True

    logger.info(
        f"[{project_id}] 问答进度: {answered_count}/{total_questions} "
        f"(组{current_group_idx + 1}={'完成' if is_group_complete else '进行中'})"
    )

    return AnswerResponse(
        success=True,
        answered_count=answered_count,
        is_group_complete=is_group_complete,
        next_group=next_group,
        next_group_title=next_group_title,
        next_questions=next_questions,
        is_all_complete=is_all_complete,
        progress_percent=round(answered_count / max(total_questions, 1) * 100, 1),
    )


@router.get("/{project_id}/progress")
async def get_progress(project_id: str):
    """获取问答进度"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    total_questions = sum(len(g["questions"]) for g in QUESTIONNAIRE)
    answered_count = len(project.wizard_answers)
    group_idx = _current_group_index(project)

    answered_ids = {a.question_id for a in project.wizard_answers}

    groups_status = []
    for i, group in enumerate(QUESTIONNAIRE):
        group_qids = {q["id"] for q in group["questions"]}
        completed = group_qids.issubset(answered_ids)
        groups_status.append({
            "group_id": group["group_id"],
            "group_title": group["group_title"],
            "index": i,
            "completed": completed,
            "current": i == group_idx,
        })

    return {
        "project_id": project_id,
        "current_group": group_idx,
        "current_group_title": QUESTIONNAIRE[group_idx]["group_title"] if group_idx < TOTAL_GROUPS else "已完成",
        "answered_count": answered_count,
        "total_questions": total_questions,
        "progress_percent": round(answered_count / max(total_questions, 1) * 100, 1),
        "groups": groups_status,
        "is_all_complete": answered_count >= total_questions,
    }


@router.post("/{project_id}/complete")
async def complete_wizard(project_id: str):
    """完成所有问答，触发意图解析"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    if not project.wizard_answers:
        raise HTTPException(status_code=400, detail="尚未回答任何问题")

    total_questions = sum(len(g["questions"]) for g in QUESTIONNAIRE)
    if len(project.wizard_answers) < total_questions:
        remaining = total_questions - len(project.wizard_answers)
        raise HTTPException(
            status_code=400,
            detail=f"还有 {remaining} 个问题未回答，请完成所有问题后再提交",
        )

    success, msg = workflow.transition(project, PaperState.INTENT_PARSED)
    if not success:
        raise HTTPException(status_code=400, detail=msg)

    # 执行意图解析
    intent = await _intent_agent.parse_research_intent(project.wizard_answers)
    setattr(project, "_intent", intent)

    # 保存意图解析结果
    intent_path = os.path.join(_ANSWERS_DIR, f"{project_id}_intent.json")
    with open(intent_path, "w", encoding="utf-8") as f:
        json.dump(intent, f, ensure_ascii=False, indent=2)

    logger.info(f"[{project_id}] 问答完成，意图已解析: {intent.get('topic', '?')}")

    return {
        "success": True,
        "project_id": project_id,
        "state": project.state.value,
        "intent": {
            "topic": intent.get("topic", ""),
            "problem": intent.get("problem", ""),
            "paper_type_hint": intent.get("paper_type_hint", ""),
            "keywords": intent.get("keywords", []),
            "data_condition": intent.get("data_condition", {}),
            "target_journal_level": intent.get("target_journal_level", ""),
        },
        "message": "意图解析完成，可以开始生成大纲",
    }