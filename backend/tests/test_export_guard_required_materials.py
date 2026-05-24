"""
V1.1.4 ExportGuard 增强测试
"""
import pytest

from services.export_guard import ExportGuard, ExportBlockInfo


class TestExportGuardRequiredMaterials:
    """ExportGuard V1.1.4 增强"""

    def test_block_info_has_new_fields(self):
        block_info = ExportBlockInfo(
            can_export=False,
            block_reasons=["测试原因"],
            missing_evidence=[{"material_type": "real_literature"}],
            required_materials=[{"material_type": "platform_log"}],
            action_items=["上传材料"],
            upload_targets=[{"endpoint": "/test"}],
            recheck_endpoint="/api/material/pid/recheck",
        )

        d = block_info.to_dict()
        assert "missing_evidence" in d
        assert "upload_targets" in d
        assert "recheck_endpoint" in d
        assert d["missing_evidence"][0]["material_type"] == "real_literature"
        assert d["recheck_endpoint"] == "/api/material/pid/recheck"

    def test_guard_detects_mock_literature_with_new_evidence_types(self):
        from core.evidence_store import EvidenceStore
        from core.models import PaperProject, RealLiteratureEvidence

        store = EvidenceStore()

        mock_ev = RealLiteratureEvidence(
            title="Mock文献",
            is_mock=True,
            verification_status="mock_direction",
        )
        store.add_evidence(mock_ev)

        guard = ExportGuard()
        project = PaperProject(id="test", title="Test")
        block_info = guard.get_export_block_info(project, [], store)

        assert block_info.can_export is False
        assert len(block_info.missing_evidence) > 0

    def test_guard_verifies_counts(self):
        from core.evidence_store import EvidenceStore
        from core.models import PaperProject

        store = EvidenceStore()
        guard = ExportGuard()

        verified_count = guard._count_verified_literature(store)
        assert verified_count == 0

        mock_count = guard._count_mock_literature(store)
        assert mock_count == 0

        real_data = guard._count_real_data(store)
        assert real_data == 0

    def test_guard_with_real_evidence_allows_export(self):
        from core.evidence_store import EvidenceStore
        from core.models import PaperProject, RealLiteratureEvidence, PlatformLogEvidence

        store = EvidenceStore()
        for i in range(10):
            ev = RealLiteratureEvidence(
                title=f"真实文献{i}",
                verification_status="verified",
                is_verified=True,
            )
            store.add_evidence(ev)

        guard = ExportGuard()
        project = PaperProject(id="test", title="Test")

        block_info = guard.get_export_block_info(project, [], store)
        assert block_info.can_export is True
        assert len(block_info.block_reasons) == 0