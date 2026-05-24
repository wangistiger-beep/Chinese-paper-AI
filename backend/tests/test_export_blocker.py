"""
导出拦截测试（V1.1.1）

验证 ExportGuard 在各种场景下的拦截行为：
1. Mock artifact → 禁止正式导出
2. Mock 文献 → 禁止正式导出
3. Mock 数据 → 禁止正式导出
4. 无证据支撑的论断 → 禁止正式导出
5. 干净项目 → 允许正式导出
6. 测试报告 → 始终允许
"""
import sys, os, uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _make_artifact(atype, is_mock=False):
    from core.artifact import Artifact, ArtifactType
    return Artifact(
        artifact_id=f"art_{uuid.uuid4().hex[:8]}",
        project_id="proj-export",
        artifact_type=atype,
        version=1,
        created_by="test",
        is_mock=is_mock,
    )


def _make_project():
    from core.models import PaperProject
    from core.config import PaperState
    return PaperProject(
        id=f"proj_{uuid.uuid4().hex[:8]}",
        title="导出测试",
        paper_type="teaching_reform",
        state=PaperState.EXPORT_READY,
        wizard_answers=[],
    )


def test_mock_artifact_blocks_export():
    """Mock artifact → 禁止正式导出"""
    from services.export_guard import ExportGuard
    from core.artifact import ArtifactType
    from core.evidence_store import EvidenceStore

    store = EvidenceStore()
    guard = ExportGuard(evidence_store=store)

    artifacts = [
        _make_artifact(ArtifactType.OUTLINE, is_mock=False),
        _make_artifact(ArtifactType.FULL_DRAFT, is_mock=True),
        _make_artifact(ArtifactType.FINAL_PAPER, is_mock=False),
    ]

    can_export, errors, _ = guard.can_export_official_paper(_make_project(), artifacts, store)
    assert can_export is False
    assert len(errors) >= 1
    assert any("Mock 生成" in e for e in errors)
    store.clear()


def test_mock_literature_blocks_export():
    """Mock 文献 → 禁止正式导出"""
    from services.export_guard import ExportGuard
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource
    from core.artifact import ArtifactType

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id="lit_mock_export",
        title="Mock 引文", authors=["X"], year=2024, journal="J",
        source=EvidenceSource.MOCK, is_verified=False, is_mock=True,
    )
    store.add_evidence(lit)

    guard = ExportGuard(evidence_store=store)
    artifacts = [_make_artifact(ArtifactType.FULL_DRAFT, is_mock=False)]

    can_export, errors, _ = guard.can_export_official_paper(_make_project(), artifacts, store)
    assert can_export is False
    assert any("Mock 数据" in e for e in errors)
    store.clear()


def test_mock_data_blocks_export():
    """Mock 数据 → 禁止正式导出"""
    from services.export_guard import ExportGuard
    from core.evidence_store import EvidenceStore
    from core.models import DataEvidence, EvidenceSource
    from core.artifact import ArtifactType

    store = EvidenceStore()
    data = DataEvidence(
        evidence_id="data_mock_export",
        data_description="假问卷数据", data_type="survey",
        source=EvidenceSource.MOCK, is_real=False, is_mock=True,
    )
    store.add_evidence(data)

    guard = ExportGuard(evidence_store=store)
    artifacts = [_make_artifact(ArtifactType.FULL_DRAFT, is_mock=False)]

    can_export, errors, _ = guard.can_export_official_paper(_make_project(), artifacts, store)
    assert can_export is False
    assert any("非真实数据" in e for e in errors)
    store.clear()


def test_orphan_claims_block_export():
    """无证据支撑的论断 → 禁止正式导出"""
    from services.export_guard import ExportGuard
    from core.evidence_store import EvidenceStore
    from core.models import GeneratedClaimEvidence
    from core.artifact import ArtifactType

    store = EvidenceStore()
    claim = GeneratedClaimEvidence(
        evidence_id="claim_orphan_export",
        claim="凭空论断", claim_type="argument",
        supporting_evidence_ids=[], section_id="x",
    )
    store.add_evidence(claim)

    guard = ExportGuard(evidence_store=store)
    artifacts = [_make_artifact(ArtifactType.FULL_DRAFT, is_mock=False)]

    can_export, errors, _ = guard.can_export_official_paper(_make_project(), artifacts, store)
    assert can_export is False
    store.clear()


def test_clean_project_allows_export():
    """干净项目 → 允许正式导出"""
    from services.export_guard import ExportGuard
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource
    from core.artifact import ArtifactType

    store = EvidenceStore()
    for i in range(12):
        lit = LiteratureEvidence(
            evidence_id=f"lit_real_{i}", title=f"文献{i}",
            authors=[f"A{i}"], year=2024, journal="核心期刊",
            source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
            verification_status="verified",
        )
        store.add_evidence(lit)

    guard = ExportGuard(evidence_store=store)
    artifacts = [_make_artifact(ArtifactType.FULL_DRAFT, is_mock=False)]

    can_export, errors, warnings = guard.can_export_official_paper(_make_project(), artifacts, store)
    assert can_export is True
    assert len(errors) == 0
    store.clear()


def test_test_report_always_exportable():
    """测试报告 → 始终允许（不受 Mock 限制）"""
    from services.export_guard import ExportGuard
    from core.artifact import ArtifactType

    guard = ExportGuard()
    artifacts = [_make_artifact(ArtifactType.FULL_DRAFT, is_mock=True)]

    can_export_test = guard.can_export_test_report(artifacts)
    assert can_export_test is True


def test_export_guard_singleton():
    """ExportGuard 单例测试"""
    from services.export_guard import get_export_guard, reset_export_guard
    reset_export_guard()
    g1 = get_export_guard()
    g2 = get_export_guard()
    assert g1 is g2
    reset_export_guard()


def test_all():
    print("测试导出拦截...")
    test_mock_artifact_blocks_export()
    test_mock_literature_blocks_export()
    test_mock_data_blocks_export()
    test_orphan_claims_block_export()
    test_clean_project_allows_export()
    test_test_report_always_exportable()
    test_export_guard_singleton()
    print("✅ 所有导出拦截测试通过")


if __name__ == "__main__":
    test_all()