"""
CSV 数据解析器

上传平台日志/问卷/评分数据 CSV，生成 DataProfileReport。
"""
import csv
import io
import logging
from typing import Optional

from core.models import PlatformLogEvidence, CourseEvaluationEvidence

logger = logging.getLogger(__name__)


class DataProfileReport:
    """数据画像报告"""

    def __init__(self):
        self.rows: int = 0
        self.columns: list[str] = []
        self.missing_values: dict[str, int] = {}
        self.numeric_columns: list[str] = []
        self.text_columns: list[str] = []
        self.possible_claim_types: list[str] = []
        self.allowed_analysis_types: list[str] = []
        self.forbidden_analysis_types: list[str] = ["regression", "t_test", "anova", "factor_analysis"]
        self.privacy_risk_flags: list[str] = []
        self.sample_preview: list[dict] = []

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
        }


class CsvDataParser:
    """CSV 数据解析器"""

    def parse(
        self, content: bytes | str, data_type: str = "platform_log"
    ) -> tuple[PlatformLogEvidence | CourseEvaluationEvidence, DataProfileReport]:
        """
        解析 CSV 内容

        Args:
            content: CSV 文件内容（bytes 或 str）
            data_type: platform_log | course_evaluation | student_feedback

        Returns:
            (Evidence对象, DataProfileReport)
        """
        if isinstance(content, bytes):
            text = content.decode("utf-8-sig")
        else:
            text = content

        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)

        if not rows:
            logger.warning("CSV 文件为空")
            empty_ev = PlatformLogEvidence(data_type=data_type)
            return empty_ev, DataProfileReport()

        columns = list(rows[0].keys())
        profile = self._build_profile(rows, columns)

        evidence = self._build_evidence(rows, columns, data_type, profile)
        return evidence, profile

    def _build_profile(
        self, rows: list[dict], columns: list[str]
    ) -> DataProfileReport:
        profile = DataProfileReport()
        profile.rows = len(rows)
        profile.columns = columns
        profile.sample_preview = rows[:3]

        missing: dict[str, int] = {}
        numeric_cols: list[str] = []
        text_cols: list[str] = []

        for col in columns:
            missing_count = sum(1 for r in rows if not r.get(col, "").strip())
            if missing_count > 0:
                missing[col] = missing_count

            sample_values = [r.get(col, "") for r in rows[:min(10, len(rows))]]
            is_numeric = all(
                self._is_numeric(v) for v in sample_values if v.strip()
            )
            if is_numeric and sample_values:
                numeric_cols.append(col)
            else:
                text_cols.append(col)

        profile.missing_values = missing
        profile.numeric_columns = numeric_cols
        profile.text_columns = text_cols

        if numeric_cols:
            profile.possible_claim_types.append("descriptive_statistics")
            profile.allowed_analysis_types.append("descriptive_statistics")
            if profile.rows >= 30:
                profile.possible_claim_types.append("frequency_distribution")

        if text_cols:
            profile.possible_claim_types.append("textual_summary")

        privacy_keywords = ["手机", "电话", "身份证", "学号", "email", "姓名"]
        for col in columns:
            for kw in privacy_keywords:
                if kw.lower() in col.lower():
                    profile.privacy_risk_flags.append(f"列 '{col}' 可能包含隐私数据")

        return profile

    def _is_numeric(self, value: str) -> bool:
        try:
            float(value.strip().replace(",", "").replace("%", ""))
            return True
        except ValueError:
            return False

    def _build_evidence(
        self, rows: list[dict], columns: list[str],
        data_type: str, profile: DataProfileReport,
    ) -> PlatformLogEvidence | CourseEvaluationEvidence:
        common = {
            "data_type": data_type,
            "row_count": profile.rows,
            "column_names": columns,
            "numeric_columns": profile.numeric_columns,
            "text_columns": profile.text_columns,
            "sample_size": profile.rows,
            "data_description": f"{data_type}数据，{profile.rows}行×{len(columns)}列",
            "is_real": True,
            "is_mock": False,
            "verification_status": "parsed",
            "parser_name": "csv_data_parser",
            "metadata": profile.to_dict(),
            "usable_for_claim_types": profile.possible_claim_types,
        }

        if data_type == "course_evaluation":
            return CourseEvaluationEvidence(**common)
        return PlatformLogEvidence(**common)