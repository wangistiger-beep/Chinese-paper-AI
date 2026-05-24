"""
大纲确认API - 论文大纲生成与用户确认
"""

import json
import os
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.config import PaperState
from core.models import PaperProject, PaperOutline
from core.workflow_engine import get_workflow_engine

from agents.outline_agent import TopJournalOutlineAgent
from agents.paper_type_agent import PaperTypeDecisionAgent
from agents.data_agent import DataAgent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/outline", tags=["大纲管理"])

_OUTLINE_AGENT = TopJournalOutlineAgent()
_PAPER_TYPE_AGENT = PaperTypeDecisionAgent()
_DATA_AGENT = DataAgent()

_OUTLINES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "storage", "outlines",
)
os.makedirs(_OUTLINES_DIR, exist_ok=True)


def _save_outline(project_id: str, outline: PaperOutline) -> None:
    """持久化大纲"""
    filepath = os.path.join(_OUTLINES_DIR, f"{project_id}.json")
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(outline.model_dump(mode="json"), f, ensure_ascii=False, indent=2)


def _load_outline(project_id: str) -> Optional[PaperOutline]:
    """加载已保存的大纲"""
    filepath = os.path.join(_OUTLINES_DIR, f"{project_id}.json")
    if not os.path.exists(filepath):
        return None
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return PaperOutline(**data)


class FeedbackRequest(BaseModel):
    """大纲修改意见"""
    feedback: str = Field(..., description="用户的修改意见或建议")
    target_section_id: Optional[str] = Field(default=None, description="针对特定章节的ID")


@router.post("/{project_id}/generate")
async def generate_outline(project_id: str):
    """生成论文大纲"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    # 状态校验：必须已完成意图解析
    allowed_states = [
        PaperState.INTENT_PARSED,
        PaperState.PAPER_TYPE_DECIDED,
        PaperState.RESEARCH_PLAN_GENERATED,
    ]
    if project.state not in allowed_states:
        raise HTTPException(
            status_code=400,
            detail=f"当前状态不支持生成大纲: {project.state.value}",
        )

    # 加载意图
    intent = _load_intent(project_id)
    if not intent:
        intent = {
            "topic": "研究主题",
            "keywords": [],
            "subjects": [],
            "data_condition": {"has_real_data": False, "data_type": "不确定"},
            "target_journal_level": "无明确目标",
            "paper_type_hint": "不确定",
        }

    # 确定论文类型
    paper_type_decision = getattr(project, "_paper_type_decision", None)
    if not paper_type_decision:
        paper_type_decision = await _PAPER_TYPE_AGENT.decide_paper_type(intent)
        setattr(project, "_paper_type_decision", paper_type_decision)

    paper_type = paper_type_decision.paper_type
    project.paper_type = paper_type_decision.paper_type

    success, _ = workflow.transition(project, PaperState.PAPER_TYPE_DECIDED)
    if not success:
        logger.warning(f"状态转换失败，继续执行: {project.id}")

    # 生成大纲
    outline = await _OUTLINE_AGENT.generate_outline(
        intent=intent,
        paper_type=paper_type,
    )

    project.outline = outline
    _save_outline(project_id, outline)

    success, msg = workflow.transition(project, PaperState.OUTLINE_GENERATED)
    if not success:
        logger.warning(f"状态转换到 OUTLINE_GENERATED 失败: {msg}")

    project.updated_at = datetime.now()
    logger.info(f"[{project_id}] 大纲生成完成: {outline.title}")

    return {
        "project_id": project_id,
        "state": project.state.value,
        "paper_type": paper_type,
        "paper_type_label": paper_type_decision.label,
        "paper_type_reason": paper_type_decision.reasoning,
        "outline": outline.model_dump(mode="json"),
    }


@router.get("/{project_id}")
async def get_outline(project_id: str):
    """获取当前大纲"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    outline = project.outline or _load_outline(project_id)

    if not outline:
        raise HTTPException(status_code=404, detail="尚未生成大纲")

    paper_type_label = ""
    if project.paper_type:
        from core.config import PAPER_TYPE_LABELS
        paper_type_label = PAPER_TYPE_LABELS.get(project.paper_type.value, "")

    return {
        "project_id": project_id,
        "state": project.state.value,
        "paper_type": project.paper_type.value if project.paper_type else None,
        "paper_type_label": paper_type_label,
        "outline": outline.model_dump(mode="json"),
        "is_confirmed": project.state in [
            PaperState.OUTLINE_CONFIRMED,
            PaperState.AUTOPILOT_LITERATURE,
        ],
    }


