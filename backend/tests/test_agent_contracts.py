"""
测试：Agent 协议约定（contracts）

验证所有 Agent 的输入输出模型是否正确
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_agent_input_base():
    from core.contracts import AgentInput
    inp = AgentInput(project_id="test-001")
    assert inp.project_id == "test-001"
    assert inp.context == {}
    assert inp.previous_outputs == {}
    assert AgentInput.__name__ == "AgentInput"


def test_agent_output_base():
    from core.contracts import AgentOutput
    out = AgentOutput(agent_name="test_agent", status="success", confidence=0.8)
    assert out.agent_name == "test_agent"
    assert out.status == "success"
    assert out.confidence == 0.8
    assert out.evidence_ids == []
    assert out.risk_flags == []
    assert out.is_publishable is True


def test_intent_parser_io():
    from core.contracts import IntentParserInput, IntentParserOutput
    inp = IntentParserInput(project_id="test-001", context={"raw_answers": ["test"]})
    assert inp.project_id == "test-001"

    out = IntentParserOutput(
        agent_name="intent_parser",
        topic="AI教育",
        problem="案例资源不足",
        style="实践",
        research_subject=["学生"],
        data_condition={"status": "无数据"},
        target_journal="教育类期刊",
        keywords=["AI", "教育"],
        constraints={},
        recommended_paper_types=["teaching_reform"]
    )
    assert out.topic == "AI教育"
    assert len(out.keywords) > 0


def test_paper_type_io():
    from core.contracts import PaperTypeDecisionInput, PaperTypeDecisionOutput
    inp = PaperTypeDecisionInput(project_id="test-001")
    out = PaperTypeDecisionOutput(
        agent_name="paper_type_agent",
        paper_type="teaching_reform",
        confidence=0.85,
        reasoning="用户无数据",
        risk_warnings=["无法写作实证论文"],
        feasibility_note="建议改为教学改革型"
    )
    assert out.paper_type == "teaching_reform"
    assert len(out.risk_warnings) > 0


def test_outline_io():
    from core.contracts import OutlineInput, OutlineOutput
    inp = OutlineInput(project_id="test-001", paper_type="teaching_reform")
    out = OutlineOutput(
        agent_name="outline_agent",
        outline=[{
            "title": "问题提出",
            "summary": "提出问题",
            "estimated_words": 2000,
            "sections": []
        }]
    )
    assert len(out.outline) > 0


def test_data_assessment_io():
    from core.contracts import DataAssessmentInput, DataAssessmentOutput
    inp = DataAssessmentInput(project_id="test-001")
    assert inp.project_id == "test-001"

    out = DataAssessmentOutput(
        agent_name="data_agent",
        can_do_empirical=False,
        can_do_case_study=True,
        can_do_teaching_reform=True,
        forbidden_claims=["不能写样本数量"],
        recommended_path="教学改革型论文",
        risk_level="high"
    )
    assert out.can_do_empirical is False
    assert len(out.forbidden_claims) > 0


def test_chart_plan_io():
    from core.contracts import ChartPlanInput, ChartPlanOutput
    inp = ChartPlanInput(project_id="test-001")
    out = ChartPlanOutput(
        agent_name="chart_agent",
        chart_plans=[],
        blocked_charts=[]
    )
    assert out.agent_name == "chart_agent"


def test_review_io():
    from core.contracts import ReviewInput, ReviewOutput
    out = ReviewOutput(
        agent_name="reviewer",
        score=78.0,
        overall_assessment="总体评价良好",
        recommendation="修改后发表",
        weaknesses=[],
        revision_suggestions=[]
    )
    assert 0 <= out.score <= 100


def test_quality_io():
    from core.contracts import QualityInput, QualityOutput
    out = QualityOutput(
        agent_name="quality_agent",
        overall_score=75.0,
        grade="B",
        dimension_scores={"文献": 80, "数据": 60},
        risk_flags=[]
    )
    assert out.grade in ("A", "B", "C", "D")


def test_all():
    print("测试 Agent 协议约定...")
    test_agent_input_base()
    test_agent_output_base()
    test_intent_parser_io()
    test_paper_type_io()
    test_outline_io()
    test_data_assessment_io()
    test_chart_plan_io()
    test_review_io()
    test_quality_io()
    print("✅ 所有 Agent 协议测试通过")


if __name__ == "__main__":
    test_all()
