"""
数据画像服务

读取已解析的 DataEvidence/PlatformLogEvidence 等，
生成可用于 Agent 决策的 DataProfileReport。
"""
import logging
from typing import Optional

from core.models import (
    DataEvidence, PlatformLogEvidence, CourseEvaluationEvidence,
    StudentFeedbackEvidence, InterviewTextEvidence,
)
from core.evidence_store import EvidenceStore, EvidenceType

logger = logging.getLogger(__name__)


class DataProfileReport:
    """数据画像报告（轻量版，用于导入）"""

    def __init__(self):
        self.rows: int = 0
        self.columns: list[str] = []
        self.missing_values: dict[str, int] = {}
        self.numeric_columns: list[str] = []
        self.text_columns: list[str] = []
        self.possible_claim_types: list[str] = []
        self.allowed_analysis_types: list[str] = []
        self.forbidden_analysis_types: list[str] = []
        self.privacy_risk_flags: list[str] = []
        self.overall_assessment: str = ""

    def to_dict(self) -> dict:
        return {
            "rows": self.rows,
            "columns": self.columns,
            "missing_values": self.missing_values,
            "numeric_columns": self.numeric_columns,
            "text_columns": self.text_columns,
            "possible_claim_types": self.possible_claim_types,
            "allowed_analysis_types": self.allowed_analysis_types,
            "forbidden_analysis_types": self.forbidden_analysis_types,
            "privacy_risk_flags": self.privacy_risk_flags,
            "overall_assessment": self.overall_assessment,
        }


class DataProfileService:
    """数据画像服务：汇总 EvidenceStore 中的数据材料画像"""

    def profile_dataset(self, evidence: PlatformLogEvidence | CourseEvaluationEvidence) -> DataProfileReport:
        """
        从单个已解析的 Evidence 生成画像报告

        Returns:
            DataProfileReport
        """
        report = DataProfileReport()
        report.rows = getattr(evidence, "row_count", 0)
        report.columns = getattr(evidence, "column_names", [])
        report.numeric_columns = getattr(evidence, "numeric_columns", [])
        report.text_columns = getattr(evidence, "text_columns", [])
        report.possible_claim_types = getattr(evidence, "usable_for_claim_types", [])
        report.allowed_analysis_types = ["descriptive_statistics"] if report.numeric_columns else []

        metadata = getattr(evidence, "metadata", {})
        if isinstance(metadata, dict):
            report.missing_values = metadata.get("missing_values", {})
            report.privacy_risk_flags = metadata.get("privacy_risk_flags", [])

        if not report.numeric_columns:
            report.forbidden_analysis_types = ["regression", "t_test", "anova", "correlation"]
            report.overall_assessment = "无量化数据列，仅可做描述性总结"
        elif report.rows < 30:
            report.forbidden_analysis_types = ["regression", "anova"]
            report.overall_assessment = f"样本量 {report.rows} < 30，仅可做描述性统计"
        else:
            report.overall_assessment = f"可用: 描述性统计。注意: 非量表数据不可做信效度检验"

        return report

    def profile_all(self, store: EvidenceStore) -> list[DataProfileReport]:
        """
        汇总 EvidenceStore 中所有数据类 Evidence 的画像

        Returns:
            DataProfileReport 列表
        """
        reports: list[DataProfileReport] = []
        data_evidence = store.get_evidence_by_type(EvidenceType.DATA)
        for ev in data_evidence:
            if isinstance(ev, (PlatformLogEvidence, CourseEvaluationEvidence)):
                report = self.profile_dataset(ev)
                reports.append(report)
        return reports

    def has_real_data(self, store: EvidenceStore) -> bool:
        evidence_list = store.get_evidence_by_type(EvidenceType.DATA)
        for ev in evidence_list:
            if hasattr(ev, "is_real") and ev.is_real:
                return True
            if hasattr(ev, "is_mock") and not ev.is_mock:
                return True
        return False

    def count_data_materials(self, store: EvidenceStore) -> dict[str, int]:
        counts: dict[str, int] = {}
        evidence_list = store.get_evidence_by_type(EvidenceType.DATA)
        for ev in evidence_list:
            dtype = getattr(ev, "data_type", "unknown")
            counts[dtype] = counts.get(dtype, 0) + 1
        return counts