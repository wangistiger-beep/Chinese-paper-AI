"""
统一中间产物管理（V1.1 工程加固）

每个 Artifact 代表一次操作的结果，贯穿整个论文写作流程。
通过 artifact_id 和 parent_artifact_id 构建产物追溯链，
确保每一步都有据可查。
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class ArtifactType(str, Enum):
    """中间产物类型枚举"""
    WIZARD_ANSWERS = "wizard_answers"
    RESEARCH_INTENT = "research_intent"
    PAPER_TYPE_DECISION = "paper_type_decision"
    RESEARCH_PLAN = "research_plan"
    OUTLINE = "outline"
    LITERATURE_SEARCH_RESULT = "literature_search_result"
    LITERATURE_REVIEW = "literature_review"
    DATA_ASSESSMENT = "data_assessment"
    DATA_PLAN = "data_plan"
    CHART_PLAN = "chart_plan"
    SECTION_DRAFT = "section_draft"
    FULL_DRAFT = "full_draft"
    POLISHED_DRAFT = "polished_draft"
    CITATION_CHECK = "citation_check"
    REVIEW_REPORT = "review_report"
    REVISION_LOG = "revision_log"
    FINAL_PAPER = "final_paper"
    QUALITY_REPORT = "quality_report"

    WORKFLOW_CHECKPOINT = "workflow_checkpoint"


class Artifact(BaseModel):
    """统一中间产物模型"""
    artifact_id: str = Field(..., description="产物唯一ID")
    project_id: str = Field(..., description="项目ID")
    run_id: str = Field(default="", description="工作流运行ID")
    artifact_type: ArtifactType = Field(..., description="产物类型")
    version: int = Field(default=1, description="版本号")
    content: dict[str, Any] = Field(default_factory=dict, description="产物内容")
    created_by: str = Field(..., description="创建者: agent_name 或 skill_name")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    parent_artifact_id: Optional[str] = Field(default=None, description="父产物ID, 构建追溯链")
    quality_score: Optional[float] = Field(default=None, description="质量评分 0-100")
    is_mock: bool = Field(default=False, description="是否为mock产出")
    metadata: dict[str, Any] = Field(default_factory=dict, description="扩展元数据")

    @property
    def is_publishable(self) -> bool:
        """mock产物不可发布"""
        return not self.is_mock

    @property
    def type_label(self) -> str:
        """产物类型的可读标签"""
        labels: dict[ArtifactType, str] = {
            ArtifactType.WIZARD_ANSWERS: "向导回答",
            ArtifactType.RESEARCH_INTENT: "研究意图",
            ArtifactType.PAPER_TYPE_DECISION: "论文类型决策",
            ArtifactType.RESEARCH_PLAN: "研究计划",
            ArtifactType.OUTLINE: "大纲",
            ArtifactType.LITERATURE_SEARCH_RESULT: "文献检索结果",
            ArtifactType.LITERATURE_REVIEW: "文献综述",
            ArtifactType.DATA_ASSESSMENT: "数据评估",
            ArtifactType.DATA_PLAN: "数据采集方案",
            ArtifactType.CHART_PLAN: "图表规划",
            ArtifactType.SECTION_DRAFT: "章节初稿",
            ArtifactType.FULL_DRAFT: "全文初稿",
            ArtifactType.POLISHED_DRAFT: "润色稿",
            ArtifactType.CITATION_CHECK: "引用校验",
            ArtifactType.REVIEW_REPORT: "审稿报告",
            ArtifactType.REVISION_LOG: "修订日志",
            ArtifactType.FINAL_PAPER: "终稿",
            ArtifactType.QUALITY_REPORT: "质量报告",
            ArtifactType.WORKFLOW_CHECKPOINT: "工作流检查点",
        }
        return labels.get(self.artifact_type, self.artifact_type.value)

    def model_dump_safe(self, **kwargs: Any) -> dict[str, Any]:
        """安全序列化, 将 datetime 转为 iso 格式字符串"""
        data = self.model_dump(**kwargs)
        data["created_at"] = self.created_at.isoformat()
        return data