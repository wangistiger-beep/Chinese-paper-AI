"""
项目仓库（V1.1.3 新增）

负责 PaperProject 的 JSON 持久化，
保存到 storage/projects/{project_id}/project.json
"""
import json
import logging
import os
from typing import Optional

from core.models import PaperProject

logger = logging.getLogger(__name__)

STORAGE_ROOT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "..",
    "storage",
    "projects",
)


def _get_storage_root() -> str:
    return os.path.abspath(STORAGE_ROOT)


class ProjectRepository:
    """项目仓库"""

    def __init__(self):
        os.makedirs(_get_storage_root(), exist_ok=True)

    def _get_path(self, project_id: str) -> str:
        return os.path.join(_get_storage_root(), project_id, "project.json")

    def get(self, project_id: str) -> Optional[PaperProject]:
        path = self._get_path(project_id)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return PaperProject.model_validate(data)
        except Exception as e:
            logger.error(f"项目加载失败: project={project_id}, error={e}")
            return None

    def save(self, project: PaperProject) -> None:
        project_dir = os.path.dirname(self._get_path(project.id))
        os.makedirs(project_dir, exist_ok=True)
        with open(self._get_path(project.id), "w", encoding="utf-8") as f:
            json.dump(project.model_dump(mode="json"), f, ensure_ascii=False, indent=2)
        logger.info(f"项目已保存: project={project.id}")

    def delete(self, project_id: str) -> bool:
        path = self._get_path(project_id)
        if os.path.exists(path):
            os.remove(path)
            return True
        return False

    def exists(self, project_id: str) -> bool:
        return os.path.exists(self._get_path(project_id))