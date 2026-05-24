"""
检查点管理器（V1.1 工程加固）

负责工作流运行状态的持久化保存与恢复：
- 每一步执行后自动保存检查点
- 支持从任意检查点恢复运行
- 检查点文件存储为 JSON 格式
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from core.models import WorkflowRun, WorkflowStepRun

logger = logging.getLogger(__name__)

# 默认检查点存储目录（V1.1.3: 项目级别隔离）
DEFAULT_CHECKPOINT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "storage",
    "projects",
)


class CheckpointManager:
    """检查点管理器 - 保存和恢复工作流状态（V1.1.3: 项目级别存储）"""

    def __init__(self, storage_dir: str | None = None):
        self._base_dir = storage_dir or DEFAULT_CHECKPOINT_DIR
        os.makedirs(self._base_dir, exist_ok=True)

    def _get_checkpoint_path(self, project_id: str) -> str:
        """获取项目的检查点文件路径（项目级别隔离）"""
        project_checkpoint_dir = os.path.join(self._base_dir, project_id, "checkpoints")
        os.makedirs(project_checkpoint_dir, exist_ok=True)
        return os.path.join(project_checkpoint_dir, "workflow_checkpoint.json")

    async def save_checkpoint(self, run, step) -> None:
        """
        保存工作流检查点

        Args:
            run: WorkflowRun 实例
            step: WorkflowStepRun 当前步骤实例
        """
        filepath = self._get_checkpoint_path(run.project_id)

        checkpoint_data = {
            "project_id": run.project_id,
            "saved_at": datetime.now().isoformat(),
            "run": run.model_dump(mode="json"),
            "last_step": step.model_dump(mode="json") if step else None,
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(checkpoint_data, f, ensure_ascii=False, indent=2)

        logger.info(f"检查点已保存: project={run.project_id}, step_index={run.current_step_index}")

    async def load_checkpoint(self, project_id: str):
        """
        加载工作流检查点

        Args:
            project_id: 项目ID

        Returns:
            WorkflowRun 或 None（如果检查点不存在）
        """
        filepath = self._get_checkpoint_path(project_id)
        if not os.path.exists(filepath):
            logger.info(f"检查点不存在: project={project_id}")
            return None

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            run = WorkflowRun.model_validate(data["run"])
            logger.info(f"检查点已加载: project={project_id}, step_index={run.current_step_index}")
            return run
        except Exception as e:
            logger.error(f"检查点加载失败: project={project_id}, error={e}")
            return None

    async def list_checkpoints(self, project_id: str) -> list[dict]:
        """
        列出项目的检查点历史

        Args:
            project_id: 项目ID

        Returns:
            检查点信息列表
        """
        filepath = self._get_checkpoint_path(project_id)
        if not os.path.exists(filepath):
            return []

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            return [{
                "project_id": data.get("project_id", ""),
                "saved_at": data.get("saved_at", ""),
                "status": data.get("run", {}).get("status", "unknown"),
                "current_step_index": data.get("run", {}).get("current_step_index", 0),
                "total_steps": data.get("run", {}).get("total_steps", 0),
            }]
        except Exception as e:
            logger.error(f"列出检查点失败: project={project_id}, error={e}")
            return []

    async def delete_checkpoint(self, project_id: str) -> None:
        """
        删除项目的检查点

        Args:
            project_id: 项目ID
        """
        filepath = self._get_checkpoint_path(project_id)
        if os.path.exists(filepath):
            os.remove(filepath)
            logger.info(f"检查点已删除: project={project_id}")