"""
数据路径规划技能

调用 DataAgent 评估研究者的数据条件并生成数据采集方案。
严格规则：没有真实数据时，禁止生成包含实证描述的论文。

execute(context) -> {assessment: DataAssessment, plan: dict}
"""

import logging
from typing import Any

from agents.data_agent import DataAgent, DataAssessment

logger = logging.getLogger(__name__)


async def execute(context: dict) -> dict:
    """
    执行数据路径规划技能

    Args:
        context: {
            "mock_mode": bool,              # 是否启用模拟模式
            "wizard_answers": list[dict],    # 向导回答列表 [{question_id, answer}, ...]
            "intent": dict,                  # 意图解析结果 {topic, data_condition, ...}
            "paper_type": str,               # 论文类型
            "project_id": str,               # 项目ID
        }

    Returns:
        {
            "assessment": dict,              # DataAssessment 序列化
            "plan": dict,                    # 数据方案
            "has_real_data": bool,           # 是否有真实数据
            "data_type": str,                # 数据类型
            "recommended_path": str,         # 推荐路径
            "needs_type_switch": bool,       # 是否需要切换论文类型
            "recommended_paper_type": str | None,  # 推荐的替代论文类型
            "warnings": list[str],           # 警告信息
        }
    """
    mock_mode = context.get("mock_mode", False)
    wizard_answers = context.get("wizard_answers", [])
    intent = context.get("intent", {})
    paper_type = context.get("paper_type", "empirical")

    if mock_mode:
        logger.info("Mock模式：使用模拟数据评估")
        assessment = _mock_assessment(wizard_answers)
        plan = _mock_plan(paper_type, assessment.has_real_data)
    else:
        try:
            agent = DataAgent()
            assessment = await agent.assess_data_condition(wizard_answers)
            plan = await agent.generate_data_plan(intent, paper_type)
        except Exception as e:
            logger.warning(f"DataAgent调用失败，使用规则评估: {e}")
            assessment = _rule_fallback_assessment(wizard_answers)
            plan = _rule_fallback_plan(paper_type, assessment.has_real_data)

    needs_type_switch = assessment.recommended_paper_type_switch is not None and not assessment.has_real_data

    return {
        "assessment": _serialize_assessment(assessment),
        "plan": plan,
        "has_real_data": assessment.has_real_data,
        "data_type": assessment.data_type,
        "recommended_path": assessment.recommended_path,
        "needs_type_switch": needs_type_switch,
        "recommended_paper_type": (
            assessment.recommended_paper_type_switch if needs_type_switch else None
        ),
        "warnings": assessment.warnings,
    }


def _serialize_assessment(assessment: DataAssessment) -> dict:
    """序列化评估结果为字典"""
    return {
        "has_real_data": assessment.has_real_data,
        "data_type": assessment.data_type,
        "data_quality": assessment.data_quality,
        "recommended_path": assessment.recommended_path,
        "recommended_paper_type_switch": assessment.recommended_paper_type_switch,
        "warnings": assessment.warnings,
        "data_collection_plan": assessment.data_collection_plan,
    }


def _mock_assessment(wizard_answers: list[dict]) -> DataAssessment:
    """生成模拟评估"""
    has_data = any(
        a.get("answer", "") in ["have_data", "can_collect", "public_data"]
        for a in wizard_answers
    )

    if has_data:
        return DataAssessment(
            has_real_data=True,
            data_type="调查问卷",
            data_quality="待验证",
            recommended_path="问卷数据→信效度检验→描述性统计→回归分析→稳健性检验",
            recommended_paper_type_switch=None,
            warnings=["请确认样本量满足统计分析要求", "注意共同方法偏差"],
            data_collection_plan=[
                "确保问卷设计有理论依据",
                "进行预调查（30-50份）",
                "控制样本代表性",
            ],
        )
    else:
        return DataAssessment(
            has_real_data=False,
            data_type="无数据",
            data_quality="不适用",
            recommended_path="采用理论分析或文献综述路径，不使用实证数据描述",
            recommended_paper_type_switch="literature_review",
            warnings=[
                "当前无真实数据，禁止生成包含问卷发放、样本统计等实证描述",
                "建议切换为文献综述或理论分析类论文",
            ],
            data_collection_plan=[
                "使用CNKI、万方等数据库检索文献",
                "从理论演绎和文献归纳角度展开论述",
            ],
        )


def _mock_plan(paper_type: str, has_real_data: bool) -> dict:
    """生成模拟数据方案"""
    if not has_real_data:
        return {
            "data_source": "无一手数据",
            "has_real_data": False,
            "recommended_method": "理论分析 / 文献综述",
            "required_steps": [
                "文献系统检索与筛选",
                "文献编码与主题归纳",
                "理论框架构建",
                "论证与写作",
            ],
            "expected_software": ["NoteExpress/EndNote"],
            "cautions": [
                "本方案基于无数据条件，论文中不应出现实证数据描述",
                "建议从理论分析、政策文本分析角度展开",
            ],
            "warnings": [
                "无数据条件下，论文创新性需更多依赖理论视角",
            ],
        }

    return {
        "data_source": "调查问卷",
        "has_real_data": True,
        "recommended_method": "问卷→信效度→描述统计→多元回归→稳健性检验",
        "required_steps": [
            "问卷设计与预试",
            "正式发放与回收（目标≥200份）",
            "数据清洗",
            "信效度分析",
            "描述性统计与相关性",
            "多元回归分析",
            "稳健性检验",
        ],
        "expected_software": ["SPSS", "AMOS", "Stata"],
        "cautions": [
            "样本量不低于题项数的5-10倍",
            "注意共同方法偏差",
        ],
    }


def _rule_fallback_assessment(wizard_answers: list[dict]) -> DataAssessment:
    """规则回退评估"""
    no_data_signals = {"no_data", "暂时没有数据", "没有数据", "无数据"}
    has_data_signals = {"have_data", "can_collect", "public_data"}

    all_answers = " ".join(
        str(a.get("answer", "")) for a in wizard_answers
    )

    has_data = (
        any(s in all_answers for s in has_data_signals)
        and not any(s in all_answers for s in no_data_signals)
    )

    if has_data:
        return DataAssessment(
            has_real_data=True,
            data_type="不确定",
            data_quality="待验证",
            recommended_path="根据实际数据类型选择分析方法",
            warnings=["数据类型不明确，请确认数据格式"],
            data_collection_plan=["整理数据清单和变量说明"],
        )
    else:
        return DataAssessment(
            has_real_data=False,
            data_type="无数据",
            data_quality="不适用",
            recommended_path="无数据条件，建议理论分析或文献综述",
            recommended_paper_type_switch="literature_review",
            warnings=["未检测到可用数据", "禁止使用实证数据描述"],
            data_collection_plan=["可考虑使用公开二手数据"],
        )


def _rule_fallback_plan(paper_type: str, has_real_data: bool) -> dict:
    """规则回退数据方案"""
    if not has_real_data:
        return {
            "data_source": "无数据",
            "has_real_data": False,
            "recommended_method": "理论分析 / 文献综述",
            "required_steps": ["文献检索", "理论框架构建", "论证写作"],
            "expected_software": [],
            "cautions": ["不可使用实证数据描述"],
        }
    return {
        "data_source": "不确定",
        "has_real_data": True,
        "recommended_method": "根据数据实际情况灵活选择",
        "required_steps": ["数据整理", "探索性分析", "正式分析", "结果报告"],
        "expected_software": ["SPSS", "Excel"],
        "cautions": ["数据类型不明确，请先确认"],
    }