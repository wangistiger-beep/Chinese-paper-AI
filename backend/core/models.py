"""
Pydantic 数据模型

定义系统中所有核心数据结构，包括：
- 向导问答、论文项目、大纲、证据、质量报告、自动驾驶进度
"""

import uuid
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field

from enum import Enum

from .config import PaperType, PaperState


# ==================== 向导问答 ====================


class WizardAnswer(BaseModel):
    """向导单问单答"""
    step_id: str = Field(..., description="向导步骤ID")
    question_id: str = Field(..., description="问题ID")
    answer: str = Field(..., description="用户回答")
    user_comment: Optional[str] = Field(default=None, description="用户补充评论")


class WizardSession(BaseModel):
    """向导会话"""
    session_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    answers: list[WizardAnswer] = Field(default_factory=list)
    current_step: str = Field(default="intro")


# ==================== 论文大纲 ====================


class Section(BaseModel):
    """论文章节"""
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    title: str = Field(..., description="章节标题")
    level: int = Field(default=1, description="标题层级 (1=一级标题)")
    summary: str = Field(default="", description="章节摘要")
    estimated_words: int = Field(default=1000, description="预估字数")
    subsections: list["Section"] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list, description="关联证据ID列表")

    @property
    def total_estimated_words(self) -> int:
        """递归计算章节总预估字数"""
        sub_words = sum(s.total_estimated_words for s in self.subsections)
        return self.estimated_words + sub_words


class ChartPlan(BaseModel):
    """图表规划"""
    chart_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    chart_type: str = Field(..., description="图表类型：table/bar/pie/line/flowchart")
    title: str = Field(..., description="图表标题")
    description: str = Field(default="", description="图表描述")
    section_id: str = Field(default="", description="所属章节ID")


class PaperOutline(BaseModel):
    """论文大纲完整模型"""
    title: str = Field(..., description="论文标题")
    paper_type: PaperType = Field(..., description="论文类型")
    recommended_reason: str = Field(default="", description="推荐此论文类型的理由")
    sections: list[Section] = Field(default_factory=list)
    estimated_charts: list[ChartPlan] = Field(default_factory=list)
    estimated_data_sources: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list, description="潜在风险与不足")
    innovation_points: list[str] = Field(default_factory=list, description="创新点")

    @property
    def total_words(self) -> int:
        """计算总预估字数"""
        return sum(s.total_estimated_words for s in self.sections)

    @property
    def section_count(self) -> int:
        """计算总章节数（含子章节）"""

        def _count(secs: list[Section]) -> int:
            return len(secs) + sum(_count(s.subsections) for s in secs)

        return _count(self.sections)


# ==================== 论文证据 ====================


class Evidence(BaseModel):
    """单条文献证据"""
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    source_type: str = Field(default="manual", description="来源类型：cnki/wanfang/doi/url/manual/mock_direction")
    title: str = Field(default="", description="文献标题")
    authors: list[str] = Field(default_factory=list)
    year: int = Field(default=2024)
    content: str = Field(default="", description="引用内容或摘要")
    citation: str = Field(default="", description="格式化引用文本（GB7714）")
    doi: Optional[str] = Field(default=None)
    url: Optional[str] = Field(default=None)
    keywords: list[str] = Field(default_factory=list)
    section_refs: list[str] = Field(default_factory=list, description="引用此证据的章节ID")
    is_validated: bool = Field(default=False, description="是否已通过引用校验")
    is_mock_direction: bool = Field(default=False, description="是否为Mock候选方向（非正式文献）")


# ==================== 论文事实账本（V2 四类证据模型） ====================


class EvidenceType(str, Enum):
    LITERATURE = "literature"
    DATA = "data"
    USER_INPUT = "user_input"
    GENERATED_CLAIM = "generated_claim"


class EvidenceSource(str, Enum):
    CROSSREF = "crossref"
    SEMANTIC_SCHOLAR = "semantic_scholar"
    USER_UPLOAD = "user_upload"
    MANUAL_ENTRY = "manual_entry"
    MOCK = "mock"
    SYSTEM_GENERATED = "system_generated"


class LiteratureEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.LITERATURE
    source: EvidenceSource = EvidenceSource.MOCK
    title: str = ""
    authors: list[str] = Field(default_factory=list)
    year: int = 2024
    journal: str = ""
    doi: str = ""
    abstract: str = ""
    keywords: list[str] = Field(default_factory=list)
    citation_gb7714: str = ""
    is_verified: bool = False
    is_mock: bool = False
    verification_status: str = "mock_direction"
    quality_score: float = 0.5
    relevance_score: float = 0.5
    candidate_direction: Optional[dict] = Field(default=None, description="候选文献方向（mock模式下使用）")
    section_refs: list[str] = Field(default_factory=list, description="关联章节ID")


class DataEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.DATA
    source: EvidenceSource = EvidenceSource.MOCK
    data_description: str = ""
    data_type: str = ""
    sample_size: Optional[int] = None
    collection_method: str = ""
    is_real: bool = False
    is_mock: bool = False
    file_reference: str = ""
    section_refs: list[str] = Field(default_factory=list, description="关联章节ID")


class UserInputEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.USER_INPUT
    question_id: str = ""
    question_text: str = ""
    user_answer: str = ""
    standardized_answer: str = ""
    section_refs: list[str] = Field(default_factory=list, description="关联章节ID")


class GeneratedClaimEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.GENERATED_CLAIM
    claim: str = ""
    claim_type: str = ""
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    confidence: float = 0.5
    needs_human_check: bool = True
    section_id: str = ""
    section_refs: list[str] = Field(default_factory=list, description="关联章节ID")


# ==================== V1.1.4 真实材料 Evidence 类型 ====================


class RealLiteratureEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.LITERATURE
    source: EvidenceSource = EvidenceSource.USER_UPLOAD
    project_id: str = ""
    source_type: str = "real_literature"
    source_file: str = ""
    parser_name: str = ""
    title: str = ""
    authors: list[str] = Field(default_factory=list)
    year: int = 2024
    journal: str = ""
    doi: str = ""
    abstract: str = ""
    keywords: list[str] = Field(default_factory=list)
    citation_gb7714: str = ""
    verification_status: str = "pending"
    is_verified: bool = False
    is_real: bool = True
    is_mock: bool = False
    is_publishable: bool = True
    created_at: datetime = Field(default_factory=datetime.now)
    metadata: dict[str, Any] = Field(default_factory=dict)
    usable_for_claim_types: list[str] = Field(default_factory=list)
    section_refs: list[str] = Field(default_factory=list)


class UploadedReferenceEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.LITERATURE
    source: EvidenceSource = EvidenceSource.MANUAL_ENTRY
    project_id: str = ""
    source_type: str = "uploaded_reference"
    source_file: str = ""
    parser_name: str = "manual_reference_parser"
    raw_text: str = ""
    title: str = ""
    authors: list[str] = Field(default_factory=list)
    year: int = 2024
    journal: str = ""
    doi: str = ""
    keywords: list[str] = Field(default_factory=list)
    citation_gb7714: str = ""
    verification_status: str = "needs_check"
    is_verified: bool = False
    is_real: bool = True
    is_mock: bool = False
    is_publishable: bool = False
    created_at: datetime = Field(default_factory=datetime.now)
    metadata: dict[str, Any] = Field(default_factory=dict)
    usable_for_claim_types: list[str] = Field(default_factory=list)
    section_refs: list[str] = Field(default_factory=list)


class PlatformLogEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.DATA
    source: EvidenceSource = EvidenceSource.USER_UPLOAD
    project_id: str = ""
    source_type: str = "platform_log"
    source_file: str = ""
    parser_name: str = ""
    data_description: str = ""
    data_type: str = "platform_log"
    row_count: int = 0
    column_names: list[str] = Field(default_factory=list)
    numeric_columns: list[str] = Field(default_factory=list)
    text_columns: list[str] = Field(default_factory=list)
    sample_size: Optional[int] = None
    collection_method: str = ""
    is_real: bool = True
    is_mock: bool = False
    is_publishable: bool = True
    verification_status: str = "pending"
    created_at: datetime = Field(default_factory=datetime.now)
    metadata: dict[str, Any] = Field(default_factory=dict)
    usable_for_claim_types: list[str] = Field(default_factory=list)
    section_refs: list[str] = Field(default_factory=list)


class CourseEvaluationEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.DATA
    source: EvidenceSource = EvidenceSource.USER_UPLOAD
    project_id: str = ""
    source_type: str = "course_evaluation"
    source_file: str = ""
    parser_name: str = ""
    data_description: str = ""
    data_type: str = "course_evaluation"
    row_count: int = 0
    column_names: list[str] = Field(default_factory=list)
    numeric_columns: list[str] = Field(default_factory=list)
    text_columns: list[str] = Field(default_factory=list)
    sample_size: Optional[int] = None
    collection_method: str = ""
    is_real: bool = True
    is_mock: bool = False
    is_publishable: bool = True
    verification_status: str = "pending"
    created_at: datetime = Field(default_factory=datetime.now)
    metadata: dict[str, Any] = Field(default_factory=dict)
    usable_for_claim_types: list[str] = Field(default_factory=list)
    section_refs: list[str] = Field(default_factory=list)


class StudentFeedbackEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.DATA
    source: EvidenceSource = EvidenceSource.USER_UPLOAD
    project_id: str = ""
    source_type: str = "student_feedback"
    source_file: str = ""
    parser_name: str = ""
    data_description: str = ""
    data_type: str = "student_feedback"
    row_count: int = 0
    column_names: list[str] = Field(default_factory=list)
    text_content: str = ""
    sample_size: Optional[int] = None
    collection_method: str = ""
    is_real: bool = True
    is_mock: bool = False
    is_publishable: bool = True
    verification_status: str = "pending"
    created_at: datetime = Field(default_factory=datetime.now)
    metadata: dict[str, Any] = Field(default_factory=dict)
    usable_for_claim_types: list[str] = Field(default_factory=list)
    section_refs: list[str] = Field(default_factory=list)


class InterviewTextEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.DATA
    source: EvidenceSource = EvidenceSource.USER_UPLOAD
    project_id: str = ""
    source_type: str = "interview_text"
    source_file: str = ""
    parser_name: str = ""
    data_description: str = ""
    data_type: str = "interview_text"
    text_content: str = ""
    participant_count: int = 0
    collection_method: str = ""
    is_real: bool = True
    is_mock: bool = False
    is_publishable: bool = True
    verification_status: str = "pending"
    created_at: datetime = Field(default_factory=datetime.now)
    metadata: dict[str, Any] = Field(default_factory=dict)
    usable_for_claim_types: list[str] = Field(default_factory=list)
    section_refs: list[str] = Field(default_factory=list)


class CourseMaterialEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.DATA
    source: EvidenceSource = EvidenceSource.USER_UPLOAD
    project_id: str = ""
    source_type: str = "course_material"
    source_file: str = ""
    parser_name: str = ""
    data_description: str = ""
    data_type: str = "course_material"
    text_content: str = ""
    material_type: str = ""
    collection_method: str = ""
    is_real: bool = True
    is_mock: bool = False
    is_publishable: bool = True
    verification_status: str = "pending"
    created_at: datetime = Field(default_factory=datetime.now)
    metadata: dict[str, Any] = Field(default_factory=dict)
    usable_for_claim_types: list[str] = Field(default_factory=list)
    section_refs: list[str] = Field(default_factory=list)


class CaseMaterialEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    evidence_type: EvidenceType = EvidenceType.DATA
    source: EvidenceSource = EvidenceSource.USER_UPLOAD
    project_id: str = ""
    source_type: str = "case_material"
    source_file: str = ""
    parser_name: str = ""
    data_description: str = ""
    data_type: str = "case_material"
    text_content: str = ""
    case_name: str = ""
    collection_method: str = ""
    is_real: bool = True
    is_mock: bool = False
    is_publishable: bool = True
    verification_status: str = "pending"
    created_at: datetime = Field(default_factory=datetime.now)
    metadata: dict[str, Any] = Field(default_factory=dict)
    usable_for_claim_types: list[str] = Field(default_factory=list)
    section_refs: list[str] = Field(default_factory=list)


class QualityItem(BaseModel):
    """单条质量检查项"""
    check_name: str = Field(..., description="检查项名称")
    passed: bool = Field(..., description="是否通过")
    score: float = Field(default=0.0, description="评分 0-100")
    detail: str = Field(default="", description="详细说明")
    suggestion: Optional[str] = Field(default=None, description="改进建议")


class QualityReport(BaseModel):
    """质量综合报告"""
    report_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    paper_id: str = Field(..., description="所属论文ID")
    stage: str = Field(..., description="检查阶段")
    overall_score: float = Field(default=0.0, description="综合评分 0-100")
    passed: bool = Field(default=False, description="是否通过质量门禁")
    items: list[QualityItem] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    summary: str = Field(default="", description="总体评价摘要")


