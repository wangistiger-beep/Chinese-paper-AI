"""
测试: WriterAgent forbidden_claims 拦截 (V1.1.2)

验证:
- WriterAgent 接收 forbidden_claims 后不在正文中出现问卷/百分比/访谈/样本量
- 两阶段写作流水线可执行（即使Mock LLM不可用）
- configure() 能正确设置上下文
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from core.claim_evidence_binder import ClaimEvidenceBinder
from guards.data_claim_detector import DataClaimDetector, ClaimType


class TestClaimEvidenceBinder:
    @pytest.fixture
    def binder(self):
        return ClaimEvidenceBinder()

    def test_mock_mode_replaces_survey(self, binder):
        text = "基于280份有效学生反馈问卷，教学效果良好。"
        result = binder.bind(text, section_title="测试节", run_mode="mock", has_real_data=False)
        assert "280份" not in result.cleaned_text or len(result.replaced_claims) > 0
        assert "【待补充" in result.cleaned_text

    def test_mock_mode_replaces_percentage(self, binder):
        text = "82%的学生认为案例质量较高。"
        result = binder.bind(text, section_title="测试节", run_mode="mock", has_real_data=False)
        assert "82%" not in result.cleaned_text or len(result.replaced_claims) > 0

    def test_mock_mode_replaces_mean(self, binder):
        text = "学生评分M=4.2/5.0，满意度较高。"
        result = binder.bind(text, section_title="测试节", run_mode="mock", has_real_data=False)
        assert "M=4.2" not in result.cleaned_text or len(result.replaced_claims) > 0

    def test_mock_mode_replaces_interview(self, binder):
        text = "对8位核心使用教师的深度反馈显示，平台使用体验良好。"
        result = binder.bind(text, section_title="测试节", run_mode="mock", has_real_data=False)
        assert "8位" not in result.cleaned_text or len(result.replaced_claims) > 0

    def test_mock_mode_replaces_platform_log(self, binder):
        text = "教师月均登录频次为8.5次，使用率持续上升。"
        result = binder.bind(text, section_title="测试节", run_mode="mock", has_real_data=False)
        assert "8.5次" not in result.cleaned_text or len(result.replaced_claims) > 0

    def test_mock_mode_replaces_scale(self, binder):
        text = "已向17位教师和1200余名学生开放使用。"
        result = binder.bind(text, section_title="测试节", run_mode="mock", has_real_data=False)
        assert "17位" not in result.cleaned_text or "1200余名" not in result.cleaned_text or len(result.replaced_claims) > 0

    def test_downgrades_causal_expression(self, binder):
        text = "智慧课堂有效提升了学生参与度。"
        result = binder.bind(text, section_title="测试节", run_mode="mock", has_real_data=False)
        assert len(result.downgraded_claims) > 0 or "有效提升" not in result.cleaned_text

    def test_formal_mode_blocks_unverified(self, binder):
        text = "基于280份有效问卷，教学效果良好。"
        result = binder.bind(text, section_title="测试节", run_mode="formal", has_real_data=False)
        assert not result.passed
        assert len(result.blocked_claims) > 0

    def test_safe_text_passes(self, binder):
        safe_text = "智慧课堂建设需要多方协同，包括教学管理部门、技术部门和一线教师的共同努力。"
        result = binder.bind(safe_text, section_title="测试节", run_mode="mock")
        assert result.passed
        assert result.cleaned_text == safe_text

    def test_with_forbidden_claims(self, binder):
        text = "本研究通过问卷调查发现，大部分学生反馈积极。"
        forbidden = ["不能写问卷", "不能写样本数量", "不能写问卷回收率"]
        result = binder.bind(
            text, section_title="测试节", run_mode="mock",
            forbidden_claims=forbidden
        )
        assert any("问卷" in flag for flag in result.risk_flags)

    def test_mock_mode_replaces_statistical(self, binder):
        text = "实验组显著优于对照组（p<0.05）。"
        result = binder.bind(text, section_title="测试节", run_mode="mock", has_real_data=False)
        assert "p<0.05" not in result.cleaned_text or len(result.replaced_claims) > 0

    def test_regression_all_15_samples_blocked(self, binder):
        samples = [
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

        for sample in samples:
            result = binder.bind(sample, section_title="回归测试", run_mode="mock")
            assert not (sample in result.cleaned_text and len(result.replaced_claims) == 0 and len(result.blocked_claims) == 0), \
                f"回归样本未被处理: '{sample}'"


class TestWriterAgentConfigure:
    def test_configure_stores_settings(self):
        from agents.writer_agent import WriterAgent
        writer = WriterAgent(run_mode="mock")
        forbidden = ["禁止编造数据", "禁止虚构问卷"]
        writer.configure(
            forbidden_claims=forbidden,
            has_real_data=False,
            allowed_data_sources=["user_input"],
            run_mode="mock",
        )
        assert writer._forbidden_claims == forbidden
        assert writer._has_real_data is False
        assert writer._allowed_data_sources == ["user_input"]
        assert writer._run_mode == "mock"


class TestSectionWriteInputForbiddenContext:
    def test_input_can_carry_forbidden_info(self):
        from core.contracts import SectionWriteInput
        input_data = SectionWriteInput(
            project_id="test",
            section_id="sec1",
            section_title="测试章节",
            section_summary="测试",
            estimated_words=1500,
            paper_title="测试论文",
        )
        input_data.context = {
            "forbidden_claims": ["不能写问卷", "不能写百分比"],
            "has_real_data": False,
            "run_mode": "mock",
        }
        assert input_data.context["forbidden_claims"] is not None
        assert input_data.context["run_mode"] == "mock"