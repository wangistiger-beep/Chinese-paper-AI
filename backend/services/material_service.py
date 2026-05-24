"""
材料服务（V1.1.4 新增）

负责材料上传、解析、写入 EvidenceStore 的全部逻辑。
"""
import logging
import os
from datetime import datetime
from typing import Optional

from core.evidence_store import EvidenceStore, get_evidence_store_for_project, EvidenceType
from core.models import (
    RealLiteratureEvidence, UploadedReferenceEvidence,
    PlatformLogEvidence, CourseEvaluationEvidence,
    StudentFeedbackEvidence, InterviewTextEvidence,
    CourseMaterialEvidence, CaseMaterialEvidence,
)
from repositories.material_repo import MaterialRepository

from providers.literature.crossref_provider import CrossrefProvider
from providers.literature.openalex_provider import OpenAlexProvider, OpenAlexCandidate
from providers.literature.manual_reference_parser import ManualReferenceParser
from providers.literature.doi_list_parser import DoiListParser
from providers.material.csv_data_parser import CsvDataParser
from providers.material.excel_data_parser import ExcelDataParser
from providers.material.text_material_parser import TextMaterialParser

logger = logging.getLogger(__name__)


class MaterialUploadResult:
    """材料上传结果"""

    def __init__(self):
        self.success: bool = False
        self.evidence_ids: list[str] = []
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.parsed_count: int = 0

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "evidence_ids": self.evidence_ids,
            "errors": self.errors,
            "warnings": self.warnings,
            "parsed_count": self.parsed_count,
        }


