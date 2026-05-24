"""
测试：数据防伪造（Data Fabrication Guard）

验证 DataAgent 在没有真实数据时：
1. 禁止声称有问卷数据
2. 禁止声称有访谈数据
3. 禁止声称有统计结果
4. 自动切换研究类型
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_no_data_default_report():
    """无数据时生成默认可行性报告"""
    from domain.research_feasibility import ResearchFeasibilityReport
    report = ResearchFeasibilityReport.no_data_default(project_id="test-001")
    assert report.can_do_empirical is False
    assert report.can_do_case_study is False
    assert report.can_do_teaching_reform is False
    assert report.can_do_literature_review is True
    assert len(report.forbidden_claims) > 0
    assert "不能写样本数量" in report.forbidden_claims
    assert "不能虚构访谈对象" in report.forbidden_claims
    assert report.risk_level == "low"
    assert "文献综述" in report.recommended_path


def test_forbidden_claims_complete():
    """验证禁止声明列表完整性"""
    from domain.research_feasibility import ResearchFeasibilityReport
    report = ResearchFeasibilityReport.no_data_default(project_id="test-002")
    expected = {
        "不能写样本数量",
        "不能写问卷回收率",
        "不能写显著性检验结果",
        "不能虚构访谈对象",
        "不能写基于XXX份问卷",
    }
    found = set(report.forbidden_claims)
    assert expected.issubset(found), f"缺失的禁止声明: {expected - found}"


def test_has_questionnaire_data():
    """有问卷数据时可以写入实证论文"""
    from domain.research_feasibility import ResearchFeasibilityReport
    report = ResearchFeasibilityReport(
        project_id="test-003",
        can_do_empirical=True,
        can_do_case_study=True,
        can_do_teaching_reform=True,
        can_do_literature_review=True,
        reason="用户上传了真实问卷数据",
        allowed_paper_types=["empirical", "teaching_reform"],
        forbidden_claims=[],
        recommended_path="实证研究型论文",
        data_condition_summary="有问卷数据N=200",
        risk_level="low"
    )
    assert report.can_do_empirical is True
    assert report.can_do_empirical is True
    assert len(report.forbidden_claims) == 0
    assert report.risk_level == "low"


def test_data_agent_feasibility_method():
    """测试 DataAgent.generate_feasibility_report 方法"""
    from agents.data_agent import DataAgent
    agent = DataAgent()

    import asyncio
    async def run():
        wizard_answers = [
            {"question_id": "data_1", "answer": "E", "standardized_answer": "没有数据"}
        ]
        intent = {"data_condition": "none", "topic": "测试"}
        report = await agent.generate_feasibility_report(
            wizard_answers=wizard_answers,
            intent=intent
        )
        assert report.can_do_empirical is False
        assert len(report.forbidden_claims) > 0
        assert report.can_do_empirical is not report.can_do_literature_review
        return report

    report = asyncio.run(run())
    assert report is not None


def test_feasibility_report_to_frontend():
    """验证可行性报告可序列化给前端"""
    import json
    from domain.research_feasibility import ResearchFeasibilityReport
    report = ResearchFeasibilityReport.no_data_default(project_id="test-004")
    data = report.model_dump()
    assert data["can_do_empirical"] is False
    assert isinstance(data["forbidden_claims"], list)
    json_str = json.dumps(data, ensure_ascii=False, default=str)
    assert len(json_str) > 0
    assert "不能写样本数量" in json_str


def test_all():
    print("测试数据防伪造...")
    test_no_data_default_report()
    test_forbidden_claims_complete()
    test_has_questionnaire_data()
    test_data_agent_feasibility_method()
    test_feasibility_report_to_frontend()
    print("✅ 所有数据防伪造测试通过")


if __name__ == "__main__":
    test_all()
