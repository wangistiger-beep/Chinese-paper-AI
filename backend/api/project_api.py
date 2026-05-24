"""
项目管理API - 论文项目的增删查
"""

import json
import os
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.config import PaperState, PaperType, SystemConfig
from core.models import PaperProject
from core.workflow_engine import get_workflow_engine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/projects", tags=["项目管理"])

_STORAGE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "storage", "projects"
)
os.makedirs(_STORAGE_DIR, exist_ok=True)


def _save_project(project: PaperProject) -> None:
    """持久化项目到文件"""
    filepath = os.path.join(_STORAGE_DIR, f"{project.id}.json")
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(project.model_dump(mode="json"), f, ensure_ascii=False, indent=2)


def _load_project(project_id: str) -> Optional[PaperProject]:
    """从文件加载项目"""
    filepath = os.path.join(_STORAGE_DIR, f"{project_id}.json")
    if not os.path.exists(filepath):
        return None
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return PaperProject(**data)


def _load_all_projects() -> list[PaperProject]:
    """加载所有持久化的项目"""
    projects = []
    if not os.path.exists(_STORAGE_DIR):
        return projects
    for filename in os.listdir(_STORAGE_DIR):
        if filename.endswith(".json"):
            project = _load_project(filename.replace(".json", ""))
            if project:
                projects.append(project)
    return projects


class ProjectSummary(BaseModel):
    """项目摘要（列表返回）"""
    id: str
    title: str
    paper_type: Optional[str] = None
    state: str
    state_label: str
    created_at: str
    updated_at: str


@router.get("", response_model=list[ProjectSummary])
async def list_projects():
    """列出所有论文项目"""
    workflow = get_workflow_engine()

    in_memory = workflow.list_projects()
    file_projects = _load_all_projects()

    file_map = {p.id: p for p in file_projects}
    for p in in_memory:
        file_map[p.id] = p

    summaries = []
    for project in file_map.values():
        summaries.append(ProjectSummary(
            id=project.id,
            title=project.title,
            paper_type=project.paper_type.value if project.paper_type else None,
            state=project.state.value,
            state_label=workflow.get_state_label(project.state),
            created_at=project.created_at.isoformat(),
            updated_at=project.updated_at.isoformat(),
        ))

    summaries.sort(key=lambda s: s.updated_at, reverse=True)
    return summaries


@router.get("/{project_id}")
async def get_project(project_id: str):
    """获取项目详细信息"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        project = _load_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")

    return {
        "id": project.id,
        "title": project.title,
        "paper_type": project.paper_type.value if project.paper_type else None,
        "state": project.state.value,
        "state_label": workflow.get_state_label(project.state),
        "wizard_answer_count": len(project.wizard_answers),
        "has_outline": project.outline is not None,
        "outline": project.outline.model_dump(mode="json") if project.outline else None,
        "draft_word_count": len(project.draft_content) if project.draft_content else 0,
        "quality_report_count": len(project.quality_reports),
        "autopilot_progress": (
            project.autopilot_progress.model_dump(mode="json")
            if project.autopilot_progress else None
        ),
        "created_at": project.created_at.isoformat(),
        "updated_at": project.updated_at.isoformat(),
    }


@router.delete("/{project_id}")
async def delete_project(project_id: str):
    """删除论文项目"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    filepath = os.path.join(_STORAGE_DIR, f"{project_id}.json")
    if os.path.exists(filepath):
        os.remove(filepath)

    if project:
        workflow._projects.pop(project_id, None)

    logger.info(f"项目已删除: {project_id}")
    return {"success": True, "message": f"项目 {project_id} 已删除"}