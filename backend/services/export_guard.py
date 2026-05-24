"""
导出拦截器（V1.1.3）

V1.1.3 关键变更：
- 检测 mock_direction 候选文献方向并阻止正式导出
- 区分 Mock 候选方向 与 Mock 数据
- 导出被拦截时给出结构化原因和操作指引
"""
from typing import List, Optional, Tuple

from core.models import PaperProject, Evidence, LiteratureEvidence
from core.evidence_store import EvidenceStore
from core.artifact import Artifact, ArtifactType
from core.exceptions import MockPublishBlockedError


class ExportBlockInfo:
    """导出阻断信息（V1.1.3新增，V1.1.4增强）"""

    def __init__(
        self,
        can_export: bool = False,
        block_reasons: list[str] | None = None,
        missing_evidence: list[dict] | None = None,
        required_materials: list[dict] | None = None,
        action_items: list[str] | None = None,
        upload_targets: list[dict] | None = None,
        recheck_endpoint: str = "",
    ):
        self.can_export = can_export
        self.block_reasons = block_reasons or []
        self.missing_evidence = missing_evidence or []
        self.required_materials = required_materials or []
        self.action_items = action_items or []
        self.upload_targets = upload_targets or []
        self.recheck_endpoint = recheck_endpoint

    def to_dict(self) -> dict:
        return {
            "can_export": self.can_export,
            "block_reasons": self.block_reasons,
            "missing_evidence": self.missing_evidence,
            "required_materials": self.required_materials,
            "action_items": self.action_items,
            "upload_targets": self.upload_targets,
            "recheck_endpoint": self.recheck_endpoint,
        }


