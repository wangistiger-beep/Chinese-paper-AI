"""
Excel 数据解析器

支持 .xlsx 文件解析，生成 DataProfileReport。
"""
import logging
from typing import Optional

from core.models import PlatformLogEvidence, CourseEvaluationEvidence

logger = logging.getLogger(__name__)


class ExcelDataParser:
    """Excel 数据解析器"""

    def parse(
        self, filepath: str, data_type: str = "platform_log"
    ) -> tuple[PlatformLogEvidence | CourseEvaluationEvidence, "DataProfileReport"]:
        """
        解析 Excel 文件

        Args:
            filepath: Excel 文件路径
            data_type: platform_log | course_evaluation | student_feedback

        Returns:
            (Evidence对象, DataProfileReport)
        """
        from providers.material.csv_data_parser import CsvDataParser, DataProfileReport

        try:
            import openpyxl
        except ImportError:
            logger.warning("openpyxl 未安装，使用 CSV fallback")
            return self._fallback(filepath, data_type)

        try:
            wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
            ws = wb.active
            rows_list = list(ws.iter_rows(values_only=True))
            wb.close()

            if not rows_list:
                return PlatformLogEvidence(data_type=data_type), DataProfileReport()

            headers = [str(h) if h else f"col_{i}" for i, h in enumerate(rows_list[0])]
            data_rows = []
            for row in rows_list[1:]:
                data_rows.append({
                    headers[i]: str(v) if v is not None else ""
                    for i, v in enumerate(row)
                })

            import csv
            import io
            output = io.StringIO()
            writer = csv.DictWriter(output, fieldnames=headers)
            writer.writeheader()
            writer.writerows(data_rows)

            csv_parser = CsvDataParser()
            return csv_parser.parse(output.getvalue(), data_type)

        except Exception as e:
            logger.error(f"Excel 解析失败: {e}")
            return self._fallback(filepath, data_type)

    def _fallback(
        self, filepath: str, data_type: str
    ) -> tuple[PlatformLogEvidence | CourseEvaluationEvidence, "DataProfileReport"]:
        from providers.material.csv_data_parser import DataProfileReport

        ev = PlatformLogEvidence(
            data_type=data_type if data_type != "course_evaluation" else data_type,
            source_file=filepath,
            data_description=f"Excel 文件: {filepath}",
            verification_status="pending",
            is_real=True,
        )
        if data_type == "course_evaluation":
            ev = CourseEvaluationEvidence(
                data_type=data_type,
                source_file=filepath,
                data_description=f"Excel 文件: {filepath}",
                verification_status="pending",
                is_real=True,
            )
        return ev, DataProfileReport()