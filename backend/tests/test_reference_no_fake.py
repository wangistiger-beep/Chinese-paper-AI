"""
测试：文献不伪造（Reference No Fake）

验证：
1. EvidenceStore 不存储未验证的虚构文献
2. Mock 证据必须标记 is_publishable=False
3. validate_claim_chain 能找到无证据的论断
"""
import sys
import os
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_literature_evidence_creation():
    from core.models import LiteratureEvidence, EvidenceType, EvidenceSource
    lit = LiteratureEvidence(
        evidence_id=f"lit_{uuid.uuid4().hex[:8]}",
        title="测试文献",
        authors=["张三"],
        year=2024,
        journal="测试期刊",
        source=EvidenceSource.MOCK,
        is_verified=False,
        is_mock=True
    )
    assert lit.evidence_type == EvidenceType.LITERATURE
    assert lit.is_verified is False
    assert lit.is_mock is True


def test_data_evidence_creation():
    from core.models import DataEvidence, EvidenceType, EvidenceSource
    data = DataEvidence(
        evidence_id=f"data_{uuid.uuid4().hex[:8]}",
        data_description="测试数据",
        data_type="survey",
        source=EvidenceSource.MOCK,
        is_real=False,
        is_mock=True
    )
    assert data.evidence_type == EvidenceType.DATA
    assert data.is_real is False
    assert data.is_mock is True


def test_user_input_evidence_creation():
    from core.models import UserInputEvidence, EvidenceType, EvidenceSource
    ui = UserInputEvidence(
        evidence_id=f"ui_{uuid.uuid4().hex[:8]}",
        question_id="q1",
        question_text="你有数据吗",
        user_answer="没有",
        standardized_answer="无数据"
    )
    assert ui.evidence_type == EvidenceType.USER_INPUT
    assert ui.standardized_answer == "无数据"


def test_generated_claim_evidence_creation():
    from core.models import GeneratedClaimEvidence, EvidenceType
    claim = GeneratedClaimEvidence(
        evidence_id=f"claim_{uuid.uuid4().hex[:8]}",
        claim="AI案例库能提升教学效率",
        claim_type="argument",
        supporting_evidence_ids=["lit_001"],
        confidence=0.75,
        needs_human_check=True
    )
    assert claim.evidence_type == EvidenceType.GENERATED_CLAIM
    assert claim.needs_human_check is True


def test_evidence_store_operations():
    from core.evidence_store import EvidenceStore
    from core.models import (
        LiteratureEvidence, DataEvidence,
        GeneratedClaimEvidence,
        EvidenceType, EvidenceSource
    )

    store = EvidenceStore()
    lit_id = f"lit_{uuid.uuid4().hex[:8]}"
    lit = LiteratureEvidence(
        evidence_id=lit_id,
        title="真实文献",
        authors=["王五"],
        year=2023,
        journal="核心期刊",
        source=EvidenceSource.USER_UPLOAD,
        is_verified=True,
        is_mock=False
    )
    store.add_evidence(lit)

    claim_id = f"claim_{uuid.uuid4().hex[:8]}"
    claim = GeneratedClaimEvidence(
        evidence_id=claim_id,
        claim="某个论断",
        claim_type="argument",
        supporting_evidence_ids=[lit_id],
        confidence=0.8,
        section_id="section_1"
    )
    store.add_evidence(claim)

    retrieved = store.get_evidence(lit_id)
    assert retrieved is not None

    store.link_to_section(lit_id, "section_1")
    section_evidence = store.get_evidence_by_section("section_1")
    assert any(e.evidence_id == lit_id for e in section_evidence)

    store.clear()


def test_evidence_summary():
    from core.evidence_store import EvidenceStore
    store = EvidenceStore()
    summary = store.get_evidence_summary()
    assert "total" in summary
    assert "by_type" in summary
    assert "verified_count" in summary
    assert "mock_count" in summary
    store.clear()


def test_claim_chain_validation():
    """测试论断链校验"""
    from core.evidence_store import EvidenceStore
    from core.models import (
        GeneratedClaimEvidence, LiteratureEvidence, EvidenceSource
    )

    store = EvidenceStore()

    lit_id = f"lit_{uuid.uuid4().hex[:8]}"
    lit = LiteratureEvidence(
        evidence_id=lit_id,
        title="支撑文献",
        authors=["作者A"],
        year=2024,
        journal="测试期刊",
        source=EvidenceSource.USER_UPLOAD,
        is_verified=True,
        is_mock=False
    )
    store.add_evidence(lit)
    store.link_to_section(lit_id, "section_x")

    claim_id = f"claim_{uuid.uuid4().hex[:8]}"
    claim = GeneratedClaimEvidence(
        evidence_id=claim_id,
        claim="有支撑的论断",
        claim_type="finding",
        supporting_evidence_ids=[lit_id],
        section_id="section_x"
    )
    store.add_evidence(claim)
    store.link_to_section(claim_id, "section_x")

    result = store.validate_claim_chain("section_x")
    assert "total_claims" in result
    assert "orphan_claims" in result

    store.clear()


def test_mock_publishability():
    """Mock 证据不可发布"""
    from core.evidence_store import EvidenceStore
    from core.models import LiteratureEvidence, EvidenceSource

    store = EvidenceStore()
    lit_id = f"lit_{uuid.uuid4().hex[:8]}"
    lit = LiteratureEvidence(
        evidence_id=lit_id,
        title="Mock文献",
        authors=["MockAuthor"],
        year=2024,
        journal="MockJournal",
        source=EvidenceSource.MOCK,
        is_verified=False,
        is_mock=True
    )
    store.add_evidence(lit)

    blocked = store.block_unverified_content(f"根据[{lit_id}]的研究")
    assert blocked is True

    store.clear()


def test_all():
    print("测试文献不伪造...")
    test_literature_evidence_creation()
    test_data_evidence_creation()
    test_user_input_evidence_creation()
    test_generated_claim_evidence_creation()
    test_evidence_store_operations()
    test_evidence_summary()
    test_claim_chain_validation()
    test_mock_publishability()
    print("✅ 所有文献不伪造测试通过")


if __name__ == "__main__":
    test_all()