class ExportGuard:
    """导出拦截器：判断是否能正式导出 Word/PDF 论文"""

    def __init__(self, evidence_store: Optional[EvidenceStore] = None):
        self.evidence_store = evidence_store or EvidenceStore()

    def can_export_official_paper(
        self, project: PaperProject, artifacts: list[Artifact], evidence_store: Optional[EvidenceStore] = None
    ) -> Tuple[bool, List[str], List[str]]:
        """
        检查能否正式导出论文
        Returns: (can_export, errors, warnings)
        """
        store = evidence_store or self.evidence_store
        errors: list[str] = []
        warnings: list[str] = []

        errors.extend(self._check_mock_artifacts(artifacts))
        errors.extend(self._check_mock_literature(store))
        errors.extend(self._check_mock_directions(store))
        errors.extend(self._check_mock_data(store))
        errors.extend(self._check_evidence_completeness(project, store))
        warnings.extend(self._check_citation_consistency(project, store))

        can_export = len(errors) == 0
        return can_export, errors, warnings

    def get_export_block_info(
        self, project: PaperProject, artifacts: list[Artifact], evidence_store: Optional[EvidenceStore] = None
    ) -> ExportBlockInfo:
        """
        获取导出阻断信息（V1.1.3新增，V1.1.4增强）

        返回结构化的阻断原因、缺失证据清单、上传目标、操作指引，
        供前端展示"为什么不能导出、缺什么、怎么补"。
        """
        store = evidence_store or self.evidence_store
        project_id = getattr(project, "project_id", project.id if hasattr(project, "id") else "")
        block_reasons: list[str] = []
        missing_evidence: list[dict] = []
        required_materials: list[dict] = []
        action_items: list[str] = []
        upload_targets: list[dict] = []

        mock_art_errors = self._check_mock_artifacts(artifacts)
        if mock_art_errors:
            block_reasons.append("存在Mock生成的产物，不能用于正式论文导出")
            action_items.append("请切换到正式模式重新生成论文")

        mock_lit_errors = self._check_mock_literature(store)
        mock_dir_errors = self._check_mock_directions(store)

        verified_lit = self._count_verified_literature(store)
        needs_check_lit = self._count_needs_check_literature(store)
        mock_count = self._count_mock_literature(store)

        if mock_lit_errors or mock_dir_errors or mock_count > 0:
            block_reasons.append("文献仍是模拟候选方向，缺少真实参考文献")
            missing_evidence.append({
                "material_type": "real_literature",
                "current": verified_lit,
                "required": 8,
                "reason": "需要至少8篇真实文献支撑理论基础",
            })
            upload_targets.append({
                "endpoint": f"/api/material/{project_id}/literature/doi",
                "method": "POST",
                "description": "上传DOI列表，自动通过Crossref验证",
            })
            upload_targets.append({
                "endpoint": f"/api/material/{project_id}/literature/reference",
                "method": "POST",
                "description": "粘贴GB/T 7714格式参考文献",
            })
            action_items.append("上传真实文献题录/DOI → 重新验证 → 重新生成文献综述 → 再导出")

        if needs_check_lit > 0:
            block_reasons.append(f"存在 {needs_check_lit} 篇待核实文献，需确认后可正式导出")
            action_items.append("确认或补全待核实文献的元数据")

        mock_data_errors = self._check_mock_data(store)
        real_data_count = self._count_real_data(store)

        if mock_data_errors and real_data_count == 0:
            block_reasons.append("不存在任何真实数据材料，禁止正式导出")
            required_materials.append({
                "material_type": "platform_log",
                "reason": "需要真实数据支撑实证部分",
                "upload_endpoint": f"/api/material/{project_id}/data/file",
                "example": "请上传平台日志CSV、课程评价Excel、访谈文本等真实数据",
            })
            upload_targets.append({
                "endpoint": f"/api/material/{project_id}/data/file",
                "method": "POST",
                "description": "上传CSV/Excel数据文件",
            })
            upload_targets.append({
                "endpoint": f"/api/material/{project_id}/text",
                "method": "POST",
                "description": "上传文本材料（课程材料/访谈文本/案例材料）",
            })
            action_items.append("上传真实数据文件 → 重新运行数据分析 → 再导出")

        evidence_errors = self._check_evidence_completeness(project, store)
        if evidence_errors:
            block_reasons.extend(evidence_errors)
            action_items.append("补充证据支撑后重新检查")

        can_export = len(block_reasons) == 0
        return ExportBlockInfo(
            can_export=can_export,
            block_reasons=block_reasons,
            missing_evidence=missing_evidence,
            required_materials=required_materials,
            action_items=action_items,
            upload_targets=upload_targets,
            recheck_endpoint=f"/api/material/{project_id}/recheck",
        )

    def _count_verified_literature(self, store: EvidenceStore) -> int:
        lit = store.get_evidence_by_type("literature")
        return sum(1 for ev in lit
                   if getattr(ev, "verification_status", "") in ("verified", "metadata_verified", "selected"))

    def _count_needs_check_literature(self, store: EvidenceStore) -> int:
        lit = store.get_evidence_by_type("literature")
        return sum(1 for ev in lit
                   if getattr(ev, "verification_status", "") == "needs_check")

    def _count_mock_literature(self, store: EvidenceStore) -> int:
        lit = store.get_evidence_by_type("literature")
        return sum(1 for ev in lit
                   if getattr(ev, "is_mock", False) or getattr(ev, "verification_status", "") == "mock_direction")

    def _count_real_data(self, store: EvidenceStore) -> int:
        data = store.get_evidence_by_type("data")
        return sum(1 for ev in data if getattr(ev, "is_real", False))

    def _check_mock_artifacts(self, artifacts: list[Artifact]) -> List[str]:
        errors = []
        for art in artifacts:
            if art.is_mock:
                errors.append(
                    f"产物 [{art.artifact_id}]({art.type_label}) 为 Mock 生成，"
                    f"禁止用于正式论文导出。"
                )
        return errors

    def _check_mock_directions(self, store: EvidenceStore) -> List[str]:
        """检测Mock候选文献方向（V1.1.3新增）"""
        errors = []
        all_evidence = store.get_all_evidence()
        for ev in all_evidence:
            if isinstance(ev, Evidence) and getattr(ev, "is_mock_direction", False):
                errors.append(
                    f"文献 \"{ev.title[:40]}\" 为候选方向（非真实文献），禁止正式导出。"
                    f"请补充真实文献题录后再导出。"
                )
            elif isinstance(ev, LiteratureEvidence) and getattr(ev, "verification_status", "") == "mock_direction":
                errors.append(
                    f"文献证据 {getattr(ev, 'evidence_id', '?')} 为候选方向，禁止正式导出。"
                )
        return errors

    def _check_mock_literature(self, store: EvidenceStore) -> List[str]:
        errors = []
        all_evidence = store.get_all_evidence()
        for ev in all_evidence:
            if hasattr(ev, 'is_mock') and ev.is_mock and not getattr(ev, "is_mock_direction", False):
                eid = getattr(ev, 'evidence_id', 'unknown')
                errors.append(f"文献证据 {eid} 为 Mock 数据，禁止正式导出。")
        return errors

    def _check_mock_data(self, store: EvidenceStore) -> List[str]:
        errors = []
        all_evidence = store.get_all_evidence()
        for ev in all_evidence:
            if hasattr(ev, 'is_real') and not ev.is_real:
                eid = getattr(ev, 'evidence_id', 'unknown')
                errors.append(f"数据证据 {eid} 非真实数据，禁止正式导出。")
        return errors

    def _check_evidence_completeness(
        self, project: PaperProject, store: EvidenceStore
    ) -> List[str]:
        errors = []
        orphans = store.get_orphan_claims()
        if orphans:
            errors.append(f"存在 {len(orphans)} 个无证据支撑的论断，请先补充证据后再导出。")
        return errors

    def _check_citation_consistency(
        self, project: PaperProject, store: EvidenceStore
    ) -> List[str]:
        warnings = []
        summary = store.get_evidence_summary()
        if summary.get("mock_count", 0) > 0:
            warnings.append(
                f"证据库中存在 {summary['mock_count']} 条 Mock 数据，正式导出时将被移除。"
            )
        return warnings

    def can_export_test_report(self, artifacts: list[Artifact]) -> bool:
        return True


_guard: Optional[ExportGuard] = None


def get_export_guard() -> ExportGuard:
    global _guard
    if _guard is None:
        from core.evidence_store import get_evidence_store
        _guard = ExportGuard(evidence_store=get_evidence_store())
    return _guard


def reset_export_guard():
    global _guard
    _guard = None