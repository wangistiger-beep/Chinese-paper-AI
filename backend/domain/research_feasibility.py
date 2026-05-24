"""
研究可行性评估模型（V1.1 工程加固）

根据用户提供的信息评估可支持的论文类型,
列出禁止声称的内容, 防止虚构数据和不当声明。
"""

from typing import Optional

from pydantic import BaseModel, Field


class ResearchFeasibilityReport(BaseModel):
    """研究可行性评估报告"""
    project_id: str = Field(default="", description="项目ID")
    can_do_empirical: bool = Field(default=False, description="是否可做实证研究")
    can_do_case_study: bool = Field(default=False, description="是否可做案例研究")
    can_do_teaching_reform: bool = Field(default=False, description="是否可做教学改革")
    can_do_grounded_theory: bool = Field(default=False, description="是否可做扎根理论")
    can_do_literature_review: bool = Field(default=True, description="是否可做文献综述")

    reason: str = Field(default="", description="综合评估理由")
    allowed_paper_types: list[str] = Field(default_factory=list, description="允许的论文类型列表")
    forbidden_claims: list[str] = Field(default_factory=list, description="禁止声称的内容")
    recommended_path: str = Field(default="", description="推荐路径")
    data_condition_summary: str = Field(default="", description="数据情况摘要")
    risk_level: str = Field(
        default="low",
        description="风险等级: low | medium | high | critical",
    )

    @classmethod
    def no_data_default(cls, project_id: str = "") -> "ResearchFeasibilityReport":
        """无数据时的默认可行性评估"""
        return cls(
            project_id=project_id,
            can_do_empirical=False,
            can_do_case_study=False,
            can_do_teaching_reform=False,
            can_do_grounded_theory=False,
            can_do_literature_review=True,
            reason="用户未提供数据, 仅支持文献综述类论文",
            allowed_paper_types=["literature_review"],
            forbidden_claims=[
                "不能写样本数量",
                "不能写问卷回收率",
                "不能写显著性检验结果",
                "不能虚构访谈对象",
                "不能写基于XXX份问卷",
                "不能伪造统计数据",
                "不能编造实验数据",
            ],
            recommended_path="文献综述",
            data_condition_summary="无可用数据",
            risk_level="low",
        )

    def get_forbidden_claims_text(self) -> str:
        """输出禁止声称的文本, 用于 LLM system prompt"""
        if not self.forbidden_claims:
            return ""
        lines = ["以下内容严禁在论文中出现："]
        lines.extend(f"- {claim}" for claim in self.forbidden_claims)
        return "\n".join(lines)