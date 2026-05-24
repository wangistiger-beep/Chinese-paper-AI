"""
测试: 因果过度表达拦截与降级 (V1.1.2)

验证:
- 无实验数据时，"有效提升""显著改善"必须被替换成弱表达
- AcademicIntegrityGuard.check_causal_overclaim 降级正确
- ClaimEvidenceBinder 降级处理正确
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from guards.academic_integrity_guard import AcademicIntegrityGuard
from guards.data_claim_detector import DataClaimDetector, ClaimType
from core.claim_evidence_binder import ClaimEvidenceBinder


class TestCausalOverclaimGuard:
    @pytest.fixture
    def guard(self):
        return AcademicIntegrityGuard()

    def test_effective_improvement_downgraded(self, guard):
        text = "有效提升学生创业认知和案例分析和项目实践能力"
        passed, warnings, downgraded = guard.check_causal_overclaim(text, has_experimental_data=False)
        assert "有效提升" not in downgraded
        assert "初步促进" in downgraded or "呈现出" in downgraded or "支持" in downgraded

    def test_significant_improvement_downgraded(self, guard):
        text = "显著提升了课堂互动频次"
        passed, warnings, downgraded = guard.check_causal_overclaim(text, has_experimental_data=False)
        assert "显著提升" not in downgraded

    def test_proved_downgraded(self, guard):
        text = "这证明了智慧课堂的有效性"
        passed, warnings, downgraded = guard.check_causal_overclaim(text, has_experimental_data=False)
        assert "证明了" not in downgraded
        assert "初步表明" in downgraded or "提示" in downgraded

    def test_confirm_downgraded(self, guard):
        text = "数据证实了上述假设"
        passed, warnings, downgraded = guard.check_causal_overclaim(text, has_experimental_data=False)
        assert "证实了" not in downgraded or "提示" in downgraded

    def test_obvious_effect_downgraded(self, guard):
        text = "应用效果明显，值得推广"
        passed, warnings, downgraded = guard.check_causal_overclaim(text, has_experimental_data=False)
        assert "效果明显" not in downgraded

    def test_remarkable_effect_downgraded(self, guard):
        text = "成效显著，为同类院校提供了参考"
        passed, warnings, downgraded = guard.check_causal_overclaim(text, has_experimental_data=False)
        assert "成效显著" not in downgraded

    def test_causal_relationship_downgraded(self, guard):
        text = "这表明平台使用与教学效果之间存在因果关系"
        passed, warnings, downgraded = guard.check_causal_overclaim(text, has_experimental_data=False)
        assert "因果关系" not in downgraded

    def test_with_experimental_data_preserves_original(self, guard):
        text = "有效提升学生创业认知和案例分析和项目实践能力"
        passed, warnings, downgraded = guard.check_causal_overclaim(text, has_experimental_data=True)
        assert passed
        assert downgraded == text

    def test_no_causal_text_unchanged(self, guard):
        safe_text = "智慧课堂建设需要多方协同努力，促进教学质量提升。"
        passed, warnings, downgraded = guard.check_causal_overclaim(safe_text, has_experimental_data=False)
        assert downgraded == safe_text

    def test_multiple_causal_downgraded(self, guard):
        text = "有效提升了学生参与度，效果明显，成效显著。"
        passed, warnings, downgraded = guard.check_causal_overclaim(text, has_experimental_data=False)
        assert "有效提升" not in downgraded
        assert "效果明显" not in downgraded
        assert "成效显著" not in downgraded

    def test_significantly_not_statistical(self, guard):
        text = "显著促进教学改革"  # 这里的"显著"是日常用语层面的，也应降级
        passed, warnings, downgraded = guard.check_causal_overclaim(text, has_experimental_data=False)
        assert "显著促进" not in downgraded


class TestCausalOverclaimBinder:
    @pytest.fixture
    def binder(self):
        return ClaimEvidenceBinder()

    def test_binder_downgrades_causal(self, binder):
        result = binder.bind("有效提升教学效果", run_mode="mock")
        assert result.total_downgrade > 0 or "有效提升" not in result.cleaned_text

    def test_binder_downgrades_multiple(self, binder):
        text = "有效提升教学效果，效果明显，值得推广。"
        result = binder.bind(text, run_mode="mock")
        clean = result.cleaned_text
        assert "有效提升" not in clean or result.total_downgrade > 0

    def test_causal_downgrade_not_mistaken_for_block(self, binder):
        text = "有效提升教学效果"
        result = binder.bind(text, run_mode="mock")
        assert len(result.blocked_claims) == 0

    def test_all_causal_phrases_covered(self, binder):
        causal_phrases = [
            "有效提升", "显著提升", "显著改善", "显著促进",
            "明显提高", "大幅提升", "效果明显", "成效显著",
        ]
        for phrase in causal_phrases:
            text = f"该措施{phrase}教学效果。"
            result = binder.bind(text, run_mode="mock")
            assert result.total_downgrade >= 1 or phrase not in result.cleaned_text, \
                f"因果短语未降级: '{phrase}'"


class TestCausalDetector:
    @pytest.fixture
    def detector(self):
        return DataClaimDetector()

    def test_causal_claims_get_downgrade_action(self, detector):
        result = detector.detect("有效提升教学效果", "mock")
        causal = [c for c in result.claims if c.claim_type == ClaimType.CAUSAL_OVERCLAIM]
        for c in causal:
            assert c.action == "downgrade", f"因果声明应为downgrade而非{c.action}: '{c.claim_text}'"

    def test_causal_not_blocked(self, detector):
        result = detector.detect("有效提升教学效果", "mock")
        causal = [c for c in result.claims if c.claim_type == ClaimType.CAUSAL_OVERCLAIM]
        blocked_causal = [c for c in causal if c.action == "block"]
        assert len(blocked_causal) == 0

    def test_causal_with_real_data_allowed(self, detector):
        result = detector.detect("有效提升教学效果", "formal", has_real_data=True)
        causal = [c for c in result.claims if c.claim_type == ClaimType.CAUSAL_OVERCLAIM]
        for c in causal:
            assert c.action == "allow"


class TestAbstractCausalDowngrade:
    def test_abstract_sentence_downgraded(self):
        guard = AcademicIntegrityGuard()
        text = "有效提升学生创业认知、案例分析和项目实践能力"
        _, _, downgraded = guard.check_causal_overclaim(text, has_experimental_data=False)
        assert "有效提升" not in downgraded


class TestGuardSectionCheck:
    def test_causal_in_section_checked(self):
        guard = AcademicIntegrityGuard()
        text = "有效提升教学效果，显著改善了学生参与度。"
        passed, warnings, downgraded = guard.check_causal_overclaim(
            text, section_title="摘要", has_experimental_data=False
        )
        assert "有效提升" not in downgraded
        assert "显著改善" not in downgraded