# ==================== 自动驾驶进度 ====================


class AutopilotStep(BaseModel):
    """自动驾驶单步信息"""
    state: PaperState = Field(..., description="当前步骤状态")
    label: str = Field(..., description="步骤中文名称")
    status: str = Field(default="pending", description="running/completed/pending/failed")
    started_at: Optional[datetime] = Field(default=None)
    completed_at: Optional[datetime] = Field(default=None)
    progress_percent: float = Field(default=0.0, description="当前步骤进度 0-100")
    message: str = Field(default="", description="当前步骤实时信息")


AUTOPILOT_STEP_LABELS: dict[PaperState, str] = {
    PaperState.AUTOPILOT_LITERATURE: "文献检索与筛选",
    PaperState.AUTOPILOT_DATA_PLAN: "数据采集方案制定",
    PaperState.AUTOPILOT_ANALYSIS: "数据分析与处理",
    PaperState.AUTOPILOT_CHARTS: "图表生成",
    PaperState.AUTOPILOT_WRITING: "正文撰写",
    PaperState.AUTOPILOT_POLISHING: "文字润色",
    PaperState.AUTOPILOT_CITATION_CHECK: "引用格式校验",
    PaperState.AUTOPILOT_REVIEW: "综合审查",
    PaperState.AUTOPILOT_REVISION: "修订完善",
}


class AutopilotProgress(BaseModel):
    """自动驾驶整体进度"""
    paper_id: str = Field(..., description="所属论文ID")
    current_state: PaperState = Field(..., description="当前状态")
    steps: list[AutopilotStep] = Field(default_factory=list)
    started_at: Optional[datetime] = Field(default=None)
    estimated_completion: Optional[datetime] = Field(default=None)

    @property
    def overall_progress(self) -> float:
        """计算整体进度百分比"""
        if not self.steps:
            return 0.0
        total_steps = len(self.steps)
        completed_weight = sum(
            s.progress_percent for s in self.steps
        )
        return round(completed_weight / total_steps, 1)

    @classmethod
    def create_default(cls, paper_id: str) -> "AutopilotProgress":
        """创建默认的自动驾驶进度（全步骤初始化为pending）"""
        steps = []
        for state in PaperState:
            if state.value.startswith("autopilot_"):
                steps.append(AutopilotStep(
                    state=state,
                    label=AUTOPILOT_STEP_LABELS.get(state, state.value),
                    status="pending",
                ))
        return cls(
            paper_id=paper_id,
            current_state=PaperState.AUTOPILOT_LITERATURE,
            steps=steps,
            started_at=datetime.now(),
        )


# ==================== 论文项目 ====================


class PaperProject(BaseModel):
    """论文写作项目主模型"""
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    title: str = Field(default="未命名论文", description="论文标题")
    paper_type: Optional[PaperType] = Field(default=None, description="论文类型")
    state: PaperState = Field(default=PaperState.START, description="当前状态")
    wizard_answers: list[WizardAnswer] = Field(default_factory=list)
    outline: Optional[PaperOutline] = Field(default=None, description="论文大纲")
    draft_content: Optional[str] = Field(default=None, description="论文草稿全文")
    evidence_map: dict[str, list[str]] = Field(
        default_factory=dict, description="章节ID → 证据ID 映射"
    )
    quality_reports: list[QualityReport] = Field(default_factory=list)
    autopilot_progress: Optional[AutopilotProgress] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    class Config:
        use_enum_values = False


# ==================== 工作流运行（V1.1 新增） ====================


