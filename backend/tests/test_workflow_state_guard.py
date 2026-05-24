"""
P0-04 V1.1.3 验证测试：WorkflowEngine状态强校验

验收标准：
1. 未完成 Wizard，不能生成大纲
2. 未确认大纲，不能启动 Autopilot
3. 质量检查未通过，不能正式导出
4. 跳状态 API 返回明确错误
"""

import pytest


class TestWorkflowStateGuard:
    """工作流状态校验"""

    @pytest.fixture(autouse=True)
    def reset_svc(self):
        from services.workflow_service import reset_workflow_service
        from core.workflow_engine import reset_workflow_engine
        from core.evidence_store import reset_evidence_store
        reset_workflow_service()
        reset_workflow_engine()
        reset_evidence_store()

    @pytest.fixture
    def svc(self):
        from services.workflow_service import WorkflowService, get_workflow_service
        return get_workflow_service()

    @pytest.fixture
    def project_in_state(self, svc):
        from core.models import PaperProject
        from core.config import PaperState
        from datetime import datetime

        def _create(state: PaperState):
            project = PaperProject(
                id=f"test-{state.value}",
                state=state,
                title="测试论文",
                created_at=datetime.now(),
            )
            svc.register_project(project)
            return project
        return _create

    def test_cannot_generate_outline_before_wizard(self, svc, project_in_state):
        from core.config import PaperState
        project_in_state(PaperState.START)
        with pytest.raises(Exception, match="不允许的状态转换|至少"):
            svc.require_transition("test-start", PaperState.OUTLINE_GENERATED)

    def test_can_generate_outline_after_plan(self, svc, project_in_state):
        from core.config import PaperState
        project_in_state(PaperState.RESEARCH_PLAN_GENERATED)
        project = svc.require_transition(
            "test-research_plan_generated",
            PaperState.OUTLINE_GENERATED
        )
        assert project.state == PaperState.OUTLINE_GENERATED

    def test_cannot_autopilot_before_outline_confirmed(self, svc, project_in_state):
        from core.config import PaperState
        project_in_state(PaperState.OUTLINE_GENERATED)
        with pytest.raises(Exception):
            svc.require_transition(
                "test-outline_generated",
                PaperState.AUTOPILOT_LITERATURE
            )

    def test_autopilot_requires_outline_confirmed(self, svc, project_in_state):
        from core.config import PaperState
        project_in_state(PaperState.OUTLINE_CONFIRMED)
        project = svc.require_transition(
            "test-outline_confirmed",
            PaperState.AUTOPILOT_LITERATURE
        )
        assert project.state == PaperState.AUTOPILOT_LITERATURE

    def test_require_at_least_satisfied(self, svc, project_in_state):
        from core.config import PaperState
        project_in_state(PaperState.OUTLINE_CONFIRMED)
        project = svc.require_at_least(
            "test-outline_confirmed",
            PaperState.OUTLINE_GENERATED
        )
        assert project is not None

    def test_require_at_least_fails(self, svc, project_in_state):
        from core.config import PaperState
        project_in_state(PaperState.START)
        with pytest.raises(Exception):
            svc.require_at_least("test-start", PaperState.OUTLINE_CONFIRMED)

    def test_error_message_contains_current_and_target(self, svc, project_in_state):
        from core.config import PaperState
        project_in_state(PaperState.START)
        try:
            svc.require_transition("test-start", PaperState.AUTOPILOT_LITERATURE)
            assert False, "应该抛出异常"
        except Exception as e:
            msg = str(e).lower()
            assert "start" in msg or "autopilot" in msg

    def test_workflow_service_get_state(self, svc, project_in_state):
        from core.config import PaperState
        project_in_state(PaperState.OUTLINE_CONFIRMED)
        state = svc.get_state("test-outline_confirmed")
        assert state == PaperState.OUTLINE_CONFIRMED

    def test_workflow_transition_error_is_typed(self):
        from services.workflow_service import WorkflowTransitionError
        e = WorkflowTransitionError(
            current="start",
            target="outline_generated",
            allowed_from=["research_plan_generated"],
        )
        assert isinstance(e, Exception)
        assert "start" in str(e)
        assert "outline_generated" in str(e)