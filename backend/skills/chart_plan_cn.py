"""
图表计划技能

调用 ChartAgent 根据大纲和数据条件生成图表计划。
每个图表标注"数据图"或"理论模型图"类型。

execute(context) -> {chart_plans: list}
"""

import logging
from typing import Any

from agents.chart_agent import ChartAgent
from core.models import PaperOutline, ChartPlan

logger = logging.getLogger(__name__)


async def execute(context: dict) -> dict:
    """
    执行图表计划技能

    Args:
        context: {
            "mock_mode": bool,              # 是否启用模拟模式
            "outline": dict,                # 论文大纲（序列化字典）
            "data_condition": dict | None,  # 数据条件 {has_real_data, data_type, ...}
            "project_id": str,              # 项目ID
        }

    Returns:
        {
            "chart_plans": list[dict],       # 图表计划列表
            "chart_count": int,              # 图表总数
            "data_charts": int,              # 数据图数量
            "theory_charts": int,            # 理论模型图数量
            "charts_by_section": dict,       # {section_id: [chart_dict, ...]}
        }
    """
    mock_mode = context.get("mock_mode", False)
    outline_dict = context.get("outline", {})
    data_condition = context.get("data_condition", None)

    outline = _dict_to_outline(outline_dict) if outline_dict else None

    if mock_mode or outline is None:
        logger.info("Mock模式：使用模拟图表计划")
        chart_plans = _mock_chart_plans(data_condition)
    else:
        try:
            agent = ChartAgent()
            chart_plans = await agent.generate_chart_plan(outline, data_condition)
        except Exception as e:
            logger.warning(f"ChartAgent调用失败，使用Mock回退: {e}")
            chart_plans = _mock_chart_plans(data_condition)

    serialized = [_serialize_chart(c) for c in chart_plans]
    data_charts = sum(1 for c in chart_plans if "数据图" in (c.description or ""))
    theory_charts = len(chart_plans) - data_charts

    charts_by_section: dict[str, list[dict]] = {}
    for c in chart_plans:
        sid = c.section_id or "unknown"
        if sid not in charts_by_section:
            charts_by_section[sid] = []
        charts_by_section[sid].append(_serialize_chart(c))

    return {
        "chart_plans": serialized,
        "chart_count": len(chart_plans),
        "data_charts": data_charts,
        "theory_charts": theory_charts,
        "charts_by_section": charts_by_section,
    }


def _serialize_chart(chart: ChartPlan) -> dict:
    """序列化图表计划"""
    return {
        "chart_id": chart.chart_id,
        "chart_type": chart.chart_type,
        "title": chart.title,
        "description": chart.description,
        "section_id": chart.section_id,
    }


def _dict_to_outline(d: dict) -> PaperOutline | None:
    """将字典转为 PaperOutline"""
    if not d:
        return None
    try:
        from core.config import PaperType
        from core.models import Section

        sections = []
        for s in d.get("sections", []):
            subs = [
                Section(
                    id=sub.get("id", ""), title=sub.get("title", ""),
                    level=sub.get("level", 2), summary=sub.get("summary", ""),
                    estimated_words=sub.get("estimated_words", 500),
                )
                for sub in s.get("subsections", [])
            ]
            sections.append(Section(
                id=s.get("id", ""), title=s.get("title", ""),
                level=s.get("level", 1), summary=s.get("summary", ""),
                estimated_words=s.get("estimated_words", 1000),
                subsections=subs,
            ))

        pt_val = d.get("paper_type", "empirical")
        try:
            pt = PaperType(pt_val) if pt_val in PaperType._value2member_map_ else PaperType.EMPIRICAL
        except Exception:
            pt = PaperType.EMPIRICAL

        return PaperOutline(
            title=d.get("title", "未命名论文"), paper_type=pt,
            sections=sections,
            estimated_charts=[], estimated_data_sources=[],
            risks=[], innovation_points=[],
        )
    except Exception as e:
        logger.error(f"大纲反序列化失败: {e}")
        return None


def _mock_chart_plans(data_condition: dict | None) -> list[ChartPlan]:
    """生成模拟图表计划"""
    has_data = data_condition.get("has_real_data", False) if data_condition else False

    charts = [
        ChartPlan(
            chart_type="flowchart", title="研究理论框架",
            description="【理论模型图】展示核心变量间的理论关系与假设路径",
            section_id="sec_1",
        ),
        ChartPlan(
            chart_type="table", title="变量定义与测度方式",
            description="【理论模型图】各变量的操作化定义、测度指标及参考来源",
            section_id="sec_3",
        ),
    ]

    if has_data:
        charts.extend([
            ChartPlan(
                chart_type="table", title="变量描述性统计与相关性矩阵",
                description="【数据图】报告各变量均值、标准差及Pearson相关系数",
                section_id="sec_4",
            ),
            ChartPlan(
                chart_type="table", title="基准回归结果",
                description="【数据图】逐步回归结果汇总",
                section_id="sec_4",
            ),
            ChartPlan(
                chart_type="bar", title="异质性分析图示",
                description="【数据图】分组回归系数对比",
                section_id="sec_4",
            ),
        ])
    else:
        charts.append(ChartPlan(
            chart_type="flowchart", title="理论推导逻辑链",
            description="【理论模型图】从文献到假设的理论推导过程",
            section_id="sec_2",
        ))

    return charts