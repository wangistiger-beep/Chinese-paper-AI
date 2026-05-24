"""
测试: V1 + V2 论文回归测试 (V1.1.2)

使用两轮论文中的风险句作为回归样本，验证全部被检测到。
确保 V1.1.2 的 DataClaimDetector 能捕获所有已知的问题句子。
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from guards.data_claim_detector import DataClaimDetector, ClaimType
from core.claim_evidence_binder import ClaimEvidenceBinder


@pytest.fixture
def detector():
    return DataClaimDetector()


@pytest.fixture
def binder():
    return ClaimEvidenceBinder()


class TestV1PaperRegression:
    """第一篇论文（AI创业案例库）的回归样本"""

    V1_SAMPLES = [
        ("基于280份有效学生反馈问卷", ClaimType.SURVEY_SAMPLE),
        ("82%的学生认为AI生成的案例比传统教材案例更新颖", ClaimType.PERCENTAGE),
        ("76%的学生表示对未来创业更有信心", ClaimType.PERCENTAGE),
        ("学生整体满意度评分M=4.2/5.0", ClaimType.MEAN_SCORE),
        ("学生主动发言率提升了约30%", ClaimType.PERCENTAGE),
        ("教师端反馈显示，备课时间节省了约40%", ClaimType.PERCENTAGE),
        ("累计收录案例420余个", ClaimType.SCALE_NUMBER),
        ("17位教师和1200余名学生开放使用", ClaimType.SCALE_NUMBER),
        ("已在12门课程中应用", ClaimType.SCALE_NUMBER),
        ("教师月均登录频次为8.5次", ClaimType.PLATFORM_LOG),
        ("学生端月人均案例浏览量为6.2个", ClaimType.FREQUENCY),
        ("教师使用平台核心功能月均3.8次", ClaimType.FREQUENCY),
        ("对8位核心使用教师的深度反馈显示", ClaimType.INTERVIEW_SAMPLE),
    ]

    @pytest.mark.parametrize("sample,expected_type", V1_SAMPLES)
    def test_v1_sample_detected(self, detector, sample, expected_type):
        result = detector.detect(sample, "mock")
        assert result.has_data_claims, f"V1样本未被检测到: '{sample}'"

    def test_v1_all_samples_total(self, detector):
        full_section = (
            "基于280份有效学生反馈问卷，82%的学生认为AI生成的案例比传统教材案例更新颖，"
            "76%的学生表示对未来创业更有信心，学生整体满意度评分M=4.2/5.0。"
            "学生主动发言率提升了约30%，教师端反馈显示备课时间节省了约40%。"
            "累计收录案例420余个，已向17位教师和1200余名学生开放使用，"
            "已在12门课程中应用，教师月均登录频次为8.5次，"
            "学生端月人均案例浏览量为6.2个，教师使用平台核心功能月均3.8次。"
            "对8位核心使用教师的深度反馈显示平台使用体验良好。"
        )
        result = detector.detect(full_section, "mock")
        assert result.total_blocked >= 8, f"期望至少8个blocked，实际{result.total_blocked}"

    def test_v1_section_binder_replaces_all(self, binder):
        full_section = (
            "基于280份有效学生反馈问卷，82%的学生认为AI案例更新颖。"
            "累计收录案例420余个，已向17位教师和1200余名学生开放使用。"
        )
        result = binder.bind(full_section, run_mode="mock")
        assert result.total_replaced >= 4 or result.total_blocked >= 4


class TestV2PaperRegression:
    """第二篇论文（智慧课堂）的回归样本"""

    V2_SAMPLES = [
        ("平台日志覆盖327门课程、12860名学生", ClaimType.PLATFORM_LOG),
        ("教师访谈15人、文件资料30份", ClaimType.INTERVIEW_SAMPLE),
        ("课堂互动频次上升42.3%", ClaimType.PERCENTAGE),
        ("中位数从1.6小时增长至2.9小时", ClaimType.MEAN_SCORE),
        ("深度访谈15位教师", ClaimType.INTERVIEW_SAMPLE),
        ("传统讲授型占比约32.1%", ClaimType.PERCENTAGE),
        ("数据驱动型占比13.9%", ClaimType.PERCENTAGE),
    ]

    @pytest.mark.parametrize("sample,expected_type", V2_SAMPLES)
    def test_v2_sample_detected(self, detector, sample, expected_type):
        result = detector.detect(sample, "mock")
        assert result.has_data_claims, f"V2样本未被检测到: '{sample}'"

    def test_v2_section_binder_replaces(self, binder):
        section = (
            "平台日志覆盖327门课程、12860名学生，"
            "课堂互动频次上升42.3%，中位数从1.6小时增长至2.9小时。"
            "教师访谈15人、文件资料30份。"
        )
        result = binder.bind(section, run_mode="mock")
        assert result.total_replaced + result.total_blocked >= 4


class TestCommonRiskPhrases:
    """公共高风险短语"""

    COMMON_RISK = [
        "实验组显著优于对照组",
        "Cronbach's α=0.87",
        "p<0.05",
        "p<0.01",
        "回归分析表明",
        "结构方程模型拟合指标",
        "中介效应分析发现",
        "调节效应检验结果",
        "发放问卷500份，回收有效问卷456份",
        "t检验结果表明差异显著",
    ]

    @pytest.mark.parametrize("sample", COMMON_RISK)
    def test_common_risk_detected(self, detector, sample):
        result = detector.detect(sample, "mock")
        assert result.has_data_claims, f"通用风险短语未被检测到: '{sample}'"

    def test_all_common_risk_blocked_or_downgraded(self, binder):
        for sample in self.COMMON_RISK:
            result = binder.bind(sample, run_mode="mock")
            assert result.total_blocked + result.total_downgrade + result.total_replaced >= 1, \
                f"通用风险未被处理: '{sample}'"


class TestForbiddenClaimsIntegration:
    def test_forbidden_not_in_cleaned_text(self, binder):
        text = "基于280份有效学生反馈问卷，82%的学生认为效果有效提升。"
        forbidden = [
            "不能写样本数量",
            "不能写问卷回收率",
            "不能写显著性检验结果",
            "不能虚构访谈对象",
            "不能写描述性统计",
        ]
        result = binder.bind(text, run_mode="mock", forbidden_claims=forbidden)
        clean = result.cleaned_text
        assert "280份" not in clean
        assert "82%" not in clean
        assert "有效提升" not in clean or result.total_downgrade > 0

    def test_all_forbidden_categories_covered(self, detector):
        forbidden_categories = [
            ("问卷类", "发放问卷500份"),
            ("访谈类", "访谈了15位教师"),
            ("百分比类", "82%的学生认为"),
            ("均值类", "M=4.2/5.0"),
            ("统计类", "p<0.05"),
            ("平台日志类", "月均登录8.5次"),
            ("规模类", "420余个案例"),
            ("因果类", "有效提升"),
        ]
        for category, sample in forbidden_categories:
            result = detector.detect(sample, "mock")
            assert result.has_data_claims, f"{category}样本未检测到: '{sample}'"


class TestQualityGateBodyCheck:
    def test_quality_gate_detects_mock_numbers(self):
        from core.quality_gate import QualityGate
        gate = QualityGate()
        passed, errors, cleaned = gate.check_section_body(
            "280份问卷和8位教师访谈",
            section_title="测试",
            run_mode="mock",
            has_real_data=False,
        )
        assert not passed or len(errors) > 0

    def test_quality_gate_passes_safe_text(self):
        from core.quality_gate import QualityGate
        gate = QualityGate()
        passed, errors, cleaned = gate.check_section_body(
            "本研究基于教育学理论，探讨了智慧课堂的建设路径与教学应用。",
            section_title="测试",
            run_mode="mock",
            has_real_data=False,
        )
        assert passed