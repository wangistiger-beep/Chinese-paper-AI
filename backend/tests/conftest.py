"""
pytest conftest - 全局 fixtures 和配置
"""
import sys, os
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(autouse=False)
def clean_evidence_store():
    """每个测试后自动清空证据库"""
    from core.evidence_store import EvidenceStore
    store = EvidenceStore()
    yield store
    store.clear()


@pytest.fixture(autouse=False)
def reset_all_singletons():
    """重置所有全局单例"""
    yield
    try:
        from core.evidence_store import reset_evidence_store
        reset_evidence_store()
    except (ImportError, AttributeError):
        pass
    try:
        from services.export_guard import reset_export_guard
        reset_export_guard()
    except (ImportError, AttributeError):
        pass
    try:
        from core.workflow_engine import reset_workflow_engine
        reset_workflow_engine()
    except (ImportError, AttributeError):
        pass


@pytest.fixture(autouse=False)
def mock_project():
    """创建一个 Mock PaperProject"""
    from core.models import PaperProject
    from core.config import PaperState
    return PaperProject(
        id="test-mock-project",
        title="测试论文",
        paper_type="teaching_reform",
        state=PaperState.BEGINNER_WIZARD,
        wizard_answers=[],
    )