class MaterialService:
    """材料上传与解析服务"""

    def __init__(self):
        self._crossref = CrossrefProvider()
        self._openalex = OpenAlexProvider()
        self._manual_parser = ManualReferenceParser()
        self._doi_parser = DoiListParser()
        self._csv_parser = CsvDataParser()
        self._excel_parser = ExcelDataParser()
        self._text_parser = TextMaterialParser()

    def get_material_repo(self, project_id: str) -> MaterialRepository:
        return MaterialRepository(project_id)

    def get_store(self, project_id: str) -> EvidenceStore:
        return get_evidence_store_for_project(project_id)

    def list_materials(self, project_id: str) -> list[dict]:
        """列出项目已上传的所有材料"""
        repo = self.get_material_repo(project_id)
        return repo.list_files()

    async def upload_literature_file(
        self, project_id: str, content: bytes, filename: str
    ) -> MaterialUploadResult:
        """上传文献题录文件"""
        result = MaterialUploadResult()
        repo = self.get_material_repo(project_id)
        store = self.get_store(project_id)

        filepath = repo.save_file(content, filename)

        text = content.decode("utf-8-sig") if isinstance(content, bytes) else content
        ext = os.path.splitext(filename)[1].lower()

        if ext == ".csv":
            references = self._doi_parser.parse(text, project_id)
            if not references:
                references = self._manual_parser.parse_text(text, project_id)
        else:
            references = self._manual_parser.parse_text(text, project_id)

        for ref in references:
            ref.source_file = os.path.basename(filepath)
            store.add_evidence(ref)
            result.evidence_ids.append(ref.evidence_id)

        result.parsed_count = len(references)
        result.success = True
        return result

    async def upload_doi_list(
        self, project_id: str, doi_text: str
    ) -> MaterialUploadResult:
        """上传 DOI 列表"""
        result = MaterialUploadResult()
        store = self.get_store(project_id)

        references = self._doi_parser.parse(doi_text, project_id)
        if not references:
            result.errors.append("未识别到有效 DOI")
            return result

        for ref in references:
            doi = ref.doi
            verified = await self._crossref.verify_doi(doi)
            if verified:
                verified.project_id = project_id
                store.add_evidence(verified)
                result.evidence_ids.append(verified.evidence_id)
            else:
                ref.verification_status = "pending"
                store.add_evidence(ref)
                result.evidence_ids.append(ref.evidence_id)

        result.parsed_count = len(references)
        result.success = True
        return result

    async def upload_reference_text(
        self, project_id: str, text: str
    ) -> MaterialUploadResult:
        """粘贴参考文献文本"""
        result = MaterialUploadResult()
        store = self.get_store(project_id)

        references = self._manual_parser.parse_text(text, project_id)
        if not references:
            result.errors.append("未解析到有效参考文献")
            return result

        for ref in references:
            if ref.doi:
                verified = await self._crossref.verify_doi(ref.doi)
                if verified:
                    verified.project_id = project_id
                    store.add_evidence(verified)
                    result.evidence_ids.append(verified.evidence_id)
                    continue
            ref.verification_status = "needs_check"
            store.add_evidence(ref)
            result.evidence_ids.append(ref.evidence_id)

        result.parsed_count = len(references)
        result.success = True
        return result

    async def search_openalex_candidates(
        self, keywords: list[str], max_results: int = 20
    ) -> list[dict]:
        """OpenAlex 候选文献检索"""
        candidates = await self._openalex.search_by_keywords(keywords, max_results)
        return [c.to_dict() for c in candidates]

    def confirm_openalex_candidate(
        self, project_id: str, candidate: dict
    ) -> str:
        """确认 OpenAlex 候选文献，写入 EvidenceStore"""
        store = self.get_store(project_id)
        evidence = RealLiteratureEvidence(
            project_id=project_id,
            title=candidate.get("title", ""),
            authors=candidate.get("authors", []),
            year=candidate.get("year", 2024),
            doi=candidate.get("doi", ""),
            journal=candidate.get("journal", ""),
            abstract=candidate.get("abstract", ""),
            verification_status="selected",
            is_verified=True,
            parser_name="openalex",
            source_type="real_literature",
            metadata={"openalex_id": candidate.get("openalex_id", "")},
        )
        store.add_evidence(evidence)
        return evidence.evidence_id

    def upload_data_file(
        self, project_id: str, content: bytes, filename: str, data_type: str = "platform_log"
    ) -> MaterialUploadResult:
        """上传数据文件 (CSV/Excel)"""
        result = MaterialUploadResult()
        repo = self.get_material_repo(project_id)
        store = self.get_store(project_id)

        filepath = repo.save_file(content, filename)
        ext = os.path.splitext(filename)[1].lower()

        try:
            if ext in (".xlsx", ".xls"):
                evidence, profile = self._excel_parser.parse(filepath, data_type)
            else:
                evidence, profile = self._csv_parser.parse(content, data_type)

            evidence.project_id = project_id
            evidence.source_file = os.path.basename(filepath)
            store.add_evidence(evidence)
            result.evidence_ids.append(evidence.evidence_id)
            result.parsed_count = 1
            result.success = True
        except Exception as e:
            result.errors.append(f"数据文件解析失败: {e}")

        return result

    def upload_text_material(
        self, project_id: str, content: bytes, filename: str, material_type: str
    ) -> MaterialUploadResult:
        """上传文本材料 (课程材料/案例材料/访谈文本/学生反馈)"""
        result = MaterialUploadResult()
        repo = self.get_material_repo(project_id)
        store = self.get_store(project_id)

        filepath = repo.save_file(content, filename)

        try:
            evidence = self._text_parser.parse(
                content, filepath, material_type, project_id
            )
            evidence.source_file = os.path.basename(filepath)
            evidence.project_id = project_id
            store.add_evidence(evidence)
            result.evidence_ids.append(evidence.evidence_id)
            result.parsed_count = 1
            result.success = True
        except Exception as e:
            result.errors.append(f"文本材料解析失败: {e}")

        return result

    def recheck_project_evidence(self, project_id: str) -> dict:
        """重新检查项目证据链完整性"""
        store = self.get_store(project_id)

        summary = store.get_evidence_summary()
        orphans = store.get_orphan_claims()

        lit_evidence = store.get_evidence_by_type(EvidenceType.LITERATURE)
        verified_lit = [
            ev for ev in lit_evidence
            if getattr(ev, "verification_status", "") in ("verified", "metadata_verified", "selected")
        ]
        needs_check_lit = [
            ev for ev in lit_evidence
            if getattr(ev, "verification_status", "") == "needs_check"
        ]
        mock_lit = [
            ev for ev in lit_evidence
            if getattr(ev, "is_mock", False) or getattr(ev, "verification_status", "") == "mock_direction"
        ]

        data_evidence = store.get_evidence_by_type(EvidenceType.DATA)
        real_data_count = sum(1 for ev in data_evidence if getattr(ev, "is_real", False))

        return {
            "total_evidence": summary.get("total", 0),
            "verified_literature_count": len(verified_lit),
            "needs_check_literature_count": len(needs_check_lit),
            "mock_literature_count": len(mock_lit),
            "real_data_count": real_data_count,
            "orphan_claims": len(orphans),
            "can_export_official": len(verified_lit) >= 8 and len(mock_lit) == 0 and len(orphans) == 0,
        }