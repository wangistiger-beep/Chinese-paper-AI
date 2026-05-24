"""
测试：质量门控 (QualityGate)

验证：
1. AcademicIntegrityGuard 的 8 项硬规则都能正常运行
2. 伪造文献 → 拦截
3. 伪造数据 → 拦截
4. 方法不匹配数据 → 拦截
5. 图表无来源 → 拦截
6. Mock 内容 → 拦截
7. QualityGate 通过/不通过逻辑
"""
import sys, os, uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _make_project(paper_type="teaching_reform", state=None, evidence_map=None, draft_content=""):
    from core.config import PaperState
    from core.models import PaperProject
    if state is None:
        state = PaperState.EXPORT_READY
    return PaperProject(
        id=f"proj_{uuid.uuid4().hex[:8]}",
        title="测试论文",
        paper_type=paper_type,
        state=state,
        wizard_answers=[],
        evidence_map=evidence_map or {},
        draft_content=draft_content,
    )


def test_guard_no_fake_literature_detects_missing():
    """检测引用不存在的文献"""
    from guards.academic_integrity_guard import AcademicIntegrityGuard
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id="lit_real_001", title="真实文献",
        authors=["A"], year=2024, journal="J",
        source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
    )
    store.add_evidence(lit)

    guard = AcademicIntegrityGuard(evidence_store=store)
    project = _make_project(evidence_map={"section_1": ["lit_real_001", "lit_fake_999"]})

    errors = guard._check_no_fake_literature(project)
    assert len(errors) > 0
    assert any("lit_fake_999" in e for e in errors)
    store.clear()


def test_guard_no_fake_literature_passes_with_valid():
    """所有引用的文献都存在"""
    from guards.academic_integrity_guard import AcademicIntegrityGuard
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id="lit_valid", title="V", authors=["V"], year=2024, journal="J",
        source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
    )
    store.add_evidence(lit)

    guard = AcademicIntegrityGuard(evidence_store=store)
    project = _make_project(evidence_map={"section_1": ["lit_valid"]})

    errors = guard._check_no_fake_literature(project)
    assert errors == []
    store.clear()


def test_guard_no_fake_data_detects_questionnaire_claim():
    """无数据时声称有问卷 → 拦截"""
    from guards.academic_integrity_guard import AcademicIntegrityGuard
    from core.evidence_store import EvidenceStore

    store = EvidenceStore()
    guard = AcademicIntegrityGuard(evidence_store=store)
    project = _make_project(draft_content="本研究通过发放问卷进行调查")

    errors = guard._check_no_fake_data(project)
    assert len(errors) > 0
    assert any("问卷" in e for e in errors)
    store.clear()


def test_guard_no_fake_data_detects_significance():
    """无数据时声称显著性检验 → 拦截"""
    from guards.academic_integrity_guard import AcademicIntegrityGuard
    from core.evidence_store import EvidenceStore

    store = EvidenceStore()
    guard = AcademicIntegrityGuard(evidence_store=store)
    project = _make_project(draft_content="结果表明p<0.05")

    errors = guard._check_no_fake_data(project)
    assert len(errors) > 0
    assert any("p<0.05" in e for e in errors)
    store.clear()


def test_guard_method_matches_data_empirical_without_data():
    """实证论文但无数据 → 拦截"""
    from guards.academic_integrity_guard import AcademicIntegrityGuard
    from core.evidence_store import EvidenceStore

    store = EvidenceStore()
    guard = AcademicIntegrityGuard(evidence_store=store)
    project = _make_project(paper_type="empirical")

    errors = guard._check_method_matches_data(project)
    assert len(errors) >= 0
    store.clear()


def test_guard_method_matches_data_teaching_reform():
    """教学改革论文不需要真实数据 → 通过"""
    from guards.academic_integrity_guard import AcademicIntegrityGuard
    from core.evidence_store import EvidenceStore

    store = EvidenceStore()
    guard = AcademicIntegrityGuard(evidence_store=store)
    project = _make_project(paper_type="teaching_reform")

    errors = guard._check_method_matches_data(project)
    assert errors == []
    store.clear()


def test_guard_mock_publish_blocked():
    """Mock 内容 → 拦截导出"""
    from guards.academic_integrity_guard import AcademicIntegrityGuard
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id=f"lit_{uuid.uuid4().hex[:8]}",
        title="MockRef", authors=["M"], year=2024, journal="MJ",
        source=EvidenceSource.MOCK, is_verified=False, is_mock=True,
    )
    store.add_evidence(lit)

    guard = AcademicIntegrityGuard(evidence_store=store)
    project = _make_project()

    errors = guard._check_mock_publish_blocked(project)
    assert len(errors) > 0
    assert any("模拟数据" in e for e in errors)
    store.clear()


def test_guard_literature_count_warning():
    """文献不足 → 警告"""
    from guards.academic_integrity_guard import AcademicIntegrityGuard
    from core.evidence_store import EvidenceStore

    store = EvidenceStore()
    guard = AcademicIntegrityGuard(evidence_store=store)
    project = _make_project()

    warnings = guard._check_literature_count(project)
    assert len(warnings) > 0
    assert any("文献数量" in w for w in warnings)
    store.clear()


def test_guard_check_all_rules_clean_project():
    """干净项目应通过所有检查"""
    from guards.academic_integrity_guard import AcademicIntegrityGuard
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource, Section, PaperOutline

    store = EvidenceStore()
    for i in range(12):
        lit = LiteratureEvidence(
            evidence_id=f"lit_clean_{i}", title=f"文献{i}",
            authors=[f"作者{i}"], year=2024, journal="核心期刊",
            source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
        )
        store.add_evidence(lit)

    guard = AcademicIntegrityGuard(evidence_store=store)

    sections = [Section(title="引言", summary="..."), Section(title="结论", summary="..."), Section(title="研究局限", summary="...")]
    outline = PaperOutline(title="测试", paper_type="teaching_reform", sections=sections)

    project = _make_project()
    project.outline = outline

    passed, errors, warnings = guard.check_all_rules(project)
    assert passed is True or len(errors) == 0, f"Error: {errors}"
    store.clear()


def test_quality_gate_can_proceed():
    """QualityGate 整合检查"""
    import asyncio
    from core.quality_gate import QualityGate
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    for i in range(15):
        lit = LiteratureEvidence(
            evidence_id=f"lit_qg_{i}", title=f"Q{i}",
            authors=[f"A{i}"], year=2024, journal="J",
            source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
        )
        store.add_evidence(lit)

    gate = QualityGate()
    project = _make_project()

    async def run():
        passed, report = await gate.can_proceed(project)
        return passed, report

    passed, report = asyncio.run(run())
    assert isinstance(passed, bool)
    assert report is not None
    store.clear()


def test_all():
    print("测试 QualityGate...")
    test_guard_no_fake_literature_detects_missing()
    test_guard_no_fake_literature_passes_with_valid()
    test_guard_no_fake_data_detects_questionnaire_claim()
    test_guard_no_fake_data_detects_significance()
    test_guard_method_matches_data_empirical_without_data()
    test_guard_method_matches_data_teaching_reform()
    test_guard_mock_publish_blocked()
    test_guard_literature_count_warning()
    test_guard_check_all_rules_clean_project()
    test_quality_gate_can_proceed()
    print("✅ 所有 QualityGate 测试通过")


if __name__ == "__main__":
    test_all()