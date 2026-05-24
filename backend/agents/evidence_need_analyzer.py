"""
证据需求分析 Agent（V1.1.4 新增）

根据论文主题、类型和当前证据库，分析：
- 需要什么证据
- 缺少什么证据
- 能做什么分析
- 不能做什么分析
"""
import logging
from typing import Optional

from pydantic import BaseModel, Field

from core.evidence_store import EvidenceStore, EvidenceType

logger = logging.getLogger(__name__)


class EvidenceNeedReport(BaseModel):
    project_id: str = ""
    paper_title: str = ""
    paper_type: str = ""

    required_evidence: list[dict] = Field(default_factory=list)
    optional_evidence: list[dict] = Field(default_factory=list)
    current_available_evidence: list[dict] = Field(default_factory=list)
    missing_evidence: list[dict] = Field(default_factory=list)

    allowed_claim_types: list[str] = Field(default_factory=list)
    forbidden_claim_types: list[str] = Field(default_factory=list)

    verified_literature_count: int = 0
    needs_check_literature_count: int = 0
    mock_literature_count: int = 0
    real_data_count: int = 0

    can_start_formal_writing: bool = False
    can_export_official_paper: bool = False
    recommended_next_action: str = ""


class EvidenceNeedAnalyzer:
    """证据需求分析器"""

    def analyze(
        self,
        paper_title: str,
        paper_type: str,
        user_answers: list[dict] | None,
        store: EvidenceStore,
        project_id: str = "",
    ) -> EvidenceNeedReport:
        """
        分析论文对证据的需求

        Args:
            paper_title: 论文标题
            paper_type: 论文类型
            user_answers: 用户向导回答
            store: 证据库
            project_id: 项目ID

        Returns:
            EvidenceNeedReport
        """
        report = EvidenceNeedReport(
            project_id=project_id,
            paper_title=paper_title,
            paper_type=paper_type,
        )

        report.required_evidence = self._determine_required_evidence(paper_title, paper_type)
        report.optional_evidence = self._determine_optional_evidence(paper_title, paper_type)

        report.current_available_evidence = self._collect_available_evidence(store)

        report.verified_literature_count = self._count_verified_literature(store)
        report.needs_check_literature_count = self._count_needs_check_literature(store)
        report.mock_literature_count = self._count_mock_literature(store)
        report.real_data_count = self._count_real_data(store)

        report.missing_evidence = self._determine_missing(report)

        report.allowed_claim_types, report.forbidden_claim_types = self._determine_claims(report, store)

        report.can_start_formal_writing = (
            report.verified_literature_count >= 5 and report.mock_literature_count == 0
        )
        report.can_export_official_paper = (
            report.verified_literature_count >= 8
            and report.mock_literature_count == 0
            and report.needs_check_literature_count == 0
        )

        report.recommended_next_action = self._recommend_action(report)

        return report

    def _determine_required_evidence(
        self, paper_title: str, paper_type: str
    ) -> list[dict]:
        required: list[dict] = []

        if paper_type in ("teaching_reform", "case_study", "grounded_theory"):
            required.append({
                "material_type": "real_literature",
                "min_count": 8,
                "reason": "教学改革/案例研究/扎根理论论文需要真实文献支撑理论基础",
                "upload_endpoint": "/api/material/{project_id}/literature/doi",
            })

        if paper_type == "teaching_reform":
            required.append({
                "material_type": "course_material",
                "min_count": 1,
                "reason": "需要课程实施材料作为改革案例支撑",
                "upload_endpoint": "/api/material/{project_id}/text",
            })
        elif paper_type == "case_study":
            required.append({
                "material_type": "case_material",
                "min_count": 1,
                "reason": "需要案例材料作为研究对象",
                "upload_endpoint": "/api/material/{project_id}/text",
            })
        elif paper_type == "grounded_theory":
            required.append({
                "material_type": "interview_text",
                "min_count": 1,
                "reason": "扎根理论需要访谈文本作为编码素材",
                "upload_endpoint": "/api/material/{project_id}/text",
            })

        return required

    def _determine_optional_evidence(
        self, paper_title: str, paper_type: str
    ) -> list[dict]:
        optional: list[dict] = []

        optional.append({
            "material_type": "platform_log",
            "reason": "如有平台日志，可做使用量描述性统计",
            "upload_endpoint": "/api/material/{project_id}/data/file",
        })

        if paper_type == "teaching_reform":
            optional.append({
                "material_type": "student_feedback",
                "reason": "如有学生反馈，可增强教学改革成效论证",
                "upload_endpoint": "/api/material/{project_id}/text",
            })
            optional.append({
                "material_type": "course_evaluation",
                "reason": "如有课程评价数据，可做满意度分析",
                "upload_endpoint": "/api/material/{project_id}/data/file",
            })

        return optional

    def _collect_available_evidence(self, store: EvidenceStore) -> list[dict]:
        available: list[dict] = []

        lit_evidence = store.get_evidence_by_type(EvidenceType.LITERATURE)
        for ev in lit_evidence:
            available.append({
                "evidence_id": getattr(ev, "evidence_id", ""),
                "type": "literature",
                "title": getattr(ev, "title", "")[:60],
                "verification_status": getattr(ev, "verification_status", ""),
                "is_real": not getattr(ev, "is_mock", True),
            })

        data_evidence = store.get_evidence_by_type(EvidenceType.DATA)
        for ev in data_evidence:
            available.append({
                "evidence_id": getattr(ev, "evidence_id", ""),
                "type": "data",
                "data_type": getattr(ev, "data_type", ""),
                "description": getattr(ev, "data_description", "")[:80],
                "is_real": getattr(ev, "is_real", False),
            })

        return available

    def _determine_missing(self, report: EvidenceNeedReport) -> list[dict]:
        missing: list[dict] = []

        available_types = {ev.get("data_type", ev.get("type", "")) for ev in report.current_available_evidence}

        for req in report.required_evidence:
            mat_type = req.get("material_type", "")
            if mat_type == "real_literature":
                if report.verified_literature_count < req.get("min_count", 8):
                    missing.append({
                        **req,
                        "current_count": report.verified_literature_count,
                    })
            elif mat_type not in available_types:
                missing.append({
                    **req,
                    "current_count": 0,
                })

        return missing

    def _determine_claims(
        self, report: EvidenceNeedReport, store: EvidenceStore
    ) -> tuple[list[str], list[str]]:
        allowed: list[str] = []
        forbidden: list[str] = [
            "不能伪造统计数据",
            "不能写基于XXX份问卷",
            "不能编造实验数据",
            "不能虚构访谈对象",
        ]

        has_platform_log = any(
            getattr(ev, "data_type", "") == "platform_log"
            for ev in store.get_evidence_by_type(EvidenceType.DATA)
        )
        has_student_feedback = any(
            getattr(ev, "data_type", "") == "student_feedback"
            for ev in store.get_evidence_by_type(EvidenceType.DATA)
        )
        has_interview = any(
            getattr(ev, "data_type", "") == "interview_text"
            for ev in store.get_evidence_by_type(EvidenceType.DATA)
        )

        if report.verified_literature_count > 0:
            allowed.append("literature_based_claim")
        else:
            forbidden.append("不能写'已有研究表明'")

        if has_platform_log:
            allowed.append("platform_usage_description")
        else:
            forbidden.append("不能写平台使用人数/登录频次/使用时长")

        if has_student_feedback:
            allowed.append("student_feedback_claim")
        else:
            forbidden.append("不能写学生满意度百分比")

        if has_interview:
            allowed.append("interview_finding")
        else:
            forbidden.append("不能写访谈发现/受访者表示")

        return allowed, forbidden

    def _count_verified_literature(self, store: EvidenceStore) -> int:
        lit = store.get_evidence_by_type(EvidenceType.LITERATURE)
        return sum(
            1 for ev in lit
            if getattr(ev, "verification_status", "") in ("verified", "metadata_verified", "selected")
        )

    def _count_needs_check_literature(self, store: EvidenceStore) -> int:
        lit = store.get_evidence_by_type(EvidenceType.LITERATURE)
        return sum(
            1 for ev in lit
            if getattr(ev, "verification_status", "") == "needs_check"
        )

    def _count_mock_literature(self, store: EvidenceStore) -> int:
        lit = store.get_evidence_by_type(EvidenceType.LITERATURE)
        return sum(
            1 for ev in lit
            if getattr(ev, "is_mock", False) or getattr(ev, "verification_status", "") == "mock_direction"
        )

    def _count_real_data(self, store: EvidenceStore) -> int:
        data = store.get_evidence_by_type(EvidenceType.DATA)
        return sum(1 for ev in data if getattr(ev, "is_real", False))

    def _recommend_action(self, report: EvidenceNeedReport) -> str:
        if report.can_export_official_paper:
            return "证据充足，可正式导出论文"
        if report.can_start_formal_writing:
            return "可开始正式写作，但需补齐 needs_check 文献后再导出"
        if report.missing_evidence:
            first_missing = report.missing_evidence[0].get("material_type", "材料")
            return f"建议先上传{first_missing}，至少需要 {len(report.required_evidence)} 类证据"
        return "建议上传真实文献和数据材料后再开始写作"