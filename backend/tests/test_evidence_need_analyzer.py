"""
V1.1.4 EvidenceNeedAnalyzer 测试
"""
import pytest
from unittest.mock import MagicMock

from core.evidence_store import EvidenceStore
from agents.evidence_need_analyzer import EvidenceNeedAnalyzer, EvidenceNeedReport


class TestEvidenceNeedAnalyzer:
    """证据需求分析器测试"""

    def test_analyze_teaching_reform_no_evidence(self):
        store = EvidenceStore()
        analyzer = EvidenceNeedAnalyzer()

        report = analyzer.analyze(
            paper_title="AI赋能高校教学改革研究",
            paper_type="teaching_reform",
            user_answers=[],
            store=store,
            project_id="test-proj",
        )

        assert isinstance(report, EvidenceNeedReport)
        assert report.paper_type == "teaching_reform"
        assert report.verified_literature_count == 0
        assert report.can_export_official_paper is False
        assert report.can_start_formal_writing is False
        assert len(report.missing_evidence) > 0
        assert any(m["material_type"] == "real_literature" for m in report.missing_evidence)

    def test_analyze_case_study_needs_case_material(self):
        store = EvidenceStore()
        analyzer = EvidenceNeedAnalyzer()

        report = analyzer.analyze(
            paper_title="某高校创新创业教育案例研究",
            paper_type="case_study",
            user_answers=[],
            store=store,
        )

        assert report.paper_type == "case_study"
        has_case_req = any(
            m["material_type"] == "case_material" and "案例材料" in m.get("reason", "")
            for m in report.required_evidence
        )
        assert has_case_req

    def test_analyze_grounded_theory_needs_interview(self):
        store = EvidenceStore()
        analyzer = EvidenceNeedAnalyzer()

        report = analyzer.analyze(
            paper_title="高校教师数字素养影响因素研究",
            paper_type="grounded_theory",
            user_answers=[],
            store=store,
        )

        has_interview_req = any(
            m["material_type"] == "interview_text"
            for m in report.required_evidence
        )
        assert has_interview_req

    def test_forbidden_claims_without_data(self):
        store = EvidenceStore()
        analyzer = EvidenceNeedAnalyzer()

        report = analyzer.analyze(
            paper_title="测试论文",
            paper_type="teaching_reform",
            user_answers=[],
            store=store,
        )

        assert len(report.forbidden_claim_types) > 0
        assert any("平台" in c for c in report.forbidden_claim_types)
        assert any("满意度" in c for c in report.forbidden_claim_types)

    def test_with_verified_literature_enables_formal_writing(self):
        from core.models import RealLiteratureEvidence

        store = EvidenceStore()
        for i in range(6):
            ev = RealLiteratureEvidence(
                title=f"真实文献{i}",
                verification_status="verified",
                is_verified=True,
            )
            store.add_evidence(ev)

        analyzer = EvidenceNeedAnalyzer()
        report = analyzer.analyze(
            paper_title="测试",
            paper_type="teaching_reform",
            user_answers=[],
            store=store,
        )

        assert report.verified_literature_count == 6
        assert report.can_start_formal_writing is True

    def test_recommended_action_guides_user(self):
        store = EvidenceStore()
        analyzer = EvidenceNeedAnalyzer()

        report = analyzer.analyze(
            paper_title="测试", paper_type="teaching_reform",
            user_answers=[], store=store,
        )

        assert report.recommended_next_action
        assert len(report.recommended_next_action) > 0