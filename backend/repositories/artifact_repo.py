"""
产物仓库（V1.1.3 新增）

负责 Artifact 的 JSON 持久化，
保存到 storage/projects/{project_id}/artifacts.json
"""
import json
import logging
import os
from typing import Any, Optional

logger = logging.getLogger(__name__)

STORAGE_ROOT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "..",
    "storage",
    "projects",
)


def _get_storage_root() -> str:
    return os.path.abspath(STORAGE_ROOT)


class ArtifactRepository:
    """产物仓库"""

    def __init__(self, project_id: str):
        self.project_id = project_id
        self._project_dir = os.path.join(_get_storage_root(), project_id)
        self._artifact_path = os.path.join(self._project_dir, "artifacts.json")
        os.makedirs(self._project_dir, exist_ok=True)

    def load(self) -> list[dict]:
        if not os.path.exists(self._artifact_path):
            return []
        try:
            with open(self._artifact_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"产物加载失败: project={self.project_id}, error={e}")
            return []

    def save(self, artifacts: list[dict]) -> None:
        with open(self._artifact_path, "w", encoding="utf-8") as f:
            json.dump(artifacts, f, ensure_ascii=False, indent=2)
        logger.info(f"产物已保存: project={self.project_id}, count={len(artifacts)}")

    def append(self, artifact: dict) -> None:
        items = self.load()
        items.append(artifact)
        self.save(items)

    def exists(self) -> bool:
        return os.path.exists(self._artifact_path)