"""
工作流服务（V1.1.3 新增）

封装 WorkflowEngine，提供统一的状态校验和转换入口。
所有 API 层必须通过此服务进行状态操作。
"""
import logging
from typing import Optional

from core.config import PaperState
from core.models import PaperProject
from core.workflow_engine import get_workflow_engine, WorkflowEngine
from repositories.project_repo import ProjectRepository

logger = logging.getLogger(__name__)


class WorkflowTransitionError(Exception):
    """工作流状态转换错误"""
    def __init__(self, current: str, target: str, allowed_from: list[str]):
        self.current = current
        self.target = target
        self.allowed_from = allowed_from
        msg = (
            f"不允许的状态转换: {current} -> {target}。"
            f"当前状态 {current}，目标状态 {target} 只能从以下状态到达: {allowed_from}"
        )
        super().__init__(msg)


class WorkflowService:
    """工作流服务：状态管理与转换"""

    def __init__(self):
        self._engine = get_workflow_engine()
        self._project_repo = ProjectRepository()

    @property
    def engine(self) -> WorkflowEngine:
        return self._engine

    def get_project(self, project_id: str) -> Optional[PaperProject]:
        project = self._engine.get_project(project_id)
        if project is None:
            project = self._project_repo.get(project_id)
            if project:
                self._engine.register_project(project)
        return project

    def require_project(self, project_id: str) -> PaperProject:
        project = self.get_project(project_id)
        if project is None:
            raise ValueError(f"项目不存在: {project_id}")
        return project

    def get_state(self, project_id: str) -> PaperState:
        project = self.require_project(project_id)
        return project.state

    def require_transition(
        self,
        project_id: str,
        target_state: PaperState,
    ) -> PaperProject:
        """要求状态转换，不满足则抛出 WorkflowTransitionError"""
        project = self.require_project(project_id)

        if not self._engine.can_transition(project.state, target_state):
            from core.workflow_engine import STATE_TRANSITIONS
            allowed_from = [
                s.value for s in STATE_TRANSITIONS.get(target_state, [])
            ]
            raise WorkflowTransitionError(
                current=project.state.value,
                target=target_state.value,
                allowed_from=allowed_from,
            )

        success, msg = self._engine.transition(project, target_state)
        if not success:
            raise WorkflowTransitionError(
                current=project.state.value,
                target=target_state.value,
                allowed_from=["(转换失败)"],
            )
        self._project_repo.save(project)
        return project

    def require_at_least(self, project_id: str, minimum_state: PaperState) -> PaperProject:
        """要求项目至少处于某个状态"""
        project = self.require_project(project_id)
        state_order = list(PaperState)
        try:
            current_idx = state_order.index(project.state)
            min_idx = state_order.index(minimum_state)
            if current_idx < min_idx:
                raise WorkflowTransitionError(
                    current=project.state.value,
                    target=minimum_state.value,
                    allowed_from=[f"至少处于 {minimum_state.value}"],
                )
        except ValueError:
            pass
        return project

    def register_project(self, project: PaperProject) -> None:
        self._engine.register_project(project)
        self._project_repo.save(project)

    def save_project(self, project: PaperProject) -> None:
        self._project_repo.save(project)


_workflow_service: Optional[WorkflowService] = None


def get_workflow_service() -> WorkflowService:
    global _workflow_service
    if _workflow_service is None:
        _workflow_service = WorkflowService()
    return _workflow_service


def reset_workflow_service() -> None:
    global _workflow_service
    _workflow_service = None