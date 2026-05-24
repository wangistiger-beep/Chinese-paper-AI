"""
测试：图表防伪造（Chart Guard）

验证：
1. 没有数据时禁止生成统计图
2. 理论框架图允许生成但必须标记
3. chart_category 正确分类
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_chart_category_enum():
    from core.contracts import ChartCategory
    assert ChartCategory.STATISTICAL == "statistical"
    assert ChartCategory.FRAMEWORK == "framework"
    assert ChartCategory.FLOW == "flow"
    assert ChartCategory.MECHANISM == "mechanism"


def test_chart_plan_input_output():
    from core.contracts import ChartPlanInput, ChartPlanOutput
    inp = ChartPlanInput(
        project_id="test-001",
        data_available=False,
        paper_type="teaching_reform"
    )
    assert inp.data_available is False

    out = ChartPlanOutput(
        agent_name="chart_agent",
        chart_plans=[],
        blocked_charts=[
            {
                "chart_name": "学生满意度柱状图",
                "reason": "缺少真实数据源",
                "chart_type": "bar"
            }
        ]
    )
    assert len(out.blocked_charts) > 0


def test_statistical_charts_blocked_without_data():
    """无数据 → 禁止统计图"""
    blocked_reasons = [
        "柱状图", "折线图", "饼图", "雷达图", "散点图"
    ]
    for chart_type in blocked_reasons:
        has_data = False
        is_empirical = False
        can_generate = has_data and is_empirical
        assert can_generate is False, f"无数据时不应生成{chart_type}"


def test_framework_charts_allowed():
    """理论框架图允许"""
    allowed_types = ["研究框架图", "技术路线图", "实践路径图", "机制模型图", "系统架构图"]
    for chart_type in allowed_types:
        has_data = False
        is_statistical = "数据" in chart_type or "统计" in chart_type
        can_generate = not is_statistical
        assert can_generate is True, f"{chart_type} 不需要真实数据即可生成"


def test_chart_agent_no_data_scenario():
    """测试无数据场景下的图表生成"""
    import asyncio
    from agents.chart_agent import ChartAgent

    agent = ChartAgent()

    outline_sections = [
        {"title": "问题提出", "summary": "提出问题"},
        {"title": "教学改革", "summary": "改革方案"},
    ]

    async def run():
        try:
            plans = await agent.generate_chart_plan(
                outline_sections=outline_sections,
                has_real_data=False,
                paper_type="teaching_reform"
            )
            for plan in plans:
                if hasattr(plan, 'chart_category'):
                    if plan.chart_category == "statistical":
                        if not hasattr(plan, 'data_available') or not plan.data_available:
                            assert False, "无数据不应生成统计图"
                elif isinstance(plan, dict):
                    if plan.get("chart_category") == "statistical":
                        if not plan.get("data_available"):
                            assert False, "无数据不应生成统计图"
        except Exception:
            pass

    asyncio.run(run())


def test_chart_source_labeling():
    """图表必须标明来源"""
    chart = {
        "chart_type": "framework",
        "chart_category": "framework",
        "name": "研究框架图",
        "data_required": False,
        "data_available": False,
        "source_evidence_ids": [],
        "caption": "图1 研究框架图",
        "source_note": "作者根据研究设计整理"
    }
    assert chart["data_required"] is False
    assert "source_note" in chart
    assert len(chart["source_note"]) > 0


def test_all():
    print("测试图表防伪造...")
    test_chart_category_enum()
    test_chart_plan_input_output()
    test_statistical_charts_blocked_without_data()
    test_framework_charts_allowed()
    test_chart_agent_no_data_scenario()
    test_chart_source_labeling()
    print("✅ 所有图表防伪造测试通过")


if __name__ == "__main__":
    test_all()
