"""
数据路径判断与处理 Agent (V2.0 结构化重构)

评估研究者的数据条件，生成数据采集方案与可行性报告。
输入/输出全部使用 core.contracts 中的 Pydantic 模型。
严格规则：没有真实数据时，禁止生成"基于XXX份问卷"的论文，自动切换研究类型。

新增 async generate_feasibility_report() 方法，
从 domain/research_feasibility.py 导入 ResearchFeasibilityReport。
"""

import json
import logging
from typing import Optional

from pydantic import BaseModel, Field

from core.model_router import get_router
from core.models import PaperOutline, WizardAnswer
from core.contracts import DataAssessmentInput, DataAssessmentOutput
from domain.research_feasibility import ResearchFeasibilityReport
from core.evidence_store import EvidenceStore, EvidenceType

logger = logging.getLogger(__name__)


class DataAssessment(BaseModel):
    """数据条件评估结果（内部使用）"""
    has_real_data: bool = Field(..., description="是否有真实数据")
    data_type: str = Field(default="不确定", description="数据类型")
    data_quality: str = Field(default="未知", description="数据质量评估")
    recommended_path: str = Field(default="", description="推荐的数据路径")
    recommended_paper_type_switch: Optional[str] = Field(default=None, description="是否需要切换论文类型")
    warnings: list[str] = Field(default_factory=list, description="警告信息")
    data_collection_plan: list[str] = Field(default_factory=list, description="数据采集建议")


