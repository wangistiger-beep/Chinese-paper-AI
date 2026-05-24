"""
测试：Mock 隔离

验证：
1. Mock 产出标记 is_mock=True, is_publishable=False
2. Mock 数据证据 is_real=False
3. Mock 内容不得进入正式导出
4. AcademicIntegrityGuard 拦截 Mock 导出
5. Artifact 标记 is_mock 后不可发布
"""
import sys, os, uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_literature_mock_is_not_verified():
    from core.models import LiteratureEvidence, EvidenceSource
    lit = LiteratureEvidence(
        evidence_id=f"lit_{uuid.uuid4().hex[:8]}",
        title="Mock 文献",
        authors=["MockAuthor"],
        year=2024,
        journal="MockJournal",
        source=EvidenceSource.MOCK,
        is_verified=False,
        is_mock=True,
    )
    assert lit.is_mock is True
    assert lit.is_verified is False
    assert lit.source == EvidenceSource.MOCK


def test_data_mock_is_not_real():
    from core.models import DataEvidence, EvidenceSource
    data = DataEvidence(
        evidence_id=f"data_{uuid.uuid4().hex[:8]}",
        data_description="Mock 问卷数据",
        data_type="survey",
        source=EvidenceSource.MOCK,
        is_real=False,
        is_mock=True,
    )
    assert data.is_mock is True
    assert data.is_real is False


def test_artifact_mock_not_publishable():
    from core.artifact import Artifact, ArtifactType
    art = Artifact(
        artifact_id=f"art_{uuid.uuid4().hex[:8]}",
        project_id="proj-001",
        artifact_type=ArtifactType.FULL_DRAFT,
        created_by="writer_agent",
        is_mock=True,
    )
    assert art.is_mock is True
    assert art.is_publishable is False


def test_artifact_real_is_publishable():
    from core.artifact import Artifact, ArtifactType
    art = Artifact(
        artifact_id=f"art_{uuid.uuid4().hex[:8]}",
        project_id="proj-001",
        artifact_type=ArtifactType.FULL_DRAFT,
        created_by="writer_agent",
        is_mock=False,
    )
    assert art.is_mock is False
    assert art.is_publishable is True


def test_evidence_store_mock_blocked():
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit_id = f"lit_{uuid.uuid4().hex[:8]}"
    lit = LiteratureEvidence(
        evidence_id=lit_id, title="Mock 文献",
        authors=["X"], year=2024, journal="J",
        source=EvidenceSource.MOCK, is_verified=False, is_mock=True,
    )
    store.add_evidence(lit)

    blocked = store.block_unverified_content(f"根据 [{lit_id}] 的研究表明")
    assert blocked is True

    store.clear()


def test_evidence_store_real_not_blocked():
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit_id = f"lit_{uuid.uuid4().hex[:8]}"
    lit = LiteratureEvidence(
        evidence_id=lit_id, title="真实文献",
        authors=["Y"], year=2023, journal="核心期刊",
        source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
    )
    store.add_evidence(lit)

    blocked = store.block_unverified_content("普通文本无引用")
    assert blocked is False

    store.clear()


def test_guard_mock_blocks_export():
    from guards.academic_integrity_guard import AcademicIntegrityGuard
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource, PaperProject, PaperOutline
    from core.config import PaperState

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id=f"lit_{uuid.uuid4().hex[:8]}",
        title="MockRef", authors=["A"], year=2024, journal="J",
        source=EvidenceSource.MOCK, is_verified=False, is_mock=True,
    )
    store.add_evidence(lit)

    guard = AcademicIntegrityGuard(evidence_store=store)

    project = PaperProject(
        id="proj-guard-001",
        title="测试",
        paper_type="teaching_reform",
        state=PaperState.EXPORT_READY,
        wizard_answers=[],
    )

    passed, errors, warnings = guard.check_all_rules(project)
    assert passed is False
    assert any("模拟数据" in e for e in errors)

    store.clear()


def test_agent_output_mock_flag():
    from core.contracts import AgentOutput
    out = AgentOutput(
        agent_name="test", status="success",
        is_mock=True, is_publishable=False,
    )
    assert out.is_mock is True
    assert out.is_publishable is False


def test_agent_output_non_mock():
    from core.contracts import AgentOutput
    out = AgentOutput(
        agent_name="test", status="success",
        is_mock=False, is_publishable=True,
    )
    assert out.is_mock is False
    assert out.is_publishable is True


def test_data_feasibility_no_data():
    from domain.research_feasibility import ResearchFeasibilityReport
    report = ResearchFeasibilityReport.no_data_default("proj-001")
    assert report.can_do_empirical is False
    assert report.can_do_literature_review is True
    assert len(report.forbidden_claims) >= 3


def test_all():
    print("测试 Mock 隔离...")
    test_literature_mock_is_not_verified()
    test_data_mock_is_not_real()
    test_artifact_mock_not_publishable()
    test_artifact_real_is_publishable()
    test_evidence_store_mock_blocked()
    test_evidence_store_real_not_blocked()
    test_guard_mock_blocks_export()
    test_agent_output_mock_flag()
    test_agent_output_non_mock()
    test_data_feasibility_no_data()
    print("✅ 所有 Mock 隔离测试通过")


if __name__ == "__main__":
    test_all()