class WorkflowStepRun(BaseModel):
    """工作流单步运行记录 - 追踪每一步的执行状态"""
    step_id: str = Field(..., description="步骤ID")
    step_name: str = Field(..., description="步骤中文名称")
    step_index: int = Field(..., description="步骤序号")
    status: str = Field(
        default="pending",
        description="执行状态: pending | running | success | failed | skipped",
    )
    input_snapshot: dict[str, Any] = Field(default_factory=dict, description="输入快照")
    output_artifact_id: Optional[str] = Field(default=None, description="输出产物ID")
    artifact_preview: Optional[dict[str, Any]] = Field(default=None, description="产物预览")
    error: Optional[str] = Field(default=None, description="错误信息")
    retry_count: int = Field(default=0, description="已重试次数")
    max_retries: int = Field(default=3, description="最大重试次数")
    started_at: Optional[datetime] = Field(default=None, description="开始时间")
    finished_at: Optional[datetime] = Field(default=None, description="结束时间")
    quality_score: Optional[float] = Field(default=None, description="质量评分")
    risk_flags: list[str] = Field(default_factory=list, description="风险标识")
    message: str = Field(default="", description="步骤执行信息")

    @property
    def is_retryable(self) -> bool:
        """是否还可以重试"""
        return self.status == "failed" and self.retry_count < self.max_retries

    @property
    def duration_seconds(self) -> float | None:
        """步骤耗时（秒）"""
        if self.started_at and self.finished_at:
            return (self.finished_at - self.started_at).total_seconds()
        return None


class WorkflowRun(BaseModel):
    """工作流运行主记录 - 完整跟踪一次论文写作流程"""
    run_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12], description="运行ID")
    project_id: str = Field(..., description="项目ID")
    current_step_index: int = Field(default=0, description="当前步骤索引")
    total_steps: int = Field(default=22, description="总步骤数")
    steps: list[WorkflowStepRun] = Field(default_factory=list, description="步骤列表")
    status: str = Field(
        default="pending",
        description="运行状态: pending | running | paused | completed | failed",
    )
    started_at: Optional[datetime] = Field(default=None, description="开始时间")
    finished_at: Optional[datetime] = Field(default=None, description="结束时间")
    error_log: list[str] = Field(default_factory=list, description="错误日志")

    @property
    def overall_progress(self) -> float:
        """整体进度百分比 0-100"""
        if self.total_steps == 0:
            return 0.0
        completed = sum(
            1 for s in self.steps
            if s.status in ("success", "skipped")
        )
        return round(completed / self.total_steps * 100, 1)

    @property
    def current_step(self) -> WorkflowStepRun | None:
        """当前正在执行的步骤"""
        if 0 <= self.current_step_index < len(self.steps):
            return self.steps[self.current_step_index]
        return None

    def add_step(self, step: WorkflowStepRun) -> None:
        """添加步骤记录"""
        self.steps.append(step)

    def get_failed_steps(self) -> list[WorkflowStepRun]:
        """获取所有失败的步骤"""
        return [s for s in self.steps if s.status == "failed"]


# ==================== 自动驾驶进度（V1.1 增强） ====================

# 更新 AutopilotProgress 模型
# 注意: 原始的 AutopilotProgress 定义在上方，这里通过类装饰器方式重新定义以追加字段。
# 实际使用时 Python 会使用最后定义的版本。

# 移除旧定义中缺少的字段，重新完整定义
# （保持向后兼容，所有原有字段保留）


class AutopilotProgress(BaseModel):
    """自动驾驶整体进度（V1.1 增强版）"""
    paper_id: str = Field(..., description="所属论文ID")
    current_state: PaperState = Field(..., description="当前状态")
    steps: list[AutopilotStep] = Field(default_factory=list)
    started_at: Optional[datetime] = Field(default=None)
    estimated_completion: Optional[datetime] = Field(default=None)
    message: str = Field(default="", description="当前正在做什么")
    why: str = Field(default="", description="为什么要做这个步骤")
    risk_flags: list[str] = Field(default_factory=list, description="当前风险标识")
    artifact_preview: Optional[dict[str, Any]] = Field(
        default=None, description="产出物预览"
    )

    @property
    def overall_progress(self) -> float:
        """计算整体进度百分比"""
        if not self.steps:
            return 0.0
        total_steps = len(self.steps)
        completed_weight = sum(
            s.progress_percent for s in self.steps
        )
        return round(completed_weight / total_steps, 1)

    @classmethod
    def create_default(cls, paper_id: str) -> "AutopilotProgress":
        """创建默认的自动驾驶进度（全步骤初始化为pending）"""
        steps = []
        for state in PaperState:
            if state.value.startswith("autopilot_"):
                steps.append(AutopilotStep(
                    state=state,
                    label=AUTOPILOT_STEP_LABELS.get(state, state.value),
                    status="pending",
                ))
        return cls(
            paper_id=paper_id,
            current_state=PaperState.AUTOPILOT_LITERATURE,
            steps=steps,
            started_at=datetime.now(),
        )