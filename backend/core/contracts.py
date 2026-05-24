"""
Agent 统一输入输出协议（V2.0 结构化重构）

所有 Agent 必须使用 Pydantic v2 BaseModel 作为输入输出，
确保跨 Agent 通信的类型安全和可追溯性。
禁止 Agent 间传递无结构自然语言。
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# ==================== 枚举 ====================


class ChartCategory(str, Enum):
    STATISTICAL = "statistical"
    FRAMEWORK = "framework"
    FLOW = "flow"
    MECHANISM = "mechanism"


class LiteratureGrade(str, Enum):
    A = "A"
    B = "B"
    C = "C"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# ==================== 通用基类 ====================


class AgentInput(BaseModel):
    """Agent 通用输入基类"""
    project_id: str = Field(..., description="项目ID")
    context: dict[str, Any] = Field(default_factory=dict, description="额外上下文")
    previous_outputs: dict[str, Any] = Field(default_factory=dict, description="上游Agent输出")


class AgentOutput(BaseModel):
    """Agent 通用输出基类"""
    agent_name: str = Field(..., description="Agent名称")
    status: str = Field(default="success", description="执行状态: success | partial | failed")
    confidence: float = Field(default=0.5, ge=0.0, le=1.0, description="置信度 0.0-1.0")
    evidence_ids: list[str] = Field(default_factory=list, description="关联证据ID列表")
    risk_flags: list[str] = Field(default_factory=list, description="风险标识")
    next_action: str = Field(default="", description="建议下一步动作")
    result: dict[str, Any] = Field(default_factory=dict, description="执行结果")
    errors: list[str] = Field(default_factory=list, description="错误列表")
    warnings: list[str] = Field(default_factory=list, description="警告列表")
    is_mock: bool = Field(default=False, description="是否为mock产出")
    is_publishable: bool = Field(default=True, description="是否可发布/导出")
    produced_at: datetime = Field(default_factory=datetime.now, description="产出时间")


# ==================== 意图解析 Agent ====================


class IntentParserInput(AgentInput):
    """意图解析输入 - 用户向导回答 → 结构化研究意图"""
    wizard_answers_json: str = Field(default="", description="向导回答JSON字符串")
    user_raw_text: str = Field(default="", description="用户自由表述文本")


class IntentParserOutput(AgentOutput):
    agent_name: str = Field(default="IntentParser", description="Agent名称")
    topic: str = Field(default="", description="研究主题")
    problem: str = Field(default="", description="核心研究问题")
    style: str = Field(default="学术严谨", description="写作风格倾向")
    research_subject: list[str] = Field(default_factory=list, description="研究对象列表")
    data_condition: dict[str, Any] = Field(default_factory=dict, description="数据条件")
    target_journal: str = Field(default="", description="目标期刊")
    keywords: list[str] = Field(default_factory=list, description="关键词列表")
    constraints: dict[str, Any] = Field(default_factory=dict, description="约束条件")
    recommended_paper_types: list[str] = Field(default_factory=list, description="推荐论文类型")
    has_data: bool = Field(default=False, description="用户是否有数据")
    data_description: str = Field(default="", description="数据情况描述")
    target_journal_level: str = Field(default="", description="目标期刊等级")


# ==================== 论文类型决策 Agent ====================


class PaperTypeDecisionInput(AgentInput):
    """论文类型决策输入"""
    intent_result: dict[str, Any] = Field(default_factory=dict, description="意图解析结果")
    feasibility_report: Optional[dict[str, Any]] = Field(default=None, description="可行性报告")


class PaperTypeDecisionOutput(AgentOutput):
    agent_name: str = Field(default="PaperTypeDecision", description="Agent名称")
    paper_type: str = Field(default="", description="决定的论文类型")
    confidence: float = Field(default=0.5, ge=0.0, le=1.0, description="置信度")
    reasoning: str = Field(default="", description="决策理由")
    alternative_types: list[str] = Field(default_factory=list, description="备选类型")
    risk_warnings: list[str] = Field(default_factory=list, description="风险警告")
    feasibility_note: str = Field(default="", description="可行性说明")
    label: str = Field(default="", description="类型中文标签")


# ==================== 大纲生成 Agent ====================


class OutlineInput(AgentInput):
    """大纲生成输入"""
    paper_type: str = Field(default="", description="论文类型")
    research_topic: str = Field(default="", description="研究主题")
    target_journal: str = Field(default="", description="目标期刊名称")
    word_count_range: tuple[int, int] = Field(default=(5000, 10000), description="字数范围")
    intent_result: dict[str, Any] = Field(default_factory=dict, description="意图解析结果")
    constraints: Optional[dict[str, Any]] = Field(default=None, description="约束条件")
    keywords: list[str] = Field(default_factory=list, description="关键词")
    subjects: list[str] = Field(default_factory=list, description="研究对象")


class OutlineOutput(AgentOutput):
    agent_name: str = Field(default="Outline", description="Agent名称")
    outline: list[dict[str, Any]] = Field(default_factory=list, description="大纲（章节列表）")
    section_count: int = Field(default=0, description="章节数量")
    total_estimated_words: int = Field(default=0, description="预估总字数")
    template_source: str = Field(default="", description="使用的模板来源")
    innovation_points: list[str] = Field(default_factory=list, description="创新点")


# ==================== 文献综述 Agent ====================


class LiteratureReviewInput(AgentInput):
    """文献综述输入"""
    research_topic: str = Field(default="", description="研究主题")
    keywords: list[str] = Field(default_factory=list, description="检索关键词")
    max_papers: int = Field(default=50, description="最大检索数量")
    min_year: int = Field(default=2018, description="最早发表年份")


class LiteratureReviewOutput(AgentOutput):
    agent_name: str = Field(default="LiteratureReview", description="Agent名称")
    paper_count: int = Field(default=0, description="检索到的论文数量")
    review_text: str = Field(default="", description="综述文本")
    reference_list: list[dict[str, Any]] = Field(default_factory=list, description="参考文献列表（含grade/relevance_score）")
    research_gap: str = Field(default="", description="研究空白点")
    keyword_expansions: list[str] = Field(default_factory=list, description="扩展后的关键词")
    grade_distribution: dict[str, int] = Field(default_factory=dict, description="分级分布 A/B/C")
    candidate_directions: list[dict[str, Any]] = Field(default_factory=list, description="候选文献方向（Mock模式）")
    is_mock_literature: bool = Field(default=False, description="是否全部为Mock候选方向")


# ==================== 数据评估 Agent ====================


class DataAssessmentInput(AgentInput):
    """数据评估输入"""
    paper_type: str = Field(default="", description="论文类型")
    data_description: str = Field(default="", description="数据描述")
    has_data: bool = Field(default=False, description="用户是否声称有数据")


class DataAssessmentOutput(AgentOutput):
    agent_name: str = Field(default="DataAssessment", description="Agent名称")
    can_do_empirical: bool = Field(default=False, description="是否可做实证")
    can_do_case_study: bool = Field(default=False, description="是否可做案例")
    can_do_teaching_reform: bool = Field(default=True, description="是否可做教学改革")
    can_do_grounded_theory: bool = Field(default=False, description="是否可做扎根理论")
    can_do_literature_review: bool = Field(default=True, description="是否可做文献综述")
    data_quality: str = Field(default="", description="数据质量评估")
    recommended_path: str = Field(default="", description="推荐路径")
    forbidden_claims: list[str] = Field(default_factory=list, description="禁止声称的内容")
    risk_level: str = Field(default="low", description="风险等级: low/medium/high/critical")
    feasibility_report: Optional[dict[str, Any]] = Field(default=None, description="ResearchFeasibilityReport序列化")


# ==================== 图表规划 Agent ====================


class ChartPlanInput(AgentInput):
    """图表规划输入"""
    paper_type: str = Field(default="", description="论文类型")
    outline: dict[str, Any] = Field(default_factory=dict, description="大纲数据")
    data_available: bool = Field(default=False, description="是否有可用数据")


class ChartPlanOutput(AgentOutput):
    agent_name: str = Field(default="ChartPlan", description="Agent名称")
    chart_count: int = Field(default=0, description="图表数量")
    charts: list[dict[str, Any]] = Field(default_factory=list, description="图表规划列表（含chart_category/data_required/data_available/source_evidence_ids）")
    data_chart_count: int = Field(default=0, description="数据图数量")
    theory_chart_count: int = Field(default=0, description="理论模型图数量")
    blocked_charts: list[dict[str, Any]] = Field(default_factory=list, description="被阻止的图表（data_required但data_available=False）")


# ==================== 章节写作 Agent ====================


class SectionWriteInput(AgentInput):
    section_id: str = Field(default="", description="章节ID")
    section_title: str = Field(default="", description="章节标题")
    section_summary: str = Field(default="", description="章节概要")
    estimated_words: int = Field(default=2000, description="预估字数")
    paper_title: str = Field(default="", description="论文标题")
    references: list[dict[str, Any]] = Field(default_factory=list, description="参考文献列表")
    paper_type: str = Field(default="", description="论文类型")


class SectionWriteOutput(AgentOutput):
    agent_name: str = Field(default="SectionWriter", description="Agent名称")
    section_id: str = Field(default="", description="章节ID")
    content: str = Field(default="", description="章节正文")
    word_count: int = Field(default=0, description="实际字数")
    citations_count: int = Field(default=0, description="引用数量")
    section_title: str = Field(default="", description="章节标题")


# ==================== 审稿 Agent ====================


class ReviewInput(AgentInput):
    sections: list[dict[str, Any]] = Field(default_factory=list, description="论文各章节内容")
    paper_title: str = Field(default="", description="论文标题")
    paper_type: str = Field(default="", description="论文类型")


class ReviewOutput(AgentOutput):
    agent_name: str = Field(default="Reviewer", description="Agent名称")
    overall_assessment: str = Field(default="", description="总体评价")
    strengths: list[str] = Field(default_factory=list, description="优点")
    weaknesses: list[str] = Field(default_factory=list, description="不足")
    major_issues: list[str] = Field(default_factory=list, description="重大问题")
    minor_issues: list[str] = Field(default_factory=list, description="小问题")
    revision_suggestions: list[str] = Field(default_factory=list, description="修改建议")
    recommendation: str = Field(default="revision", description="审稿建议: accept/minor_revision/major_revision/reject")
    score: float = Field(default=0.0, ge=0.0, le=100.0, description="评分")
    is_academic: bool = Field(default=True, description="是否具备学术性")


# ==================== 质量评估 Agent ====================


class QualityInput(AgentInput):
    sections: list[dict[str, Any]] = Field(default_factory=list, description="论文各章节内容")
    paper_title: str = Field(default="", description="论文标题")
    reference_count: int = Field(default=0, description="参考文献数量")
    word_count: int = Field(default=0, description="总字数")


class QualityOutput(AgentOutput):
    agent_name: str = Field(default="Quality", description="Agent名称")
    dimensions: dict[str, Any] = Field(default_factory=dict, description="各维度详情")
    scores: dict[str, float] = Field(default_factory=dict, description="各维度评分")
    weighted_score: float = Field(default=0.0, ge=0.0, le=100.0, description="加权总分")
    summary: str = Field(default="", description="总体评价")
    grade: str = Field(default="", description="评级")
    overall_issues: list[str] = Field(default_factory=list, description="所有问题汇总")
    recommendation: str = Field(default="", description="投稿建议")