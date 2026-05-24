"""
测试: DataClaimDetector 数据声明检测器 (V1.1.2)

覆盖:
- 问卷/访谈/百分比/均值/统计/平台日志/规模/因果 8类声明的检测
- Mock模式 vs 正式模式行为差异
- 回归样本：15条已知风险句的检出
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from guards.data_claim_detector import (
    DataClaimDetector, DetectedClaim, DetectionResult,
    ClaimType, ClaimSeverity,
)


@pytest.fixture
def detector():
    return DataClaimDetector()


class TestSurveyDetection:
    def test_detects_questionnaire_count(self, detector):
        result = detector.detect("基于280份有效学生反馈问卷的数据分析表明", "mock")
        assert result.has_data_claims
        survey_claims = [c for c in result.claims if c.claim_type == ClaimType.SURVEY_SAMPLE]
        assert len(survey_claims) >= 1
        assert any("280" in c.claim_text for c in survey_claims)

    def test_detects_cronbach_alpha(self, detector):
        result = detector.detect("问卷信度检验 Cronbach's α=0.87", "mock")
        assert result.has_data_claims
        assert any("α" in c.claim_text or "Cronbach" in c.claim_text for c in result.claims)

    def test_detects_questionnaire_keyword(self, detector):
        result = detector.detect("问卷调查显示学生满意度较高", "mock")
        assert result.has_data_claims

    def test_detects_validity_keyword(self, detector):
        result = detector.detect("量表信效度检验通过", "mock")
        assert result.has_data_claims


class TestInterviewDetection:
    def test_detects_interview_count_wei(self, detector):
        result = detector.detect("对8位核心使用教师的深度反馈显示", "mock")
        assert result.has_data_claims
        interview_claims = [c for c in result.claims if c.claim_type == ClaimType.INTERVIEW_SAMPLE]
        assert len(interview_claims) >= 1
        assert any("8" in c.claim_text and "位" in c.claim_text for c in interview_claims)

    def test_detects_interview_count_ming(self, detector):
        result = detector.detect("访谈了15名教师和30名学生", "mock")
        assert result.has_data_claims
        assert any(c.claim_type == ClaimType.INTERVIEW_SAMPLE for c in result.claims)

    def test_detects_interviewee_keyword(self, detector):
        result = detector.detect("受访者表示平台使用方便", "mock")
        assert result.has_data_claims
        assert any(c.claim_type == ClaimType.INTERVIEW_SAMPLE for c in result.claims)


class TestPercentageDetection:
    def test_detects_student_percentage(self, detector):
        result = detector.detect("82%的学生认为AI生成的案例更贴近现实", "mock")
        assert result.has_data_claims
        pct = [c for c in result.claims if c.claim_type == ClaimType.PERCENTAGE]
        assert len(pct) >= 1
        assert any("82" in c.claim_text for c in pct)

    def test_detects_rate_increase(self, detector):
        result = detector.detect("学生主动发言率提升了约30%", "mock")
        assert result.has_data_claims
        assert any(c.claim_type == ClaimType.PERCENTAGE for c in result.claims)

    def test_detects_percentage_without_context(self, detector):
        result = detector.detect("覆盖率超过65%", "mock")
        assert result.has_data_claims


class TestMeanDetection:
    def test_detects_m_score(self, detector):
        result = detector.detect("学生整体满意度评分M=4.2/5.0", "mock")
        assert result.has_data_claims
        mean_claims = [c for c in result.claims if c.claim_type == ClaimType.MEAN_SCORE]
        assert len(mean_claims) >= 1

    def test_detects_median(self, detector):
        result = detector.detect("中位数从1.6小时增长至2.9小时", "mock")
        assert result.has_data_claims
        assert any(c.claim_type == ClaimType.MEAN_SCORE for c in result.claims)

    def test_detects_std(self, detector):
        result = detector.detect("标准差为12.3，四分位间距为8.5", "mock")
        assert result.has_data_claims


class TestStatisticalDetection:
    def test_detects_p_value(self, detector):
        result = detector.detect("实验组显著优于对照组（p<0.05）", "mock")
        assert result.has_data_claims
        stat = [c for c in result.claims if c.claim_type == ClaimType.STATISTICAL_TEST]
        assert len(stat) >= 1

    def test_detects_regression(self, detector):
        result = detector.detect("回归分析结果表明", "mock")
        assert result.has_data_claims

    def test_detects_sem(self, detector):
        result = detector.detect("结构方程模型拟合指标CFI=0.92", "mock")
        assert result.has_data_claims


class TestPlatformLogDetection:
    def test_detects_platform_log_count(self, detector):
        result = detector.detect("平台日志覆盖327门课程、12860名学生", "mock")
        assert result.has_data_claims

    def test_detects_monthly_frequency(self, detector):
        result = detector.detect("教师月均登录频次为8.5次", "mock")
        assert result.has_data_claims
        assert any(c.claim_type in (ClaimType.PLATFORM_LOG, ClaimType.FREQUENCY) for c in result.claims)

    def test_detects_usage_frequency(self, detector):
        result = detector.detect("学生端月人均案例浏览量为6.2个", "mock")
        assert result.has_data_claims
        assert any(c.claim_type == ClaimType.FREQUENCY for c in result.claims)


class TestScaleNumberDetection:
    def test_detects_course_count(self, detector):
        result = detector.detect("已在12门课程中应用", "mock")
        assert result.has_data_claims
        scale = [c for c in result.claims if c.claim_type == ClaimType.SCALE_NUMBER]
        assert any("12" in c.claim_text for c in scale)

    def test_detects_student_count(self, detector):
        result = detector.detect("17位教师和1200余名学生开放使用", "mock")
        assert result.has_data_claims
        scale = [c for c in result.claims if c.claim_type == ClaimType.SCALE_NUMBER]
        assert len(scale) >= 1

    def test_detects_case_count(self, detector):
        result = detector.detect("累计收录案例420余个", "mock")
        assert result.has_data_claims
        scale = [c for c in result.claims if c.claim_type == ClaimType.SCALE_NUMBER]
        assert any("420" in c.claim_text for c in scale)

    def test_detects_file_count(self, detector):
        result = detector.detect("文件资料30份", "mock")
        assert result.has_data_claims
        scale = [c for c in result.claims if c.claim_type == ClaimType.SCALE_NUMBER]
        assert any("30" in c.claim_text for c in scale)


class TestCausalDetection:
    def test_detects_effective_improvement(self, detector):
        result = detector.detect("有效提升学生创业认知", "mock")
        assert result.has_data_claims
        causal = [c for c in result.claims if c.claim_type == ClaimType.CAUSAL_OVERCLAIM]
        assert len(causal) >= 1
        assert any(c.action == "downgrade" for c in causal)

    def test_detects_significant_improvement(self, detector):
        result = detector.detect("显著改善了课堂参与度", "mock")
        assert result.has_data_claims
        causal = [c for c in result.claims if c.claim_type == ClaimType.CAUSAL_OVERCLAIM]
        assert any("downgrade" == c.action for c in causal)

    def test_causal_allow_with_real_data(self, detector):
        result = detector.detect("有效提升学生创业认知", "formal", has_real_data=True)
        causal = [c for c in result.claims if c.claim_type == ClaimType.CAUSAL_OVERCLAIM]
        for c in causal:
            assert c.action == "allow"


class TestMockVsFormal:
    def test_mock_mode_blocks_survey(self, detector):
        result = detector.detect("280份有效问卷", "mock")
        for c in result.claims:
            if c.claim_type == ClaimType.SURVEY_SAMPLE:
                assert c.action == "block"

    def test_formal_without_data_blocks(self, detector):
        result = detector.detect("280份有效问卷", "formal", has_real_data=False)
        for c in result.claims:
            if c.claim_type == ClaimType.SURVEY_SAMPLE:
                assert c.action == "block"

    def test_formal_with_data_requires_evidence(self, detector):
        result = detector.detect("280份有效问卷", "formal", has_real_data=True)
        for c in result.claims:
            if c.claim_type == ClaimType.SURVEY_SAMPLE:
                assert c.action == "require_evidence"


class TestIsSectionSafe:
    def test_safe_text_passes(self, detector):
        safe_text = "本研究基于教育学理论，探讨智慧课堂的建设路径。"
        passed, result = detector.is_section_safe(safe_text, "mock")
        assert passed

    def test_unsafe_text_fails(self, detector):
        unsafe_text = "基于280份有效问卷，82%的学生认为效果显著（p<0.05）。"
        passed, result = detector.is_section_safe(unsafe_text, "mock")
        assert not passed


class TestRegressionSamples:
    """V1.1.2 回归样本：15条已知风险句必须全部命中"""

    REGRESSION_SAMPLES = [
        "基于280份有效学生反馈问卷",
        "82%的学生认为AI生成的案例比传统教材案例更新颖",
        "学生主动发言率提升了约30%",
        "教师端反馈显示，备课时间节省了约40%",
        "17位教师和1200余名学生开放使用",
        "教师月均登录频次为8.5次",
        "学生端月人均案例浏览量为6.2个",
        "对8位核心使用教师的深度反馈显示",
        "平台日志覆盖327门课程/12860名学生",
        "教师访谈15人、文件资料30份",
        "课堂互动频次上升42.3%",
        "中位数从1.6小时增长至2.9小时",
        "实验组显著优于对照组",
        "Cronbach's α=0.87",
        "p<0.05",
    ]

    @pytest.mark.parametrize("sample", REGRESSION_SAMPLES)
    def test_regression_sample_detected(self, detector, sample):
        result = detector.detect(sample, "mock")
        assert result.has_data_claims, f"回归样本未被检测到: '{sample}'"


class TestDetectionResultSummary:
    def test_summary_counts_are_accurate(self, detector):
        text = "基于280份问卷，82%的学生认为效果有效提升。访谈了8位教师。"
        result = detector.detect(text, "mock")
        summary = result.summary()
        assert summary["has_data_claims"]
        assert summary["total_claims"] >= 3


class TestDowngradeMap:
    def test_downgrade_effective_improvement(self, detector):
        result = detector._downgrade_expression("有效提升学生能力")
        assert "有效提升" not in result
        assert "初步促进" in result

    def test_downgrade_proved(self, detector):
        result = detector._downgrade_expression("这证明了假说的正确性")
        assert "证明" not in result
        assert "初步表明" in result

    def test_downgrade_significant(self, detector):
        result = detector._downgrade_expression("显著提升教学效果")
        assert "显著提升" not in result
        assert "改善趋势" in result or "在教学观察中表现出" in result


class TestPlaceholderGeneration:
    def test_generates_placeholder_for_survey(self, detector):
        placeholder = detector._generate_placeholder(ClaimType.SURVEY_SAMPLE, "280份问卷")
        assert "问卷" in placeholder or "待补充" in placeholder

    def test_generates_placeholder_for_interview(self, detector):
        placeholder = detector._generate_placeholder(ClaimType.INTERVIEW_SAMPLE, "8位教师")
        assert "待补充" in placeholder

    def test_generates_placeholder_for_percentage(self, detector):
        placeholder = detector._generate_placeholder(ClaimType.PERCENTAGE, "82%")
        assert "待补充" in placeholder