@router.post("/{project_id}/feedback")
async def submit_feedback(project_id: str, req: FeedbackRequest):
    """提交用户修改意见"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    if project.state not in [PaperState.OUTLINE_GENERATED, PaperState.USER_OUTLINE_FEEDBACK]:
        raise HTTPException(
            status_code=400,
            detail=f"当前状态不支持提交反馈: {project.state.value}",
        )

    outline = project.outline or _load_outline(project_id)
    if not outline:
        raise HTTPException(status_code=404, detail="尚未生成大纲")

    # 保存反馈
    feedbacks = getattr(project, "_feedbacks", [])
    feedbacks.append({
        "feedback": req.feedback,
        "target_section_id": req.target_section_id,
        "timestamp": datetime.now().isoformat(),
    })
    setattr(project, "_feedbacks", feedbacks)

    success, _ = workflow.transition(project, PaperState.USER_OUTLINE_FEEDBACK)

    # 存储反馈
    feedback_path = os.path.join(_OUTLINES_DIR, f"{project_id}_feedbacks.json")
    with open(feedback_path, "w", encoding="utf-8") as f:
        json.dump(feedbacks, f, ensure_ascii=False, indent=2)

    logger.info(f"[{project_id}] 大纲反馈已记录: {req.feedback[:50]}...")

    return {
        "success": True,
        "project_id": project_id,
        "state": project.state.value,
        "feedback_count": len(feedbacks),
        "message": "反馈已接收，请在确认前继续提出修改意见",
    }


@router.post("/{project_id}/confirm")
async def confirm_outline(project_id: str):
    """确认大纲，触发进入自动驾驶模式"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    allowed_states = [PaperState.OUTLINE_GENERATED, PaperState.USER_OUTLINE_FEEDBACK]
    if project.state not in allowed_states:
        raise HTTPException(
            status_code=400,
            detail=f"当前状态不支持确认大纲: {project.state.value}",
        )

    outline = project.outline or _load_outline(project_id)
    if not outline:
        raise HTTPException(status_code=404, detail="尚未生成大纲，请先生成")

    success, msg = workflow.transition(project, PaperState.OUTLINE_CONFIRMED)
    if not success:
        raise HTTPException(status_code=400, detail=msg)

    project.updated_at = datetime.now()

    # 保存确认标记
    confirm_path = os.path.join(_OUTLINES_DIR, f"{project_id}_confirmed.txt")
    with open(confirm_path, "w", encoding="utf-8") as f:
        f.write(datetime.now().isoformat())

    logger.info(f"[{project_id}] 大纲已确认，可进入自动驾驶")

    return {
        "success": True,
        "project_id": project_id,
        "state": project.state.value,
        "next_action": "autopilot",
        "message": "大纲已确认！现在可以启动自动驾驶模式自动生成论文",
    }


def _load_intent(project_id: str) -> Optional[dict]:
    """加载意图解析结果"""
    import os as _os
    intent_path = _os.path.join(
        _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))),
        "storage", "wizard_answers", f"{project_id}_intent.json",
    )
    if not _os.path.exists(intent_path):
        return None
    with open(intent_path, "r", encoding="utf-8") as f:
        return json.load(f)