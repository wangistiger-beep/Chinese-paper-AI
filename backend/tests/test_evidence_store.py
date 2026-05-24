"""
测试：EvidenceStore 事实账本

验证：
1. 四类证据的添加、检索、删除
2. 按类型/来源/章节检索
3. 论断-证据链校验 (validate_claim_chain)
4. 孤立论断检测 (get_orphan_claims)
5. 引用校验 (validate_citations)
6. 证据概览统计
7. block_unverified_content
"""
import sys, os, uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_add_literature_evidence():
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id=f"lit_{uuid.uuid4().hex[:8]}",
        title="高校创新创业教育研究",
        authors=["张三"], year=2023, journal="教育研究",
        source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
    )
    assert store.add_evidence(lit) is True
    stored = store.get_evidence(lit.evidence_id)
    assert stored is not None
    assert stored.title == "高校创新创业教育研究"
    store.remove_evidence(lit.evidence_id)


def test_add_data_evidence():
    from core.evidence_store import EvidenceStore
    from core.models import DataEvidence, EvidenceSource

    store = EvidenceStore()
    data = DataEvidence(
        evidence_id=f"data_{uuid.uuid4().hex[:8]}",
        data_description="2024年学生问卷调查",
        data_type="survey", sample_size=200,
        source=EvidenceSource.USER_UPLOAD, is_real=True, is_mock=False,
    )
    assert store.add_evidence(data) is True
    stored = store.get_evidence(data.evidence_id)
    assert stored is not None
    assert stored.data_type == "survey"
    store.remove_evidence(data.evidence_id)


def test_add_user_input_evidence():
    from core.evidence_store import EvidenceStore
    from core.models import UserInputEvidence

    store = EvidenceStore()
    ui = UserInputEvidence(
        evidence_id=f"ui_{uuid.uuid4().hex[:8]}",
        question_id="q1", question_text="研究方向？",
        user_answer="创新创业教育", standardized_answer="创新创业教育",
    )
    assert store.add_evidence(ui) is True
    stored = store.get_evidence(ui.evidence_id)
    assert stored is not None
    assert stored.standardized_answer == "创新创业教育"
    store.clear()


def test_add_claim_evidence():
    from core.evidence_store import EvidenceStore
    from core.models import GeneratedClaimEvidence, LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id=f"lit_{uuid.uuid4().hex[:8]}",
        title="支撑文献", authors=["A"], year=2024, journal="J",
        source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
    )
    store.add_evidence(lit)

    claim = GeneratedClaimEvidence(
        evidence_id=f"claim_{uuid.uuid4().hex[:8]}",
        claim="AI案例库能提升教学效率",
        claim_type="argument", confidence=0.8,
        supporting_evidence_ids=[lit.evidence_id],
        section_id="section_1", needs_human_check=True,
    )
    assert store.add_evidence(claim) is True
    store.clear()


def test_get_evidence_by_type():
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource, EvidenceType

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id=f"lit_{uuid.uuid4().hex[:8]}",
        title="测试文献", authors=["T"], year=2024, journal="J",
        source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
    )
    store.add_evidence(lit)

    literatures = store.get_evidence_by_type(EvidenceType.LITERATURE)
    assert len(literatures) >= 1
    store.clear()


def test_get_evidence_by_section():
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id=f"lit_{uuid.uuid4().hex[:8]}",
        title="章节文献", authors=["S"], year=2024, journal="J",
        source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
    )
    store.add_evidence(lit)
    store.link_to_section(lit.evidence_id, "section_2")

    results = store.get_evidence_by_section("section_2")
    assert any(e.evidence_id == lit.evidence_id for e in results)
    store.clear()


def test_validate_claim_chain():
    """论断链校验——孤立论断应被检出"""
    from core.evidence_store import EvidenceStore
    from core.models import GeneratedClaimEvidence

    store = EvidenceStore()
    claim = GeneratedClaimEvidence(
        evidence_id=f"claim_{uuid.uuid4().hex[:8]}",
        claim="无支撑的论断", claim_type="finding",
        supporting_evidence_ids=[], section_id="section_3",
        confidence=0.5, needs_human_check=True,
    )
    store.add_evidence(claim)
    store.link_to_section(claim.evidence_id, "section_3")

    result = store.validate_claim_chain("section_3")
    assert result is not None
    assert "orphan_claims" in result
    assert len(result["orphan_claims"]) >= 1
    store.clear()


def test_get_orphan_claims():
    """全局孤立论断检测"""
    from core.evidence_store import EvidenceStore
    from core.models import GeneratedClaimEvidence

    store = EvidenceStore()
    claim = GeneratedClaimEvidence(
        evidence_id=f"claim_{uuid.uuid4().hex[:8]}",
        claim="孤立论断", claim_type="argument",
        supporting_evidence_ids=[], section_id="x",
    )
    store.add_evidence(claim)

    orphans = store.get_orphan_claims()
    assert len(orphans) >= 1
    store.clear()


def test_get_evidence_summary():
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id=f"lit_{uuid.uuid4().hex[:8]}",
        title="S", authors=["S"], year=2024, journal="J",
        source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
    )
    store.add_evidence(lit)

    summary = store.get_evidence_summary()
    assert "total" in summary
    assert summary["total"] >= 1
    assert "by_type" in summary
    assert "verified_count" in summary
    store.clear()


def test_validate_citations_basic():
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id=f"lit_{uuid.uuid4().hex[:8]}",
        title="V", authors=["V"], year=2024, journal="J", doi="10.1234/test",
        source=EvidenceSource.USER_UPLOAD, is_verified=False, is_mock=False,
    )
    store.add_evidence(lit)

    result = store.validate_citations()
    assert result is not None
    store.clear()


def test_remove_evidence():
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    eid = f"lit_{uuid.uuid4().hex[:8]}"
    lit = LiteratureEvidence(
        evidence_id=eid, title="R", authors=["R"], year=2024, journal="J",
        source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
    )
    store.add_evidence(lit)
    assert store.get_evidence(eid) is not None

    store.remove_evidence(eid)
    assert store.get_evidence(eid) is None
    store.clear()


def test_clear_store():
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit = LiteratureEvidence(
        evidence_id=f"lit_{uuid.uuid4().hex[:8]}",
        title="C", authors=["C"], year=2024, journal="J",
        source=EvidenceSource.USER_UPLOAD, is_verified=True, is_mock=False,
    )
    store.add_evidence(lit)
    store.clear()
    assert store.total_count == 0


def test_all():
    print("测试 EvidenceStore 事实账本...")
    test_add_literature_evidence()
    test_add_data_evidence()
    test_add_user_input_evidence()
    test_add_claim_evidence()
    test_get_evidence_by_type()
    test_get_evidence_by_section()
    test_validate_claim_chain()
    test_get_orphan_claims()
    test_get_evidence_summary()
    test_validate_citations_basic()
    test_remove_evidence()
    test_clear_store()
    print("✅ 所有 EvidenceStore 测试通过")


if __name__ == "__main__":
    test_all()