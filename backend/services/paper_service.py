"""
论文写作服务（V1.1.3 新增）

统一编排 Agent、EvidenceStore、Workflow、Guard、ExportGuard。
API 层只处理请求响应，所有业务逻辑通过此服务完成。
"""
import logging
from typing import Optional

from core.config import PaperState, PaperType
from core.models import PaperProject, PaperOutline, QualityReport
from core.evidence_store import EvidenceStore, get_evidence_store_for_project, get_evidence_store
from core.workflow_engine import get_workflow_engine
from services.workflow_service import get_workflow_service, WorkflowService
from services.export_guard import ExportGuard, ExportBlockInfo, get_export_guard
from repositories.project_repo import ProjectRepository

logger = logging.getLogger(__name__)


class PaperService:
    """论文写作编排服务"""

    def __init__(
        self,
        workflow_service: Optional[WorkflowService] = None,
        export_guard: Optional[ExportGuard] = None,
    ):
        self._workflow = workflow_service or get_workflow_service()
        self._export_guard = export_guard or get_export_guard()
        self._project_repo = ProjectRepository()

    def get_evidence_store(self, project_id: str) -> EvidenceStore:
        return get_evidence_store_for_project(project_id)

    def get_project(self, project_id: str) -> Optional[PaperProject]:
        return self._workflow.get_project(project_id)

    def require_project(self, project_id: str) -> PaperProject:
        return self._workflow.require_project(project_id)

    def generate_outline(self, project_id: str) -> PaperOutline:
        """生成大纲前必须先经过向导"""
        project = self._workflow.require_at_least(
            project_id, PaperState.RESEARCH_PLAN_GENERATED
        )
        from agents.outline_agent import TopJournalOutlineAgent
        agent = TopJournalOutlineAgent()
        outline = agent.generate_outline_sync(project)
        if outline:
            project.outline = outline
            self._workflow.require_transition(project_id, PaperState.OUTLINE_GENERATED)
        return outline

    def confirm_outline(self, project_id: str) -> PaperProject:
        """确认大纲"""
        project = self._workflow.require_at_least(
            project_id, PaperState.OUTLINE_GENERATED
        )
        return self._workflow.require_transition(project_id, PaperState.OUTLINE_CONFIRMED)

    def check_export(self, project_id: str) -> ExportBlockInfo:
        """检查是否可以正式导出"""
        project = self.require_project(project_id)
        store = self.get_evidence_store(project_id)
        artifacts = []
        return self._export_guard.get_export_block_info(project, artifacts, store)

    def prepare_export(self, project_id: str) -> dict:
        """准备导出：检查所有条件，返回导出状态"""
        block_info = self.check_export(project_id)
        project = self.require_project(project_id)
        return {
            "project_id": project_id,
            "paper_title": project.title,
            "current_state": project.state.value,
            "export_status": block_info.to_dict(),
        }


_paper_service: Optional[PaperService] = None


def get_paper_service() -> PaperService:
    global _paper_service
    if _paper_service is None:
        _paper_service = PaperService()
    return _paper_service


def reset_paper_service() -> None:
    global _paper_service
    _paper_service = None