class DataAgent:
    """数据条件评估与方案生成 Agent"""

    MAX_RETRIES = 2

    def __init__(self):
        self._router = get_router()

    async def execute(self, input_data: DataAssessmentInput) -> DataAssessmentOutput:
        try:
            paper_type = input_data.paper_type
            data_description = input_data.data_description
            has_data = input_data.has_data

            wizard_answers = input_data.context.get("wizard_answers", [])
            intent = input_data.context.get("intent", {})

            for attempt in range(self.MAX_RETRIES):
                try:
                    assessment = await self.assess_data_condition(wizard_answers)
                    break
                except Exception as e:
                    logger.warning(f"数据评估第{attempt + 1}次尝试失败: {e}")
                    if attempt == self.MAX_RETRIES - 1:
                        assessment = self._no_data_assessment()

            feasibility = await self.generate_feasibility_report(
                wizard_answers=wizard_answers,
                intent=intent,
            )

            forbidden_claims = feasibility.forbidden_claims

            output = DataAssessmentOutput(
                agent_name="DataAssessment",
                status="success",
                confidence=0.7,
                evidence_ids=[],
                risk_flags=assessment.warnings,
                next_action="chart_planning",
                result={
                    "has_real_data": assessment.has_real_data,
                    "data_type": assessment.data_type,
                    "data_quality": assessment.data_quality,
                    "feasibility": {
                        "can_do_empirical": feasibility.can_do_empirical,
                        "can_do_case_study": feasibility.can_do_case_study,
                        "can_do_teaching_reform": feasibility.can_do_teaching_reform,
                        "can_do_grounded_theory": feasibility.can_do_grounded_theory,
                        "can_do_literature_review": feasibility.can_do_literature_review,
                        "risk_level": feasibility.risk_level,
                        "recommended_path": feasibility.recommended_path,
                    },
                },
                can_do_empirical=feasibility.can_do_empirical,
                can_do_case_study=feasibility.can_do_case_study,
                can_do_teaching_reform=feasibility.can_do_teaching_reform,
                can_do_grounded_theory=feasibility.can_do_grounded_theory,
                can_do_literature_review=feasibility.can_do_literature_review,
                data_quality=assessment.data_quality,
                recommended_path=feasibility.recommended_path or assessment.recommended_path,
                forbidden_claims=forbidden_claims,
                risk_level=feasibility.risk_level,
                feasibility_report=feasibility.model_dump(),
            )

            if not self.validate_output(output):
                output.status = "partial"
                output.warnings.append("输出字段不完整，已标记为partial")

            return output
        except Exception as e:
            logger.error(f"数据评估失败: {e}")
            fr = ResearchFeasibilityReport.no_data_default(project_id=input_data.project_id)
            return DataAssessmentOutput(
                agent_name="DataAssessment",
                status="failed",
                errors=[str(e)],
                next_action="retry",
                can_do_empirical=False,
                can_do_case_study=False,
                can_do_teaching_reform=fr.can_do_teaching_reform,
                can_do_grounded_theory=False,
                can_do_literature_review=True,
                forbidden_claims=fr.forbidden_claims,
                risk_level=fr.risk_level,
                feasibility_report=fr.model_dump(),
            )

    def validate_output(self, output: DataAssessmentOutput) -> bool:
        if not output.recommended_path:
            return False
        return True

    async def generate_feasibility_report(
        self,
        wizard_answers: list = None,
        intent: dict = None,
    ) -> ResearchFeasibilityReport:
        """
        生成研究可行性评估报告

        根据用户向导回答和意图数据，评估可支持的论文类型，
        列出禁止声称的内容，防止虚构数据和不当声明。

        Args:
            wizard_answers: WizardAnswer 对象列表
            intent: 意图解析结果字典

        Returns:
            ResearchFeasibilityReport
        """
        if wizard_answers is None:
            wizard_answers = []
        if intent is None:
            intent = {}

        project_id = intent.get("project_id", "")

        all_text = " ".join(
            (getattr(a, "answer", "") or "") + " " + (getattr(a, "user_comment", "") or "")
            for a in wizard_answers
        ) if wizard_answers else ""

        data_condition = intent.get("data_condition", {})
        if isinstance(data_condition, str):
            data_condition = {"data_type": data_condition}
        data_type = data_condition.get("data_type", "") or ""

        has_questionnaire = any(kw in all_text or kw in data_type
                                for kw in ["问卷", "量表", "调查问卷"])
        has_interview = any(kw in all_text or kw in data_type
                            for kw in ["访谈", "采访", "座谈", "焦点小组"])
        has_platform_data = any(kw in all_text or kw in data_type
                                for kw in ["平台日志", "系统日志", "后台数据", "数据库"])
        has_public_data = any(kw in all_text or kw in data_type
                              for kw in ["公开数据", "年鉴", "统计公报", "二手数据",
                                         "上市公司", "CGSS", "CFPS", "CSMAR"])

        has_case_material = any(kw in all_text
                                for kw in ["案例", "个案", "企业案例", "项目案例", "实践案例"])

        has_text_material = has_interview or any(kw in all_text
                                                  for kw in ["文本", "档案", "文件", "政策文本",
                                                             "转录", "记录", "备忘录"])

        has_any_real_data = has_questionnaire or has_interview or has_platform_data or has_public_data

        if not has_any_real_data:
            return ResearchFeasibilityReport.no_data_default(project_id=project_id)

        can_do_empirical = has_questionnaire or has_public_data or has_platform_data
        can_do_case_study = has_case_material or has_interview
        can_do_teaching_reform = True
        can_do_grounded_theory = has_interview or has_text_material
        can_do_literature_review = True

        allowed_types: list[str] = ["literature_review"]
        if can_do_teaching_reform:
            allowed_types.append("teaching_reform")
        if can_do_empirical:
            allowed_types.append("empirical")
        if can_do_case_study:
            allowed_types.append("case_study")
        if can_do_grounded_theory:
            allowed_types.append("grounded_theory")

        forbidden_claims: list[str] = []

        if not has_questionnaire:
            forbidden_claims.append("不能写样本数量")
            forbidden_claims.append("不能写问卷回收率")
            forbidden_claims.append("不能写基于XXX份问卷")
        if not has_any_real_data:
            forbidden_claims.append("不能写显著性检验结果")
            forbidden_claims.append("不能虚构访谈对象")
            forbidden_claims.append("不能伪造统计数据")
            forbidden_claims.append("不能编造实验数据")

        if can_do_empirical:
            recommended = "实证研究"
            risk_level = "low"
        elif can_do_case_study:
            recommended = "案例研究"
            risk_level = "low"
        elif can_do_grounded_theory:
            recommended = "扎根理论"
            risk_level = "low"
        elif can_do_teaching_reform:
            recommended = "教学改革（理论型）"
            risk_level = "medium"
        else:
            recommended = "文献综述"
            risk_level = "low"

        data_summary_parts = []
        if has_questionnaire:
            data_summary_parts.append("问卷数据")
        if has_interview:
            data_summary_parts.append("访谈/文本数据")
        if has_platform_data:
            data_summary_parts.append("平台日志数据")
        if has_public_data:
            data_summary_parts.append("公开/二手数据")
        if has_case_material:
            data_summary_parts.append("案例材料")

        reason = f"用户具备以下数据条件：{'、'.join(data_summary_parts) if data_summary_parts else '有限数据'}。" \
                 f"推荐路径：{recommended}。"

        return ResearchFeasibilityReport(
            project_id=project_id,
            can_do_empirical=can_do_empirical,
            can_do_case_study=can_do_case_study,
            can_do_teaching_reform=can_do_teaching_reform,
            can_do_grounded_theory=can_do_grounded_theory,
            can_do_literature_review=can_do_literature_review,
            reason=reason,
            allowed_paper_types=allowed_types,
            forbidden_claims=forbidden_claims,
            recommended_path=recommended,
            data_condition_summary="、".join(data_summary_parts) if data_summary_parts else "有限数据",
            risk_level=risk_level,
        )

    def generate_feasibility_report_sync(
        self,
        wizard_answers: list = None,
        intent: dict = None,
    ) -> ResearchFeasibilityReport:
        """
        同步版本的可行性报告生成（供其他Agent同步调用）

        Args:
            wizard_answers: WizardAnswer 对象列表
            intent: 意图解析结果字典

        Returns:
            ResearchFeasibilityReport
        """
        if wizard_answers is None:
            wizard_answers = []
        if intent is None:
            intent = {}

        project_id = intent.get("project_id", "")

        all_text = " ".join(
            (getattr(a, "answer", "") or "") + " " + (getattr(a, "user_comment", "") or "")
            for a in wizard_answers
        ) if wizard_answers else ""

        data_condition = intent.get("data_condition", {})
        data_type = data_condition.get("data_type", "") or ""

        has_questionnaire = any(kw in all_text or kw in data_type
                                for kw in ["问卷", "量表", "调查问卷"])
        has_interview = any(kw in all_text or kw in data_type
                            for kw in ["访谈", "采访", "座谈", "焦点小组"])
        has_platform_data = any(kw in all_text or kw in data_type
                                for kw in ["平台日志", "系统日志", "后台数据", "数据库"])
        has_public_data = any(kw in all_text or kw in data_type
                              for kw in ["公开数据", "年鉴", "统计公报", "二手数据",
                                         "上市公司", "CGSS", "CFPS", "CSMAR"])

        has_case_material = any(kw in all_text
                                for kw in ["案例", "个案", "企业案例", "项目案例", "实践案例"])

        has_text_material = has_interview or any(kw in all_text
                                                  for kw in ["文本", "档案", "文件", "政策文本"])

        has_any_real_data = has_questionnaire or has_interview or has_platform_data or has_public_data

        if not has_any_real_data:
            return ResearchFeasibilityReport.no_data_default(project_id=project_id)

        can_do_empirical = has_questionnaire or has_public_data or has_platform_data
        can_do_case_study = has_case_material or has_interview
        can_do_teaching_reform = True
        can_do_grounded_theory = has_interview or has_text_material
        can_do_literature_review = True

        allowed_types: list[str] = ["literature_review"]
        if can_do_teaching_reform:
            allowed_types.append("teaching_reform")
        if can_do_empirical:
            allowed_types.append("empirical")
        if can_do_case_study:
            allowed_types.append("case_study")
        if can_do_grounded_theory:
            allowed_types.append("grounded_theory")

        forbidden_claims: list[str] = []
        if not has_questionnaire:
            forbidden_claims.append("不能写样本数量")
            forbidden_claims.append("不能写问卷回收率")
            forbidden_claims.append("不能写基于XXX份问卷")
        if not has_any_real_data:
            forbidden_claims.append("不能写显著性检验结果")
            forbidden_claims.append("不能虚构访谈对象")
            forbidden_claims.append("不能伪造统计数据")

        if can_do_empirical:
            recommended = "实证研究"
            risk_level = "low"
        elif can_do_case_study:
            recommended = "案例研究"
            risk_level = "low"
        elif can_do_grounded_theory:
            recommended = "扎根理论"
            risk_level = "low"
        elif can_do_teaching_reform:
            recommended = "教学改革（理论型）"
            risk_level = "medium"
        else:
            recommended = "文献综述"
            risk_level = "low"

        data_summary_parts = []
        if has_questionnaire:
            data_summary_parts.append("问卷数据")
        if has_interview:
            data_summary_parts.append("访谈/文本数据")
        if has_platform_data:
            data_summary_parts.append("平台日志数据")
        if has_public_data:
            data_summary_parts.append("公开/二手数据")
        if has_case_material:
            data_summary_parts.append("案例材料")

        reason = f"用户具备以下数据条件：{'、'.join(data_summary_parts) if data_summary_parts else '有限数据'}。"

        return ResearchFeasibilityReport(
            project_id=project_id,
            can_do_empirical=can_do_empirical,
            can_do_case_study=can_do_case_study,
            can_do_teaching_reform=can_do_teaching_reform,
            can_do_grounded_theory=can_do_grounded_theory,
            can_do_literature_review=can_do_literature_review,
            reason=reason,
            allowed_paper_types=allowed_types,
            forbidden_claims=forbidden_claims,
            recommended_path=recommended,
            data_condition_summary="、".join(data_summary_parts) if data_summary_parts else "有限数据",
            risk_level=risk_level,
        )

    async def assess_data_condition(self, wizard_answers: list) -> DataAssessment:
        """
        [保留] 评估研究者的数据条件

        Args:
            wizard_answers: WizardAnswer 回答列表

        Returns:
            DataAssessment 评估结果
        """
        answers_text = self._format_data_answers(wizard_answers)
        data_related = self._extract_data_answers(wizard_answers)

        if not data_related:
            return self._no_data_assessment()

        has_data = self._check_has_data(data_related)
        data_type = self._infer_data_type(data_related)

        try:
            assessment = await self._llm_assess(answers_text)
        except Exception as e:
            logger.warning(f"LLM评估失败，使用规则引擎: {e}")
            assessment = self._rule_assess(has_data, data_type, data_related)

        return assessment

    async def _llm_assess(self, answers_text: str) -> DataAssessment:
        prompt = f"""你是一位研究方法论专家。请评估以下研究者的数据条件。

【研究者描述】
{answers_text}

请以JSON格式返回（仅返回JSON）：
{{
    "has_real_data": true/false,
    "data_type": "调查问卷/实验数据/二手数据/文本资料/无数据/不确定",
    "data_quality": "高质量/中等/低质量/不确定",
    "recommended_path": "推荐的数据使用路径（50字内）",
    "recommended_paper_type_switch": null 或 "建议切换的论文类型",
    "warnings": ["警告1", "警告2"],
    "data_collection_plan": ["建议1", "建议2"]
}}

关键规则：
- 如果用户明确说"没有数据"，has_real_data必须为false
- 如果用户说"可以用公开数据"，has_real_data为true但data_quality可能较低
- 如果has_real_data为false，recommended_paper_type_switch应为"literature_review"或"teaching_reform"（理论型）"""

        result = await self._router.generate(
            prompt=prompt,
            task_type="analysis",
            system_prompt="你是严谨的研究方法专家，对数据条件的评估必须实事求是。",
            temperature=0.2,
        )

        try:
            data = json.loads(result[result.find("{"):result.rfind("}") + 1])
            return DataAssessment(
                has_real_data=data.get("has_real_data", False),
                data_type=data.get("data_type", "不确定"),
                data_quality=data.get("data_quality", "未知"),
                recommended_path=data.get("recommended_path", ""),
                recommended_paper_type_switch=data.get("recommended_paper_type_switch"),
                warnings=data.get("warnings", []),
                data_collection_plan=data.get("data_collection_plan", []),
            )
        except (json.JSONDecodeError, ValueError, IndexError):
            raise ValueError("LLM返回解析失败")

    def _rule_assess(self, has_data: bool, data_type: str, data_answers: dict) -> DataAssessment:
        if not has_data:
            return DataAssessment(
                has_real_data=False,
                data_type="无数据",
                data_quality="不适用",
                recommended_path="无数据条件下，建议采用理论分析或文献综述路径。"
                                "如需实证，可考虑使用公开统计年鉴、上市公司数据、政策文本等二手数据。",
                recommended_paper_type_switch="literature_review",
                warnings=[
                    "当前无真实数据，禁止生成包含'基于XXX份问卷'、'XXX个样本'等实证描述的论文",
                    "如需开展实证研究，建议先完成数据采集再启动论文写作",
                    "可考虑切换为文献综述、理论分析或教学改革（理论型）论文",
                ],
                data_collection_plan=[
                    "如需补充数据：可优先使用CNKI统计数据、国家统计局年鉴、CSMAR数据库等",
                    "如需一手数据：制定问卷→试测→正式发放→回收清洗→分析的完整计划",
                ],
            )

        if data_type == "调查问卷":
            return DataAssessment(
                has_real_data=True,
                data_type="调查问卷",
                data_quality="待验证",
                recommended_path="问卷数据→信效度检验→描述性统计→回归/结构方程→稳健性检验",
                warnings=["请确认样本量≥200且通过了信效度检验", "注意共同方法偏差问题"],
                data_collection_plan=[
                    "确保问卷设计有理论基础，使用成熟量表加自编题项",
                    "控制样本代表性，平衡地域、性别、年龄等分布",
                    "进行预调查（30-50份），根据反馈优化题项",
                ],
            )

        if data_type == "实验数据":
            return DataAssessment(
                has_real_data=True,
                data_type="实验数据",
                data_quality="待验证",
                recommended_path="实验数据→组间比较→方差分析→效应量计算→结果解读",
                warnings=["注意实验组与对照组的随机分配", "样本量小会影响统计效力"],
                data_collection_plan=[
                    "确保实验设计严谨（前测-后测对照组设计为佳）",
                    "控制无关变量，提高内部效度",
                ],
            )

        if data_type == "二手数据":
            return DataAssessment(
                has_real_data=True,
                data_type="二手数据",
                data_quality="中低",
                recommended_path="二手数据→变量定义→面板/截面分析→稳健性讨论",
                warnings=["二手数据的研究设计受限，变量选择范围有限",
                          "需要注意数据的口径一致性和可比性"],
                data_collection_plan=[
                    "优先使用CSMAR、Wind、CGSS等高质量数据库",
                    "清理缺失值、异常值，确保样本完整性",
                ],
            )

        return DataAssessment(
            has_real_data=True,
            data_type=data_type,
            data_quality="不确定",
            recommended_path="待根据具体数据情况进一步确认分析方法",
            warnings=["数据类型未明确，建议先整理数据清单"],
            data_collection_plan=["梳理现有数据，列出可用变量及其测量方式"],
        )

    def _no_data_assessment(self) -> DataAssessment:
        return DataAssessment(
            has_real_data=False,
            data_type="无数据",
            data_quality="不适用",
            recommended_path="未获取到数据相关回答，默认按无数据条件处理",
            recommended_paper_type_switch="literature_review",
            warnings=["未检测到数据相关信息，已默认设为无数据条件",
                       "禁止生成需要数据支撑的论文类型"],
            data_collection_plan=["请先确认是否拥有可用数据"],
        )

    async def generate_data_plan(self, intent: dict, paper_type: str) -> dict:
        """
        [保留] 生成详细的数据方案

        Args:
            intent: 意图解析字典
            paper_type: 论文类型

        Returns:
            数据方案字典
        """
        data_condition = intent.get("data_condition", {})
        has_data = data_condition.get("has_real_data", False)
        data_type = data_condition.get("data_type", "不确定")

        if not has_data:
            return self._no_data_plan(paper_type, intent)

        plan = {
            "data_source": data_type,
            "has_real_data": True,
            "recommended_method": "",
            "required_steps": [],
            "expected_software": [],
            "cautions": [],
        }

        if data_type == "调查问卷":
            plan["recommended_method"] = "问卷调查→信效度分析→描述统计→多元回归/结构方程"
            plan["required_steps"] = [
                "问卷设计与预试（30-50份）",
                "正式发放与回收（目标≥200份）",
                "数据清洗与异常值处理",
                "信度分析（Cronbach's α≥0.7）",
                "效度分析（KMO和Bartlett球形检验）",
                "共同方法偏差检验（Harman单因素检验）",
                "描述性统计与相关性矩阵",
                "多元回归分析/结构方程模型",
                "稳健性检验（替换变量/方法）",
            ]
            plan["expected_software"] = ["SPSS", "AMOS", "Mplus", "Stata"]
            plan["cautions"] = [
                "样本量不低于题项数的5-10倍",
                "注意共同方法偏差",
                "解释率R²不宜过低",
            ]

        elif data_type == "实验数据":
            plan["recommended_method"] = "实验设计→数据记录→组间比较→方差分析→效应量"
            plan["required_steps"] = [
                "实验方案设计（自变量/因变量/控制变量）",
                "被试随机分组",
                "实验实施与数据记录",
                "描述性统计",
                "独立样本t检验/方差分析",
                "效应量计算（Cohen's d/η²）",
                "结果讨论",
            ]
            plan["expected_software"] = ["SPSS", "JASP", "R"]
            plan["cautions"] = [
                "确保随机分配的有效性",
                "控制无关变量",
                "报告效应量而非仅p值",
            ]

        elif data_type == "二手数据":
            plan["recommended_method"] = "变量定义→数据清洗→描述分析→面板回归→稳健性检验"
            plan["required_steps"] = [
                "数据获取与变量映射",
                "缺失值与异常值处理",
                "变量描述性统计",
                "相关性分析",
                "面板回归分析（固定效应/随机效应）",
                "内生性处理（工具变量/滞后变量）",
                "稳健性检验",
            ]
            plan["expected_software"] = ["Stata", "R", "Python（pandas+statsmodels）"]
            plan["cautions"] = [
                "注意内生性问题",
                "变量口径一致性",
                "面板数据的时间跨度合理性",
            ]

        elif data_type == "文本资料":
            plan["recommended_method"] = "文本收集→编码分析→理论构建→饱和度检验"
            plan["required_steps"] = [
                "数据收集（访谈/文件/观察）",
                "转录与整理",
                "开放式编码",
                "主轴编码",
                "选择性编码",
                "理论模型构建",
                "理论饱和度检验",
            ]
            plan["expected_software"] = ["NVivo", "MAXQDA", "手工编码"]
            plan["cautions"] = [
                "需要多轮编码迭代",
                "建议多人独立编码后进行一致性检验",
                "注意理论抽样而非统计抽样",
            ]

        else:
            plan["recommended_method"] = "根据数据实际情况灵活选择分析方法"
            plan["required_steps"] = ["数据整理与清洗", "探索性分析", "正式分析", "结果报告"]
            plan["expected_software"] = ["SPSS", "Excel", "R"]
            plan["cautions"] = ["数据类型不明确，请先确认数据格式和结构"]

        try:
            enriched = await self._llm_enrich_plan(plan, intent, paper_type)
            plan.update(enriched)
        except Exception:
            pass

        logger.info(f"数据方案生成: type={data_type}, has_data={has_data}")
        return plan

    def assess_with_evidence_store(self, store: EvidenceStore, project_id: str = "") -> dict:
        """
        [V1.1.4] 基于 EvidenceStore 的数据可用性评估

        读取 EvidenceStore 中的真实材料，判断能写什么、不能写什么。

        Returns:
            EvidenceAvailabilityReport 字典
        """
        data_evidence = store.get_evidence_by_type(EvidenceType.DATA)
        lit_evidence = store.get_evidence_by_type(EvidenceType.LITERATURE)

        verified_lit = [ev for ev in lit_evidence
                        if getattr(ev, "verification_status", "") in ("verified", "metadata_verified", "selected")]
        mock_lit = [ev for ev in lit_evidence
                    if getattr(ev, "is_mock", False) or getattr(ev, "verification_status", "") == "mock_direction"]
        real_data = [ev for ev in data_evidence if getattr(ev, "is_real", False)]

        data_types_present = set()
        material_types_present = set()
        for ev in real_data:
            dt = getattr(ev, "data_type", "")
            if dt:
                data_types_present.add(dt)
            mt = getattr(ev, "source_type", "")
            if mt:
                material_types_present.add(mt)

        has_platform_log = "platform_log" in data_types_present
        has_course_eval = "course_evaluation" in data_types_present
        has_student_feedback = "student_feedback" in data_types_present
        has_interview = "interview_text" in data_types_present
        has_course_material = "course_material" in material_types_present
        has_case_material = "case_material" in material_types_present

        allowed_claim_types: list[str] = []
        forbidden_claim_types: list[str] = []

        if verified_lit:
            allowed_claim_types.append("literature_based")
        else:
            forbidden_claim_types.append("不能写'已有研究表明'")

        if has_platform_log:
            allowed_claim_types.append("platform_descriptive")
        else:
            forbidden_claim_types.append("不能写平台规模数字")
            forbidden_claim_types.append("不能写使用人数/登录次数")

        if has_student_feedback:
            allowed_claim_types.append("student_feedback")
        else:
            forbidden_claim_types.append("不能写学生满意度")
            forbidden_claim_types.append("不能写反馈百分比")

        if has_interview:
            allowed_claim_types.append("interview_finding")
        else:
            forbidden_claim_types.append("不能写访谈发现")

        if has_course_material:
            allowed_claim_types.append("course_description")

        if has_case_material:
            allowed_claim_types.append("case_description")

        if has_course_eval:
            allowed_claim_types.append("evaluation_description")
        else:
            forbidden_claim_types.append("不能写评教得分")

        can_write_literature_review = True
        can_write_teaching_reform = has_course_material
        can_write_case_study = has_case_material
        can_write_descriptive_analysis = has_platform_log or has_course_eval
        can_write_inferential_empirical = False
        can_make_causal_claims = False

        missing_evidence = []
        if len(verified_lit) < 8:
            missing_evidence.append({
                "type": "real_literature",
                "current": len(verified_lit),
                "required": 8,
            })

        return {
            "project_id": project_id,
            "verified_literature_count": len(verified_lit),
            "mock_literature_count": len(mock_lit),
            "real_data_count": len(real_data),
            "data_evidence_types": list(data_types_present),
            "material_evidence_types": list(material_types_present),
            "can_write_literature_review": can_write_literature_review,
            "can_write_teaching_reform": can_write_teaching_reform,
            "can_write_case_study": can_write_case_study,
            "can_write_descriptive_analysis": can_write_descriptive_analysis,
            "can_write_inferential_empirical": can_write_inferential_empirical,
            "can_make_causal_claims": can_make_causal_claims,
            "allowed_claim_types": allowed_claim_types,
            "forbidden_claim_types": forbidden_claim_types,
            "missing_evidence": missing_evidence,
            "has_platform_log": has_platform_log,
            "has_course_eval": has_course_eval,
            "has_student_feedback": has_student_feedback,
            "has_interview": has_interview,
            "has_course_material": has_course_material,
            "has_case_material": has_case_material,
        }

    async def _llm_enrich_plan(self, plan: dict, intent: dict, paper_type: str) -> dict:
        prompt = f"""请为以下数据方案补充具体的操作建议（每条不超过30字）。

研究主题: {intent.get('topic', '')}
论文类型: {paper_type}

当前方案: {json.dumps(plan, ensure_ascii=False)}

请以JSON返回：{{"custom_suggestions": ["建议1", "建议2", "建议3"]}}"""

        result = await self._router.generate(
            prompt=prompt, task_type="analysis", temperature=0.4,
        )
        if "{" in result:
            data = json.loads(result[result.find("{"):result.rfind("}") + 1])
            return {"custom_suggestions": data.get("custom_suggestions", [])}
        return {}

    def _no_data_plan(self, paper_type: str, intent: dict) -> dict:
        return {
            "data_source": "无一手数据",
            "has_real_data": False,
            "recommended_method": "理论分析 / 文献综述 / 政策文本分析",
            "required_steps": [
                "文献系统检索与筛选",
                "文献编码与主题归纳",
                "理论框架构建",
                "论证与写作",
            ],
            "expected_software": ["NoteExpress/EndNote（文献管理）"],
            "cautions": [
                "本方案基于无数据条件，不涉及问卷发放或数据统计",
                "论文中不应出现'基于XXX份问卷'、'对XXX个样本进行分析'等表述",
                "可从理论演绎、文献归纳、政策分析角度展开论述",
            ],
            "warnings": [
                "无数据条件下，论文的创新性需要更多依赖理论视角和分析框架",
                "建议优先确保文献综述质量，以此建立研究合法性",
            ],
        }

    def _format_data_answers(self, wizard_answers: list) -> str:
        lines = []
        for ans in wizard_answers:
            qid = getattr(ans, "question_id", "")
            answer = getattr(ans, "answer", "")
            if "q3" in qid or "数据" in answer or "问卷" in answer:
                lines.append(f"Q[{qid}]: {answer}")
        return "\n".join(lines) if lines else "无数据相关回答"

    def _extract_data_answers(self, wizard_answers: list) -> dict:
        result = {}
        for ans in wizard_answers:
            qid = getattr(ans, "question_id", "")
            answer = getattr(ans, "answer", "")
            if "q3" in qid:
                result[qid] = answer
        return result

    def _check_has_data(self, data_answers: dict) -> bool:
        no_data_signals = [
            "no_data", "暂时没有数据", "没有数据", "无数据",
            "找不到数据", "缺数据", "不确定",
        ]
        for ans in data_answers.values():
            if any(sig in str(ans).lower() for sig in no_data_signals) and \
               any(sig not in str(ans).lower() for sig in ["可以收集", "have_data", "public_data"]):
                return False
        return any(
            ans in ["have_data", "can_collect", "public_data"]
            for ans in data_answers.values()
        )

    def _infer_data_type(self, data_answers: dict) -> str:
        all_answers = " ".join(str(v) for v in data_answers.values())
        if "问卷" in all_answers:
            return "调查问卷"
        if "实验" in all_answers:
            return "实验数据"
        if "公开" in all_answers or "二手" in all_answers or "年鉴" in all_answers:
            return "二手数据"
        if "访谈" in all_answers or "文本" in all_answers:
            return "文本资料"
        if any(v in data_answers.values() for v in ["have_data", "can_collect"]):
            return "不确定"
        return "无数据"