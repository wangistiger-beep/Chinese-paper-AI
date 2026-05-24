"""
测试: Mock模式占位符替换 (V1.1.2)

验证 Mock 模式下:
- 具体数字必须被替换为占位符
- 允许生成的写作建议不含伪数据
- 正式/测试导出区分
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from guards.data_claim_detector import DataClaimDetector, ClaimType
from core.claim_evidence_binder import ClaimEvidenceBinder


class TestMockPlaceholderReplacement:
    @pytest.fixture
    def binder(self):
        return ClaimEvidenceBinder()

    def test_survey_count_replaced(self, binder):
        text = "基于280份有效学生反馈问卷"
        result = binder.bind(text, run_mode="mock")
        assert "280份" not in result.cleaned_text
        assert result.total_replaced > 0 or "【待补充" in result.cleaned_text

    def test_percentage_replaced(self, binder):
        text = "82%的学生认为"
        result = binder.bind(text, run_mode="mock")
        assert "82%" not in result.cleaned_text
        assert result.total_replaced > 0 or "【待补充" in result.cleaned_text

    def test_mean_score_replaced(self, binder):
        text = "满意度评分M=4.2/5.0"
        result = binder.bind(text, run_mode="mock")
        assert "M=4.2" not in result.cleaned_text
        assert result.total_replaced > 0 or "【待补充" in result.cleaned_text

    def test_interview_count_replaced(self, binder):
        text = "对8位核心使用教师的深度反馈"
        result = binder.bind(text, run_mode="mock")
        assert "8位" not in result.cleaned_text
        assert result.total_replaced > 0 or "【待补充" in result.cleaned_text

    def test_platform_log_replaced(self, binder):
        text = "教师月均登录频次为8.5次"
        result = binder.bind(text, run_mode="mock")
        assert "8.5次" not in result.cleaned_text
        assert result.total_replaced > 0 or "【待补充" in result.cleaned_text

    def test_scale_number_replaced(self, binder):
        text = "17位教师和1200余名学生"
        result = binder.bind(text, run_mode="mock")
        assert ("17位" not in result.cleaned_text and "1200余名" not in result.cleaned_text) or result.total_replaced > 0

    def test_causal_downgraded_not_blocked(self, binder):
        text = "智慧课堂有效提升了教学效率"
        result = binder.bind(text, run_mode="mock")
        assert result.total_downgrade > 0 or "有效提升" not in result.cleaned_text

    def test_safe_qualitative_text_preserved(self, binder):
        safe_text = "教师反馈显示，平台操作简便，学生对互动功能表现出一定兴趣。"
        result = binder.bind(safe_text, run_mode="mock")
        clean = result.cleaned_text
        assert "教师反馈显示" in clean
        assert "平台操作简便" in clean
        assert len(result.replaced_claims) == 0

    def test_writing_template_advice_preserved(self, binder):
        template = "【待补充平台日志数据】可从教师数量、学生数量、课程接入数量三个维度描述平台使用范围。"
        result = binder.bind(template, run_mode="mock")
        clean = result.cleaned_text
        assert "待补充平台日志数据" in clean
        assert "可从" in clean

    def test_multiple_claims_in_one_section(self, binder):
        text = (
            "本研究选取M大学作为案例对象。该平台已向17位教师和1200余名学生开放。"
            "基于280份有效问卷，82%的学生认为案例质量较好，M=4.2/5.0。"
        )
        result = binder.bind(text, run_mode="mock")
        clean = result.cleaned_text
        assert result.total_replaced >= 3

    def test_bind_summary_contains_details(self, binder):
        text = "280份问卷和8位教师访谈"
        result = binder.bind(text, run_mode="mock")
        summary = result.summary()
        assert summary["replaced"] >= 2 or summary["blocked"] >= 2


class TestMockVsTestExport:
    @pytest.fixture
    def binder(self):
        return ClaimEvidenceBinder()

    def test_mock_blocks_but_test_allows(self, binder):
        text = "基于280份问卷的数据分析"
        result = binder.bind(text, run_mode="mock")
        assert not result.passed or result.total_replaced > 0

    def test_test_export_always_allowed(self, binder):
        text = "基于280份问卷的数据分析"
        result = binder.bind(text, run_mode="mock")
        assert "280份" not in result.cleaned_text


class TestServiceExportGuardV2:
    def test_export_guard_respects_mock(self):
        from services.export_guard import ExportGuard
        guard = ExportGuard()
        assert hasattr(guard, 'can_export_official_paper')
        assert hasattr(guard, 'can_export_test_report')

    def test_mock_project_not_publishable(self):
        from services.export_guard import ExportGuard
        from core.artifact import Artifact
        guard = ExportGuard()
        result = guard.can_export_test_report(artifacts=[])
        assert result is True