"""
大纲生成 Agent (V2.0 结构化重构)

根据论文类型生成中文高水平期刊风格的论文大纲。
输入/输出全部使用 core.contracts 中的 Pydantic 模型。
包含5种模板（按适用paper_type标记），严格输出 PaperOutline 模型。
"""

import json
import logging
from typing import Optional

from core.model_router import get_router
from core.models import PaperOutline, Section, ChartPlan
from core.config import PaperType, PAPER_TYPE_LABELS
from core.contracts import OutlineInput, OutlineOutput

logger = logging.getLogger(__name__)

TEMPLATE_PAPER_TYPE_MAP = {
    "empirical": "empirical",
    "teaching_reform": "teaching_reform",
    "case_study": "case_study",
    "grounded_theory": "grounded_theory",
    "literature_review": "literature_review",
    "mechanism_research": "empirical",
}


class TopJournalOutlineAgent:
    """中文高水平期刊风格大纲生成器"""

    MAX_RETRIES = 2

    def __init__(self):
        self._router = get_router()
        self._templates = {
            "empirical": self._template_empirical,
            "teaching_reform": self._template_teaching_reform,
            "case_study": self._template_case_study,
            "grounded_theory": self._template_grounded_theory,
            "literature_review": self._template_literature_review,
            "mechanism_research": self._template_empirical,
        }

    async def execute(self, input_data: OutlineInput) -> OutlineOutput:
        try:
            paper_type = input_data.paper_type or "empirical"
            research_topic = input_data.research_topic or ""
            keywords = input_data.keywords or input_data.intent_result.get("keywords", [])
            subjects = input_data.subjects or input_data.intent_result.get("subjects", [])
            intent = input_data.intent_result or {}
            constraints = input_data.constraints

            for attempt in range(self.MAX_RETRIES):
                try:
                    outline = await self.generate_outline(
                        intent=intent,
                        paper_type=paper_type,
                        constraints=constraints,
                        keywords=keywords,
                        subjects=subjects,
                    )
                    break
                except Exception as e:
                    logger.warning(f"大纲生成第{attempt + 1}次尝试失败: {e}")
                    if attempt == self.MAX_RETRIES - 1:
                        outline = self._fallback_outline(research_topic, paper_type)

            template_source = TEMPLATE_PAPER_TYPE_MAP.get(paper_type, "unknown")

            sections_data = []
            for sec in outline.sections:
                sections_data.append({
                    "id": sec.id,
                    "title": sec.title,
                    "level": sec.level,
                    "summary": sec.summary,
                    "estimated_words": sec.estimated_words,
                    "subsections": [
                        {"id": s.id, "title": s.title, "level": s.level,
                         "summary": s.summary, "estimated_words": s.estimated_words}
                        for s in sec.subsections
                    ],
                })

            output = OutlineOutput(
                agent_name="Outline",
                status="success",
                confidence=0.8,
                evidence_ids=[],
                risk_flags=outline.risks,
                next_action="literature_search",
                result=sections_data,
                outline=sections_data,
                section_count=outline.section_count,
                total_estimated_words=outline.total_words,
                template_source=template_source,
                innovation_points=outline.innovation_points,
            )

            if not self.validate_output(output):
                output.status = "partial"
                output.warnings.append("大纲检查未通过，已标记为partial")

            return output
        except Exception as e:
            logger.error(f"大纲生成失败: {e}")
            return OutlineOutput(
                agent_name="Outline",
                status="failed",
                errors=[str(e)],
                next_action="retry",
                outline=[],
            )

    def validate_output(self, output: OutlineOutput) -> bool:
        sections = output.outline
        if not sections:
            return False
        if len(sections) < 3:
            return False
        for sec in sections:
            if not sec.get("title"):
                return False
        return True

    async def generate_outline(
        self,
        intent: dict,
        paper_type: str,
        constraints: Optional[dict] = None,
        keywords: Optional[list[str]] = None,
        subjects: Optional[list[str]] = None,
    ) -> PaperOutline:
        """
        [保留] 根据意图和论文类型生成大纲

        Args:
            intent: 意图解析字典
            paper_type: 论文类型
            constraints: 约束条件
            keywords: 关键词列表
            subjects: 研究对象列表

        Returns:
            PaperOutline 完整大纲
        """
        topic = intent.get("topic", "未命名研究")
        kw = keywords or intent.get("keywords", [])
        sj = subjects or intent.get("subjects", [])
        journal_level = intent.get("target_journal_level", "无明确目标")

        title = self._generate_title(topic, kw, paper_type)

        template_func = self._templates.get(paper_type, self._template_empirical)
        sections = template_func(topic, kw, sj)

        charts = self._generate_chart_list(paper_type, topic)
        data_sources = self._generate_data_sources(paper_type, intent)
        risks = self._generate_risks(paper_type, intent)
        innovations = self._generate_innovations(topic, sj, paper_type)

        try:
            await self._llm_enrich(title, sections, intent)
        except Exception as e:
            logger.warning(f"LLM大纲润色失败，使用模板原版: {e}")

        outline = PaperOutline(
            title=title,
            paper_type=PaperType(paper_type) if paper_type in PaperType._value2member_map_ else PaperType.EMPIRICAL,
            recommended_reason=f"根据'数据条件={intent.get('data_condition', {}).get('has_real_data', False)}、研究主题={topic}'，推荐{PAPER_TYPE_LABELS.get(paper_type, paper_type)}",
            sections=sections,
            estimated_charts=charts,
            estimated_data_sources=data_sources,
            risks=risks,
            innovation_points=innovations,
        )

        logger.info(
            f"大纲生成完成: {title[:30]}... "
            f"({outline.section_count}节, {outline.total_words}字)"
        )
        return outline

    def _fallback_outline(self, research_topic: str, paper_type: str) -> PaperOutline:
        topic = research_topic or "未命名研究"
        kw: list[str] = []
        sj: list[str] = []
        template_func = self._templates.get(paper_type, self._template_empirical)
        sections = template_func(topic, kw, sj)
        return PaperOutline(
            title=topic,
            paper_type=PaperType(paper_type) if paper_type in PaperType._value2member_map_ else PaperType.EMPIRICAL,
            sections=sections,
            risks=["大纲生成回退，使用基础模板"],
            innovation_points=[],
        )

    def _generate_title(self, topic: str, keywords: list[str], paper_type: str) -> str:
        type_prefix = {
            "empirical": "的实证研究",
            "teaching_reform": "的教学改革实践与探索",
            "case_study": "——基于" + (keywords[1] if len(keywords) > 1 else "某案例") + "的分析",
            "grounded_theory": "的影响因素研究——基于扎根理论的质性分析",
            "literature_review": "研究进展与展望",
            "mechanism_research": "的机制分析与路径研究",
        }
        suffix = type_prefix.get(paper_type, "研究")
        return topic.rstrip("研究。，；,;") + suffix

    async def _llm_enrich(self, title: str, sections: list[Section], intent: dict) -> None:
        sections_text = "\n".join(
            f"{'#' * s.level} {s.title} ({s.estimated_words}字)" for s in sections
        )

        prompt = f"""请为以下论文大纲的每个章节生成一段简短的内容概要（50字以内/章）。

论文标题: {title}
研究主题: {intent.get('topic', '')}
关键词: {', '.join(intent.get('keywords', []))}

【当前大纲】
{sections_text}

请以JSON格式返回（仅返回JSON）：
{{"section_summaries": {{"章节标题": "内容概要", ...}}}}"""

        try:
            result = await self._router.generate(
                prompt=prompt,
                task_type="analysis",
                system_prompt="你是中文核心期刊编辑，擅长凝练章节摘要。",
                temperature=0.4,
            )
            if "{" in result:
                data = json.loads(result[result.find("{"):result.rfind("}") + 1])
                summaries = data.get("section_summaries", {})
                for section in sections:
                    if section.title in summaries:
                        section.summary = summaries[section.title]
                    for sub in section.subsections:
                        if sub.title in summaries:
                            sub.summary = summaries[sub.title]
        except Exception:
            pass

    # ==================== 5种论文模板（已标记适用paper_type） ====================

    def _template_empirical(self, topic: str, keywords: list[str], subjects: list[str]) -> list[Section]:
        """实证研究模板 —— 适用 paper_type: empirical"""
        return [
            Section(title="引言", level=1, estimated_words=800,
                    summary="阐述研究背景、问题提出、研究目的及创新点"),
            Section(title="文献综述与研究假设", level=1, estimated_words=2000,
                    summary="梳理国内外相关研究，构建理论框架，提出研究假设",
                    subsections=[
                        Section(title="理论基础与概念界定", level=2, estimated_words=700),
                        Section(title="国内外研究现状", level=2, estimated_words=700),
                        Section(title="研究假设提出", level=2, estimated_words=600),
                    ]),
            Section(title="研究设计", level=1, estimated_words=1500,
                    summary="说明样本选择、变量测量、模型构建及数据收集过程",
                    subsections=[
                        Section(title="样本选择与数据来源", level=2, estimated_words=500),
                        Section(title="变量测量与问卷设计", level=2, estimated_words=500),
                        Section(title="计量模型构建", level=2, estimated_words=500),
                    ]),
            Section(title="实证分析与结果", level=1, estimated_words=2000,
                    summary="呈现描述性统计、相关性分析、回归结果及稳健性检验",
                    subsections=[
                        Section(title="描述性统计与相关性分析", level=2, estimated_words=500),
                        Section(title="基准回归分析", level=2, estimated_words=600),
                        Section(title="稳健性检验与内生性处理", level=2, estimated_words=500),
                        Section(title="异质性分析", level=2, estimated_words=400),
                    ]),
            Section(title="结论与讨论", level=1, estimated_words=1500,
                    summary="总结研究发现，讨论理论贡献与实践启示，指出研究局限",
                    subsections=[
                        Section(title="研究结论", level=2, estimated_words=500),
                        Section(title="理论贡献与实践启示", level=2, estimated_words=500),
                        Section(title="研究局限与未来方向", level=2, estimated_words=500),
                    ]),
        ]

    def _template_teaching_reform(self, topic: str, keywords: list[str], subjects: list[str]) -> list[Section]:
        """教学改革实践模板 —— 适用 paper_type: teaching_reform"""
        return [
            Section(title="引言", level=1, estimated_words=600,
                    summary="阐述教学改革的时代背景、现实需求与目标"),
            Section(title="教学现状与问题分析", level=1, estimated_words=1500,
                    summary="系统分析当前教学存在的痛点与不足",
                    subsections=[
                        Section(title="传统教学模式回顾", level=2, estimated_words=500),
                        Section(title="现存问题与归因分析", level=2, estimated_words=500),
                        Section(title="改革必要性与可行性", level=2, estimated_words=500),
                    ]),
            Section(title="教学改革方案设计", level=1, estimated_words=2500,
                    summary="详细阐述改革理念、框架构建与实施路径",
                    subsections=[
                        Section(title="改革理念与理论依据", level=2, estimated_words=600),
                        Section(title="课程体系与教学内容重构", level=2, estimated_words=700),
                        Section(title="教学方法与评价机制创新", level=2, estimated_words=600),
                        Section(title="实施计划与保障措施", level=2, estimated_words=600),
                    ]),
            Section(title="改革实施与效果评估", level=1, estimated_words=2000,
                    summary="展示改革实践过程，用数据/案例评估效果",
                    subsections=[
                        Section(title="实施过程与阶段性成果", level=2, estimated_words=700),
                        Section(title="教学效果定量/定性评估", level=2, estimated_words=700),
                        Section(title="学生反馈与同行评价", level=2, estimated_words=600),
                    ]),
            Section(title="结论与展望", level=1, estimated_words=800,
                    summary="总结改革成效，提炼可推广经验，分析不足与展望"),
        ]

    def _template_case_study(self, topic: str, keywords: list[str], subjects: list[str]) -> list[Section]:
        """案例研究模板 —— 适用 paper_type: case_study"""
        case_name = subjects[0] if subjects else "某案例"
        return [
            Section(title="引言", level=1, estimated_words=600,
                    summary="引出案例，说明选择该案例的原因与意义"),
            Section(title="案例背景与研究方法", level=1, estimated_words=1200,
                    summary="介绍案例基本情况与研究设计",
                    subsections=[
                        Section(title=f"{case_name}的概况与发展历程", level=2, estimated_words=600),
                        Section(title="研究方法与数据收集", level=2, estimated_words=600),
                    ]),
            Section(title="案例分析", level=1, estimated_words=3000,
                    summary="多维度深入剖析案例，构建分析框架",
                    subsections=[
                        Section(title="分析框架构建", level=2, estimated_words=600),
                        Section(title="核心问题与关键事件", level=2, estimated_words=800),
                        Section(title="驱动因素与作用机制", level=2, estimated_words=800),
                        Section(title="纵向演变与横向比较", level=2, estimated_words=800),
                    ]),
            Section(title="案例发现与理论对话", level=1, estimated_words=1500,
                    summary="提炼研究发现，与现有理论对话",
                    subsections=[
                        Section(title="主要发现与命题提炼", level=2, estimated_words=800),
                        Section(title="与已有理论的对话", level=2, estimated_words=700),
                    ]),
            Section(title="结论与启示", level=1, estimated_words=800,
                    summary="总结研究贡献，提出实践启示与推广条件"),
        ]

    def _template_grounded_theory(self, topic: str, keywords: list[str], subjects: list[str]) -> list[Section]:
        """质性扎根理论模板 —— 适用 paper_type: grounded_theory"""
        return [
            Section(title="引言", level=1, estimated_words=600,
                    summary="阐述研究背景、研究缺口与扎根理论的适切性"),
            Section(title="研究方法与设计", level=1, estimated_words=1500,
                    summary="系统说明研究方法论、样本选择与数据收集过程",
                    subsections=[
                        Section(title="扎根理论方法论的适切性", level=2, estimated_words=500),
                        Section(title="理论抽样与样本选择", level=2, estimated_words=500),
                        Section(title="数据收集方法与过程", level=2, estimated_words=500),
                    ]),
            Section(title="数据编码与分析", level=1, estimated_words=3000,
                    summary="完整呈现三级编码过程：开放式、主轴、选择性编码",
                    subsections=[
                        Section(title="开放式编码：初始范畴提取", level=2, estimated_words=1000),
                        Section(title="主轴编码：主范畴提炼与关系构建", level=2, estimated_words=1000),
                        Section(title="选择性编码：核心范畴与理论模型", level=2, estimated_words=1000),
                    ]),
            Section(title="理论模型阐释与饱和度检验", level=1, estimated_words=1500,
                    summary="阐释构建的理论模型，验证理论饱和度",
                    subsections=[
                        Section(title="理论模型阐释", level=2, estimated_words=800),
                        Section(title="理论饱和度检验", level=2, estimated_words=700),
                    ]),
            Section(title="结论与讨论", level=1, estimated_words=1000,
                    summary="总结理论贡献，与已有理论对话，展望未来方向"),
        ]

    def _template_literature_review(self, topic: str, keywords: list[str], subjects: list[str]) -> list[Section]:
        """文献综述模板 —— 适用 paper_type: literature_review"""
        return [
            Section(title="引言", level=1, estimated_words=500,
                    summary="阐述研究领域的重要性、综述范围与方法"),
            Section(title="文献检索策略与方法", level=1, estimated_words=800,
                    summary="说明数据库选择、检索词组合、纳入排除标准",
                    subsections=[
                        Section(title="数据库与检索策略", level=2, estimated_words=400),
                        Section(title="文献筛选标准与流程", level=2, estimated_words=400),
                    ]),
            Section(title="文献分析", level=1, estimated_words=3500,
                    summary="分主题梳理核心文献，呈现研究脉络",
                    subsections=[
                        Section(title="概念演进与理论发展", level=2, estimated_words=900),
                        Section(title="主要研究议题与代表性成果", level=2, estimated_words=900),
                        Section(title="研究方法与数据来源的变迁", level=2, estimated_words=900),
                        Section(title="研究结论的系统归纳", level=2, estimated_words=800),
                    ]),
            Section(title="研究现状述评与趋势分析", level=1, estimated_words=1500,
                    summary="评述现有研究的成就与不足，揭示前沿趋势",
                    subsections=[
                        Section(title="研究贡献与主要成就", level=2, estimated_words=500),
                        Section(title="研究空白与争议问题", level=2, estimated_words=500),
                        Section(title="前沿动态与发展趋势", level=2, estimated_words=500),
                    ]),
            Section(title="研究展望", level=1, estimated_words=800,
                    summary="提出未来研究方向和可行的研究路径"),
        ]

    # ==================== 辅助方法 ====================

    def _generate_chart_list(self, paper_type: str, topic: str) -> list[ChartPlan]:
        chart_maps = {
            "empirical": [
                ChartPlan(chart_type="table", title="描述性统计与相关性矩阵",
                          description="展示各变量的均值、标准差及Pearson相关系数"),
                ChartPlan(chart_type="table", title="基准回归结果",
                          description="展示基准模型的多步回归结果"),
                ChartPlan(chart_type="table", title="稳健性检验结果",
                          description="替换变量/方法后的稳健性检验"),
                ChartPlan(chart_type="bar", title="异质性分析图示",
                          description="分组回归结果的可视化展示"),
                ChartPlan(chart_type="flowchart", title="研究理论框架",
                          description="变量间关系的理论模型路径图"),
            ],
            "teaching_reform": [
                ChartPlan(chart_type="table", title="教学改革前后效果对比",
                          description="成绩/满意度等指标的前后测对比"),
                ChartPlan(chart_type="flowchart", title="教学改革整体框架",
                          description="改革理念-课程-方法-评价的闭环体系"),
                ChartPlan(chart_type="bar", title="学生学习效果多维度评估",
                          description="知识、能力、素养三维度的变化"),
                ChartPlan(chart_type="pie", title="学生满意度调查",
                          description="学生对教学改革的满意度分布"),
            ],
            "case_study": [
                ChartPlan(chart_type="flowchart", title="案例分析框架",
                          description="多维度分析框架的逻辑结构"),
                ChartPlan(chart_type="table", title="关键事件时间线",
                          description="案例发展过程中关键事件的时序表"),
                ChartPlan(chart_type="flowchart", title="驱动因素作用机制",
                          description="各因素间相互作用的机制图"),
            ],
            "grounded_theory": [
                ChartPlan(chart_type="table", title="开放式编码示例",
                          description="原始资料→初始范畴的编码过程示例"),
                ChartPlan(chart_type="table", title="主轴编码结果",
                          description="主范畴及其与子范畴的关系"),
                ChartPlan(chart_type="flowchart", title="理论模型",
                          description="选择性编码构建的核心理论框架"),
            ],
            "literature_review": [
                ChartPlan(chart_type="flowchart", title="文献筛选流程（PRISMA）",
                          description="检索→去重→筛选→纳入的完整流程"),
                ChartPlan(chart_type="table", title="核心文献特征汇总",
                          description="纳入文献的年份、主题、方法分布"),
                ChartPlan(chart_type="bar", title="研究主题分布趋势",
                          description="各研究主题的时间序列演变"),
            ],
        }

        default_charts = [
            ChartPlan(chart_type="flowchart", title="研究框架",
                      description="论文整体研究框架的逻辑结构"),
        ]
        return chart_maps.get(paper_type, default_charts)

    def _generate_data_sources(self, paper_type: str, intent: dict) -> list[str]:
        data_condition = intent.get("data_condition", {})
        data_type = data_condition.get("data_type", "不确定")

        source_maps = {
            "empirical": [
                f"调查问卷数据（{data_type}）",
                "统计年鉴/公开数据库（如CGSS、CFPS等）",
                "上市公司年报数据（如CSMAR数据库）",
            ],
            "teaching_reform": [
                "学生考试成绩与过程性评价数据",
                "问卷调查（教学满意度/学习效果）",
                "访谈记录（教师/学生/企业）",
                "课程档案与教学文件",
            ],
            "case_study": [
                "企业内部档案与公开资料",
                "半结构化访谈记录",
                "问卷调查数据",
                "媒体报道与行业报告",
            ],
            "grounded_theory": [
                "深度访谈录音与转录文本",
                "焦点小组讨论记录",
                "田野观察笔记与备忘录",
                "二手文本资料（政策文件、报告等）",
            ],
            "literature_review": [
                "CNKI中国知网全文数据库",
                "万方数据知识服务平台",
                "Web of Science核心合集",
                "Google Scholar学术搜索",
            ],
        }

        return source_maps.get(paper_type, ["待确定的数据来源"])

    def _generate_risks(self, paper_type: str, intent: dict) -> list[str]:
        risks = []
        data_condition = intent.get("data_condition", {})

        if not data_condition.get("has_real_data", False):
            risks.append("缺少一手数据，可能导致深度不足，建议后续补充实证材料")

        if paper_type == "empirical":
            risks.append("实证分析要求样本量足够且数据质量可靠，小样本可能导致结果不稳定")
            risks.append("内生性问题需要可靠的识别策略（工具变量、DID、RDD等）")
        elif paper_type == "case_study":
            risks.append("单案例研究的外部有效性有限，需谨慎推广结论")
            risks.append("需注意避免'光环效应'导致的归因偏差")
        elif paper_type == "grounded_theory":
            risks.append("编码过程需要多轮迭代和同行检验，单人编码信度有限")
        elif paper_type == "literature_review":
            risks.append("文献综述类论文的发表难度因期刊而异，需要独特的分析框架")
            risks.append("需及时跟踪最新文献，避免遗漏重要成果")

        return risks

    def _generate_innovations(self, topic: str, subjects: list[str], paper_type: str) -> list[str]:
        subject_str = "、".join(subjects) if subjects else topic

        innovation_maps = {
            "empirical": [
                f"构建了{subject_str}影响因素的整合分析框架，突破单一变量研究的局限",
                f"采用多种实证方法相互验证，增强研究结论的可靠性",
                "揭示了影响机制的中介/调节路径，深化了对因果关系的理解",
            ],
            "teaching_reform": [
                f"构建了{subject_str}的'理念-课程-方法-评价'四位一体改革方案",
                "通过前后测对比和质性分析，多维度评估改革成效",
                "为同类型课程教学改革提供可复制、可推广的实践范式",
            ],
            "case_study": [
                f"以{subject_str}为深度案例，揭示了中国情境下的独特机制",
                "通过时序分析呈现了动态演化过程，而非传统静态归因",
                "构建了情境化的中层理论，与西方经典理论形成对话",
            ],
            "grounded_theory": [
                f"基于扎根理论方法，从{subject_str}的一手资料中自下而上构建理论",
                "发现了传统定量研究未能揭示的新范畴和新关系",
                "为后续开展大规模实证检验提供了理论框架和测度基础",
            ],
            "literature_review": [
                f"对{subject_str}领域的文献进行了多维度系统梳理与知识图谱构建",
                "提炼了新颖的分类框架，超越传统按时间或主题的文献组织方式",
                "系统识别了研究热点、前沿趋势和关键研究缺口",
            ],
        }

        return innovation_maps.get(paper_type, [f"针对{topic}的创新性研究成果"])