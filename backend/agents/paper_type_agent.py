"""
论文类型决策 Agent (V2.0 结构化重构)

根据用户回答和意图解析结果自动判断最适合的论文类型。
输入/输出全部使用 core.contracts 中的 Pydantic 模型。
核心规则：有数据→实证/案例，无数据→综述/理论/教改。
"""

import json
import logging
from pydantic import BaseModel, Field

from core.model_router import get_router
from core.config import PaperType, PAPER_TYPE_LABELS
from core.contracts import PaperTypeDecisionInput, PaperTypeDecisionOutput

logger = logging.getLogger(__name__)


class PaperTypeDecision(BaseModel):
    """论文类型决策结果（内部使用）"""
    paper_type: str = Field(..., description="推荐的论文类型")
    label: str = Field(default="", description="类型中文标签")
    confidence: float = Field(default=0.0, description="置信度 0-100")
    reasoning: str = Field(default="", description="判断理由")
    alternative_types: list[str] = Field(default_factory=list, description="备选类型")
    risk_warnings: list[str] = Field(default_factory=list, description="风险警告")


class PaperTypeDecisionAgent:
    """根据意图和数据条件自动判断最适合的论文类型"""

    MAX_RETRIES = 2

    def __init__(self):
        self._router = get_router()
        self._data_agent = None

    def set_data_agent(self, data_agent) -> None:
        self._data_agent = data_agent

    async def execute(self, input_data: PaperTypeDecisionInput) -> PaperTypeDecisionOutput:
        try:
            intent = input_data.intent_result
            feasibility = input_data.feasibility_report

            for attempt in range(self.MAX_RETRIES):
                try:
                    decision = await self._do_decide(intent, feasibility, attempt)
                    break
                except Exception as e:
                    logger.warning(f"论文类型决策第{attempt + 1}次尝试失败: {e}")
                    if attempt == self.MAX_RETRIES - 1:
                        decision = self._rule_decide_from_intent(intent)

            confidence = decision.confidence / 100.0 if decision.confidence > 1 else decision.confidence

            feasibility_note = ""
            if feasibility:
                feasibility_note = feasibility.get("reason", "") or feasibility.get("data_condition_summary", "")

            if self._data_agent and not feasibility_note:
                try:
                    fr = self._data_agent.generate_feasibility_report_sync(
                        wizard_answers=input_data.context.get("wizard_answers", []),
                        intent=intent,
                    )
                    feasibility_note = fr.reason or fr.data_condition_summary
                except Exception:
                    pass

            output = PaperTypeDecisionOutput(
                agent_name="PaperTypeDecision",
                status="success",
                confidence=confidence,
                evidence_ids=[],
                risk_flags=decision.risk_warnings,
                next_action="outline_generation",
                result={"paper_type": decision.paper_type, "alternative_types": decision.alternative_types},
                paper_type=decision.paper_type,
                reasoning=decision.reasoning,
                alternative_types=decision.alternative_types,
                risk_warnings=decision.risk_warnings,
                feasibility_note=feasibility_note,
                label=decision.label,
            )

            if not self.validate_output(output):
                output.status = "partial"
                output.warnings.append("输出字段不完整，已标记为partial")

            return output
        except Exception as e:
            logger.error(f"论文类型决策失败: {e}")
            return PaperTypeDecisionOutput(
                agent_name="PaperTypeDecision",
                status="failed",
                errors=[str(e)],
                next_action="retry",
                paper_type="literature_review",
                reasoning=f"决策失败: {e}",
                risk_warnings=["决策过程异常，默认使用文献综述"],
            )

    def validate_output(self, output: PaperTypeDecisionOutput) -> bool:
        if not output.paper_type:
            return False
        if not output.reasoning:
            return False
        if output.confidence <= 0:
            return False
        return True

    async def _do_decide(
        self, intent: dict, feasibility: dict | None, attempt: int
    ) -> PaperTypeDecision:
        data_condition = intent.get("data_condition", {})
        if isinstance(data_condition, str):
            data_condition = {"data_type": data_condition}
        has_data = data_condition.get("has_real_data", False)
        data_type = data_condition.get("data_type", "不确定")
        paper_hint = intent.get("paper_type_hint", "不确定")

        if attempt == 0 and intent:
            try:
                decision_json = await self._llm_decide(intent)
                decision = self._parse_decision(decision_json, has_data, data_type, paper_hint)
                if feasibility:
                    decision.reasoning += f" [可行性: {feasibility.get('reason', feasibility.get('data_condition_summary', ''))}]"
            except Exception as e:
                logger.warning(f"LLM类型决策失败: {e}")
                decision = self._rule_decide(has_data, data_type, paper_hint, intent)
        else:
            decision = self._rule_decide(has_data, data_type, paper_hint, intent)

        return decision

    async def decide_paper_type(self, intent: dict) -> PaperTypeDecision:
        """
        [保留] 根据意图数据判断论文类型

        Args:
            intent: 意图解析结果字典（来自 IntentParserAgent.parse_research_intent）

        Returns:
            PaperTypeDecision 包含推荐类型、置信度、理由、风险等
        """
        data_condition = intent.get("data_condition", {})
        if isinstance(data_condition, str):
            data_condition = {"data_type": data_condition}
        has_data = data_condition.get("has_real_data", False)
        data_type = data_condition.get("data_type", "不确定")
        paper_hint = intent.get("paper_type_hint", "不确定")

        try:
            decision_json = await self._llm_decide(intent)
            decision = self._parse_decision(decision_json, has_data, data_type, paper_hint)
        except Exception as e:
            logger.warning(f"LLM类型决策失败，使用规则引擎: {e}")
            decision = self._rule_decide(has_data, data_type, paper_hint, intent)

        logger.info(
            f"论文类型决策: {decision.paper_type} "
            f"(label={decision.label}, confidence={decision.confidence:.0f}%)"
        )
        return decision

    def _rule_decide_from_intent(self, intent: dict) -> PaperTypeDecision:
        data_condition = intent.get("data_condition", {})
        if isinstance(data_condition, str):
            data_condition = {"data_type": data_condition}
        has_data = data_condition.get("has_real_data", False)
        data_type = data_condition.get("data_type", "不确定")
        paper_hint = intent.get("paper_type_hint", "不确定")
        return self._rule_decide(has_data, data_type, paper_hint, intent)

    async def _llm_decide(self, intent: dict) -> str:
        prompt = f"""你是一位有10年经验的中文期刊审稿专家。请根据以下研究意图，推荐最合适的论文类型。

【研究意图】
- 研究主题: {intent.get('topic', '未指定')}
- 研究问题: {intent.get('problem', '未指定')}
- 研究对象: {', '.join(intent.get('subjects', intent.get('research_subject', []))) or '未指定'}
- 数据条件: has_data={intent.get('data_condition', {}) if isinstance(intent.get('data_condition'), dict) else '?'}, type={intent.get('data_condition', {}).get('data_type', '?') if isinstance(intent.get('data_condition'), dict) else '?'}
- 关键词: {', '.join(intent.get('keywords', [])) or '无'}
- 用户倾向: {intent.get('paper_type_hint', '不确定')}

可用论文类型：
- teaching_reform: 教学改革实践（必须有教学场景）
- empirical: 实证研究（必须有数据）
- case_study: 案例研究（有具体案例对象即可）
- grounded_theory: 质性扎根理论（有访谈/文本数据）
- literature_review: 文献综述（适合无一手数据时）
- mechanism_research: 机制研究/理论分析（适合理论性强的主题）

请以JSON格式返回（仅返回JSON）：
{{
    "paper_type": "类型英文代码",
    "confidence": 置信度0-100,
    "reasoning": "判断理由（100字内）",
    "alternative_types": ["备选类型1", "备选类型2"],
    "risk_warnings": ["风险1", "风险2"]
}}"""

        result = await self._router.generate(
            prompt=prompt,
            task_type="analysis",
            system_prompt="你是中文核心期刊审稿专家，擅长判断论文类型并给出精准建议。",
            temperature=0.2,
        )
        return result

    def _parse_decision(
        self, llm_output: str, has_data: bool, data_type: str, paper_hint: str
    ) -> PaperTypeDecision:
        try:
            if "{" in llm_output:
                start = llm_output.find("{")
                end = llm_output.rfind("}")
                data = json.loads(llm_output[start:end + 1])
            else:
                raise ValueError("No JSON found")
        except (json.JSONDecodeError, ValueError):
            return self._rule_decide(has_data, data_type, paper_hint, {})

        paper_type = data.get("paper_type", "literature_review")
        confidence = float(data.get("confidence", 50))

        decision = PaperTypeDecision(
            paper_type=paper_type,
            label=PAPER_TYPE_LABELS.get(paper_type, paper_type),
            confidence=min(100.0, max(0.0, confidence)),
            reasoning=data.get("reasoning", ""),
            alternative_types=data.get("alternative_types", []),
            risk_warnings=data.get("risk_warnings", []),
        )

        decision = self._validate_and_correct(decision, has_data, data_type)
        return decision

    def _rule_decide(self, has_data: bool, data_type: str, paper_hint: str, intent: dict) -> PaperTypeDecision:
        keywords = " ".join(intent.get("keywords", []))
        topic = intent.get("topic", "")
        problem = intent.get("problem", "")

        teaching_keywords = ["教学", "课程", "教改", "课堂", "学生", "教师", "培养", "实训"]
        is_teaching = any(kw in keywords or kw in topic for kw in teaching_keywords)

        if is_teaching:
            if has_data:
                return PaperTypeDecision(
                    paper_type="teaching_reform",
                    label=PAPER_TYPE_LABELS["teaching_reform"],
                    confidence=85.0,
                    reasoning=f"研究主题涉及教学领域({topic})，且有数据支持，推荐教学改革实践论文。",
                    alternative_types=["empirical", "case_study"],
                    risk_warnings=["教学改革论文需要详细的改革方案和效果评估数据"],
                )
            else:
                return PaperTypeDecision(
                    paper_type="teaching_reform",
                    label=PAPER_TYPE_LABELS["teaching_reform"],
                    confidence=65.0,
                    reasoning=f"研究主题涉及教学领域({topic})，但无数据支持，建议以理论分析和方案设计为主。",
                    alternative_types=["literature_review"],
                    risk_warnings=["缺少实证数据会降低论文说服力，建议尽量补充教学案例或调查数据"],
                )

        if has_data:
            if data_type in ["调查问卷", "实验数据"]:
                return PaperTypeDecision(
                    paper_type="empirical",
                    label=PAPER_TYPE_LABELS["empirical"],
                    confidence=80.0,
                    reasoning=f"有{data_type}数据，适合做实证分析，可构建模型检验假设。",
                    alternative_types=["case_study", "mechanism_research"],
                    risk_warnings=["确保样本量足够大且数据质量可靠"],
                )
            elif data_type in ["文本资料", "访谈记录"]:
                return PaperTypeDecision(
                    paper_type="grounded_theory",
                    label=PAPER_TYPE_LABELS["grounded_theory"],
                    confidence=75.0,
                    reasoning=f"有{data_type}数据，适合做质性分析或扎根理论构建。",
                    alternative_types=["case_study"],
                    risk_warnings=["质性研究的编码过程需要严谨的方法论支撑"],
                )
            else:
                return PaperTypeDecision(
                    paper_type="empirical",
                    label=PAPER_TYPE_LABELS["empirical"],
                    confidence=60.0,
                    reasoning="有数据条件，默认推荐实证研究。",
                    alternative_types=["case_study", "literature_review"],
                    risk_warnings=["数据类型不明确，需进一步确认分析方法"],
                )

        return PaperTypeDecision(
            paper_type="literature_review",
            label=PAPER_TYPE_LABELS["literature_review"],
            confidence=70.0,
            reasoning=f"当前无一手数据（{data_type}），推荐文献综述或理论分析类论文。无需数据即可完成。",
            alternative_types=["mechanism_research", "teaching_reform"],
            risk_warnings=["文献综述的发表难度因期刊而异，创新点需要从研究视角和归纳框架中提炼"],
        )

    def _validate_and_correct(
        self, decision: PaperTypeDecision, has_data: bool, data_type: str
    ) -> PaperTypeDecision:
        if decision.paper_type == "empirical" and not has_data:
            decision.paper_type = "literature_review"
            decision.label = PAPER_TYPE_LABELS["literature_review"]
            decision.confidence = max(decision.confidence - 20, 40)
            decision.risk_warnings.append("已自动调整：无数据条件下不适合实证研究，改为文献综述")
            logger.info("决策修正: 无数据但选了empirical，改为literature_review")

        if decision.paper_type == "grounded_theory" and data_type not in ["文本资料", "访谈记录", "不确定"]:
            decision.risk_warnings.append("扎根理论需要文本或访谈数据，请确认是否有此类数据")

        return decision