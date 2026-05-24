"""
V1.1.4 DataAgent Evidence-Driven 测试
"""
import pytest

from core.evidence_store import EvidenceStore
from agents.data_agent import DataAgent


class TestDataAgentEvidenceDriven:
    """DataAgent 证据驱动评估"""

    def test_empty_store_no_real_data(self):
        store = EvidenceStore()
        agent = DataAgent()
        result = agent.assess_with_evidence_store(store, "test-proj")

        assert result["verified_literature_count"] == 0
        assert result["real_data_count"] == 0
        assert result["can_write_inferential_empirical"] is False
        assert result["can_make_causal_claims"] is False
        assert len(result["forbidden_claim_types"]) > 0

    def test_with_verified_literature(self):
        from core.models import RealLiteratureEvidence

        store = EvidenceStore()
        ev = RealLiteratureEvidence(
            title="真实文献", verification_status="verified", is_verified=True
        )
        store.add_evidence(ev)

        agent = DataAgent()
        result = agent.assess_with_evidence_store(store, "test-proj")

        assert result["verified_literature_count"] == 1
        assert "literature_based" in result["allowed_claim_types"]
        assert result["can_write_literature_review"] is True

    def test_with_platform_log_enables_descriptive(self):
        from core.models import PlatformLogEvidence

        store = EvidenceStore()
        ev = PlatformLogEvidence(
            data_type="platform_log", is_real=True, row_count=100,
            column_names=["time", "user", "action"],
        )
        store.add_evidence(ev)

        agent = DataAgent()
        result = agent.assess_with_evidence_store(store, "test-proj")

        assert result["has_platform_log"] is True
        assert result["can_write_descriptive_analysis"] is True
        assert "platform_descriptive" in result["allowed_claim_types"]

    def test_missing_evidence_detected(self):
        store = EvidenceStore()
        agent = DataAgent()
        result = agent.assess_with_evidence_store(store, "test-proj")

        assert len(result["missing_evidence"]) > 0
        assert result["missing_evidence"][0]["type"] == "real_literature"

    def test_with_course_material(self):
        from core.models import CourseMaterialEvidence

        store = EvidenceStore()
        ev = CourseMaterialEvidence(
            data_type="course_material", is_real=True, text_content="课程设计内容",
        )
        store.add_evidence(ev)

        agent = DataAgent()
        result = agent.assess_with_evidence_store(store, "test-proj")

        assert result["has_course_material"] is True
        assert result["can_write_teaching_reform"] is True