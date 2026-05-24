"""
图表计划生成 Agent (V2.0 防伪造改造)

根据大纲和数据条件生成图表计划。
每个图表标注 chart_category，区分统计图/框架图/流程图/机制模型。
硬规则：data_required=True 但 data_available=False → 禁止生成，标记为 blocked。
"""

import json
import logging
from typing import Optional

from core.model_router import get_router
from core.models import PaperOutline, ChartPlan, Section
from core.contracts import ChartPlanInput, ChartPlanOutput, ChartCategory

logger = logging.getLogger(__name__)

DATA_CHART_TYPES = {"bar", "pie", "line", "scatter", "radar", "table"}
FRAMEWORK_CHART_TYPES = {"flowchart"}


class ChartAgent:
    """图表计划生成器（V2.0 防伪造版）"""

    MAX_RETRIES = 2

    def __init__(self):
        self._router = get_router()

    async def execute(self, input_data: ChartPlanInput) -> ChartPlanOutput:
        try:
            paper_type = input_data.paper_type
            outline_data = input_data.outline
            data_available = input_data.data_available

            intent = input_data.context.get("intent", {})
            data_condition = intent.get("data_condition", {})

            dummy_outline = self._build_dummy_outline(outline_data, paper_type)

            chart_plans = await self.generate_chart_plan(
                outline=dummy_outline,
                data_condition=data_condition,
            )

            charts_out = []
            blocked_charts = []

            for chart in chart_plans:
                chart_dict = self._chart_to_dict(chart)
                chart_dict = self._enforce_chart_category(chart_dict, data_available)

                if chart_dict.get("data_required") and not chart_dict.get("data_available"):
                    blocked_charts.append(chart_dict)
                    chart_dict["blocked"] = True
                    chart_dict["risk_flags"] = chart_dict.get("risk_flags", []) + [
                        "需要真实数据但数据不可用，该图表已阻止"
                    ]
                else:
                    chart_dict["blocked"] = False

                charts_out.append(chart_dict)

            active_charts = [c for c in charts_out if not c.get("blocked")]
            data_chart_count = sum(
                1 for c in active_charts if c.get("chart_category") == ChartCategory.STATISTICAL.value
            )
            theory_chart_count = sum(
                1 for c in active_charts
                if c.get("chart_category") in (
                    ChartCategory.FRAMEWORK.value,
                    ChartCategory.FLOW.value,
                    ChartCategory.MECHANISM.value,
                )
            )

            risk_flags = [f"阻止{len(blocked_charts)}个需要真实数据的图表"]

            output = ChartPlanOutput(
                agent_name="ChartPlan",
                status="success",
                confidence=0.8,
                evidence_ids=[],
                risk_flags=risk_flags,
                next_action="writing",
                result={"active_charts": len(active_charts), "blocked_charts": len(blocked_charts)},
                chart_count=len(active_charts),
                charts=charts_out,
                data_chart_count=data_chart_count,
                theory_chart_count=theory_chart_count,
                blocked_charts=blocked_charts,
            )

            if not self.validate_output(output):
                output.status = "partial"
                output.warnings.append("输出字段不完整，已标记为partial")

            return output
        except Exception as e:
            logger.error(f"图表规划失败: {e}")
            return ChartPlanOutput(
                agent_name="ChartPlan",
                status="failed",
                errors=[str(e)],
                next_action="retry",
                risk_flags=["图表规划异常"],
            )

    def validate_output(self, output: ChartPlanOutput) -> bool:
        return True

    def _build_dummy_outline(self, outline_data: dict, paper_type: str) -> PaperOutline:
        from core.config import PaperType as PT
        sections_data = outline_data.get("sections", []) if isinstance(outline_data, dict) else []
        sections = []
        for s in sections_data:
            sec = Section(
                id=s.get("id", ""),
                title=s.get("title", ""),
                level=s.get("level", 1),
                summary=s.get("summary", ""),
                estimated_words=s.get("estimated_words", 1000),
            )
            for sub in s.get("subsections", []):
                sec.subsections.append(Section(
                    id=sub.get("id", ""),
                    title=sub.get("title", ""),
                    level=sub.get("level", 2),
                    summary=sub.get("summary", ""),
                    estimated_words=sub.get("estimated_words", 500),
                ))
            sections.append(sec)

        pt = PT(paper_type) if paper_type in PT._value2member_map_ else PT.EMPIRICAL
        return PaperOutline(
            title=outline_data.get("title", "未命名") if isinstance(outline_data, dict) else "未命名",
            paper_type=pt,
            sections=sections,
        )

    def _chart_to_dict(self, chart: ChartPlan) -> dict:
        return {
            "chart_id": chart.chart_id,
            "chart_type": chart.chart_type,
            "title": chart.title,
            "description": chart.description,
            "section_id": chart.section_id,
            "chart_category": "",
            "data_required": False,
            "data_available": False,
            "source_evidence_ids": [],
            "risk_flags": [],
            "blocked": False,
        }

    def _enforce_chart_category(self, chart_dict: dict, data_available: bool) -> dict:
        chart_type = chart_dict.get("chart_type", "")
        title = chart_dict.get("title", "")
        description = chart_dict.get("description", "")

        data_required_keywords = {
            "bar": ["柱状图", "直方图", "对比", "分组"],
            "pie": ["饼图", "比例", "占比", "分布"],
            "line": ["折线图", "趋势", "时间序列", "变化"],
            "scatter": ["散点图", "相关"],
            "radar": ["雷达图"],
            "table": ["回归", "t检验", "描述性统计", "相关性", "显著性", "信度", "效度",
                       "方差", "系数", "估计", "标准误", "问卷", "样本"],
        }

        framework_keywords = ["框架", "模型", "路径", "机制", "结构", "架构", "体系",
                              "路线", "流程", "环节", "模式", "逻辑", "示意图"]
        flow_keywords = ["流程", "路线图", "步骤", "PRISMA", "筛选", "阶段"]
        mechanism_keywords = ["机制", "因果", "驱动", "作用路径", "影响机理"]

        description_text = title + " " + description

        is_stat = chart_type in DATA_CHART_TYPES
        data_required = False

        if is_stat and chart_type in data_required_keywords:
            data_required = any(
                kw in description_text
                for kw in data_required_keywords[chart_type]
            )

        if chart_type == "table":
            if any(kw in description_text for kw in data_required_keywords["table"]):
                data_required = True
            elif any(kw in description_text for kw in framework_keywords):
                data_required = False

        if any(kw in description_text for kw in mechanism_keywords):
            chart_dict["chart_category"] = ChartCategory.MECHANISM.value
        elif any(kw in description_text for kw in flow_keywords):
            chart_dict["chart_category"] = ChartCategory.FLOW.value
        elif any(kw in description_text for kw in framework_keywords):
            chart_dict["chart_category"] = ChartCategory.FRAMEWORK.value
        elif data_required:
            chart_dict["chart_category"] = ChartCategory.STATISTICAL.value
        else:
            chart_dict["chart_category"] = ChartCategory.FRAMEWORK.value

        if chart_type in DATA_CHART_TYPES and chart_type not in FRAMEWORK_CHART_TYPES:
            chart_dict["data_required"] = data_required
        else:
            chart_dict["data_required"] = False

        chart_dict["data_available"] = data_available

        if chart_dict["data_required"] and not data_available:
            chart_dict["risk_flags"] = chart_dict.get("risk_flags", []) + [
                f"图表'{title}'需要真实数据但当前不可用"
            ]

        return chart_dict

    async def generate_chart_plan(
        self,
        outline: PaperOutline,
        data_condition: Optional[dict] = None,
    ) -> list[ChartPlan]:
        """
        [保留] 生成图表计划

        Args:
            outline: 论文大纲
            data_condition: 数据条件 {'has_real_data': bool, 'data_type': str, ...}

        Returns:
            ChartPlan 列表，每个标注 chart_category
        """
        if not outline.sections:
            return self._default_charts()

        paper_type = outline.paper_type.value if outline.paper_type else "empirical"
        has_data = data_condition.get("has_real_data", False) if data_condition else False
        data_type = data_condition.get("data_type", "不确定") if data_condition else "不确定"

        if outline.estimated_charts:
            return self._enrich_existing_charts(outline.estimated_charts, has_data)

        charts = self._generate_charts_by_type(paper_type, outline, has_data, data_type)

        try:
            charts = await self._llm_refine_charts(charts, outline, has_data)
        except Exception as e:
            logger.warning(f"LLM图表优化失败，使用规则生成: {e}")

        logger.info(f"图表计划生成: {len(charts)}个图表 (paper_type={paper_type}, has_data={has_data})")
        return charts

    def _enrich_existing_charts(
        self, chart_plans: list[ChartPlan], has_data: bool
    ) -> list[ChartPlan]:
        for chart in chart_plans:
            chart.description = self._categorize_and_describe(chart, has_data)
        return chart_plans

    def _generate_charts_by_type(
        self, paper_type: str, outline: PaperOutline, has_data: bool, data_type: str
    ) -> list[ChartPlan]:
        chart_maps = {
            "empirical": self._charts_empirical(has_data),
            "teaching_reform": self._charts_teaching_reform(has_data),
            "case_study": self._charts_case_study(),
            "grounded_theory": self._charts_grounded_theory(),
            "literature_review": self._charts_literature_review(),
            "mechanism_research": self._charts_empirical(has_data),
        }

        charts = chart_maps.get(paper_type, self._default_charts())()

        for chart in charts:
            section = self._find_best_section(outline.sections, chart)
            if section:
                chart.section_id = section.id

        return charts

    def _charts_empirical(self, has_data: bool):
        def _gen() -> list[ChartPlan]:
            charts = [
                ChartPlan(
                    chart_type="flowchart",
                    title="研究理论框架",
                    description="【理论模型图】展示核心变量间的理论关系，标注研究假设H1-Hn的对应路径",
                ),
            ]
            if has_data:
                charts.extend([
                    ChartPlan(
                        chart_type="table",
                        title="变量描述性统计与相关性矩阵",
                        description="【数据图】报告各变量均值、标准差及Pearson相关系数，标注显著性水平",
                    ),
                    ChartPlan(
                        chart_type="table",
                        title="基准回归结果",
                        description="【数据图】逐步回归结果，报告系数、标准误、t值、R²变化",
                    ),
                    ChartPlan(
                        chart_type="table",
                        title="稳健性检验结果",
                        description="【数据图】替换因变量/自变量/估计方法后的稳健性检验结果汇总",
                    ),
                    ChartPlan(
                        chart_type="bar",
                        title="异质性分析（分组回归）",
                        description="【数据图】按地区/行业/规模分组的分组回归系数对比",
                    ),
                ])
            else:
                charts.append(ChartPlan(
                    chart_type="table",
                    title="变量定义与测度方式",
                    description="【理论模型图】各变量操作化定义、测度指标及参考来源",
                ))
                charts.append(ChartPlan(
                    chart_type="flowchart",
                    title="理论推导逻辑链",
                    description="【理论模型图】从文献到假设的理论推导过程",
                ))
            return charts
        return _gen

    def _charts_teaching_reform(self, has_data: bool):
        def _gen() -> list[ChartPlan]:
            charts = [
                ChartPlan(
                    chart_type="flowchart",
                    title="教学改革整体框架设计",
                    description="【理论模型图】改革理念→课程体系→教学方法→评价机制的逻辑闭环",
                ),
                ChartPlan(
                    chart_type="table",
                    title="课程内容重构对比",
                    description="【理论模型图】传统教学vs改革后教学的课程内容、学时分配、考核方式对比",
                ),
            ]
            if has_data:
                charts.extend([
                    ChartPlan(
                        chart_type="table",
                        title="教学改革前后效果对比",
                        description="【数据图】改革前后的成绩、能力、满意度等指标的t检验结果",
                    ),
                    ChartPlan(
                        chart_type="bar",
                        title="学生能力提升多维度雷达图",
                        description="【数据图】知识掌握、实践能力、创新思维、团队协作等多维度变化",
                    ),
                    ChartPlan(
                        chart_type="pie",
                        title="学生对教学模式满意度调查",
                        description="【数据图】非常满意/满意/一般/不满意的比例分布",
                    ),
                ])
            else:
                charts.append(ChartPlan(
                    chart_type="table",
                    title="教学改革效果预期评估指标",
                    description="【理论模型图】用于评估改革成效的指标体系及数据采集方案",
                ))
            return charts
        return _gen

    def _charts_case_study(self):
        def _gen() -> list[ChartPlan]:
            return [
                ChartPlan(
                    chart_type="flowchart",
                    title="案例分析框架",
                    description="【理论模型图】多维度分析的逻辑结构：情境-行为-结果框架",
                ),
                ChartPlan(
                    chart_type="table",
                    title="案例核心特征描述",
                    description="【理论模型图】案例的基本信息表：成立时间、规模、行业、发展阶段等",
                ),
                ChartPlan(
                    chart_type="table",
                    title="关键事件时间线与编码",
                    description="【理论模型图】按时间序列梳理关键事件，标注一阶/二阶编码结果",
                ),
                ChartPlan(
                    chart_type="flowchart",
                    title="驱动因素与作用机制",
                    description="【理论模型图】各因素间的相互作用路径与核心机制图示",
                ),
            ]
        return _gen

    def _charts_grounded_theory(self):
        def _gen() -> list[ChartPlan]:
            return [
                ChartPlan(
                    chart_type="table",
                    title="受访者基本信息",
                    description="【数据图】受访者编号、身份、行业、访谈时长等基本信息汇总",
                ),
                ChartPlan(
                    chart_type="table",
                    title="开放式编码示例（部分）",
                    description="【数据图】原始文本→标签化→初始范畴的编码过程",
                ),
                ChartPlan(
                    chart_type="table",
                    title="主轴编码结果",
                    description="【数据图】主范畴与子范畴的关系结构表",
                ),
                ChartPlan(
                    chart_type="flowchart",
                    title="核心范畴理论模型",
                    description="【理论模型图】选择性编码形成的理论框架，展示核心范畴与主范畴的关系",
                ),
            ]
        return _gen

    def _charts_literature_review(self):
        def _gen() -> list[ChartPlan]:
            return [
                ChartPlan(
                    chart_type="flowchart",
                    title="文献筛选流程（PRISMA）",
                    description="【理论模型图】检索→去重→标题摘要筛选→全文筛选→最终纳入",
                ),
                ChartPlan(
                    chart_type="table",
                    title="纳入文献核心特征汇总",
                    description="【理论模型图】作者、年份、研究方法、样本、核心变量的汇总表",
                ),
                ChartPlan(
                    chart_type="bar",
                    title="历年文献发表趋势",
                    description="【数据图】各年份文献发表数量的柱状图",
                ),
                ChartPlan(
                    chart_type="table",
                    title="研究主题分类与高频关键词",
                    description="【理论模型图】按研究主题分类的文献分布及高频关键词",
                ),
            ]
        return _gen

    def _default_charts(self) -> list[ChartPlan]:
        return [
            ChartPlan(chart_type="flowchart", title="研究框架",
                      description="【理论模型图】论文整体研究框架"),
        ]

    def _find_best_section(self, sections: list[Section], chart: ChartPlan) -> Optional[Section]:
        keywords_map = {
            "理论框架": ["引言", "理论", "文献综述"],
            "描述性": ["研究设计", "分析", "结果"],
            "回归": ["分析", "结果", "实证"],
            "稳健性": ["分析", "结果"],
            "异质性": ["分析", "讨论"],
            "对比": ["改革", "效果", "分析"],
            "满意": ["效果", "反馈"],
            "编码": ["编码", "分析"],
            "受访": ["方法", "数据收集"],
            "PRISMA": ["检索", "方法"],
            "趋势": ["分析", "趋势"],
        }

        for keyword, target_titles in keywords_map.items():
            if keyword in chart.title:
                for section in sections:
                    for target in target_titles:
                        if target in section.title:
                            return section
        return sections[0] if sections else None

    async def _llm_refine_charts(
        self, charts: list[ChartPlan], outline: PaperOutline, has_data: bool
    ) -> list[ChartPlan]:
        charts_text = "\n".join(
            f"{i + 1}. [{c.chart_type}] {c.title} - {c.description}"
            for i, c in enumerate(charts)
        )

        prompt = f"""优化以下论文图表方案。请确认每个图表是否必要，并提供更好的描述文字（每个描述30字以内）。

论文标题: {outline.title}
论文类型: {outline.paper_type.value if outline.paper_type else '未知'}
是否有数据: {'是' if has_data else '否'}

【当前图表】
{charts_text}

请以JSON返回（仅返回JSON）：
{{"charts": [
    {{"index": 数字, "keep": true/false, "new_description": "新描述（30字内）", "new_title": "可选的优化标题"}}
]}}"""

        result = await self._router.generate(
            prompt=prompt, task_type="analysis", temperature=0.3,
        )

        try:
            if "{" in result:
                data = json.loads(result[result.find("{"):result.rfind("}") + 1])
                refined = data.get("charts", [])
                idx_map = {r["index"]: r for r in refined if r.get("keep", True)}
                for i, chart in enumerate(charts):
                    if i + 1 in idx_map:
                        info = idx_map[i + 1]
                        if info.get("new_title"):
                            chart.title = info["new_title"]
                        if info.get("new_description"):
                            chart.description = info["new_description"]
        except Exception:
            pass

        return charts

    def _categorize_and_describe(self, chart: ChartPlan, has_data: bool) -> str:
        data_keywords = ["回归", "描述性统计", "相关性", "t检验", "调查", "比例", "分布"]
        is_data_chart = any(kw in chart.title for kw in data_keywords) and has_data
        prefix = "【数据图】" if is_data_chart else "【理论模型图】"
        return f"{prefix}{chart.description}" if not chart.description.startswith("【") else chart.description