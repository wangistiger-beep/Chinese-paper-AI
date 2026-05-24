"""
P1-04 V1.1.3 验证测试：ExportGuard 结构化 BlockInfo

验收标准：
1. 导出被拦截时，返回结构化原因和操作指引
2. 包含 required_materials（缺什么材料）
3. 包含 action_items（怎么补）
4. block_info.to_dict() 返回完整字典
"""

import pytest


class TestExportBlockInfo:
    """ExportBlockInfo 结构化输出"""

    def test_export_block_info_creation(self):
        from services.export_guard import ExportBlockInfo
        info = ExportBlockInfo(
            can_export=False,
            block_reasons=["文献包含模拟候选方向"],
            required_materials=[
                {"material_type": "real_literature", "reason": "需要真实文献"}
            ],
            action_items=["请上传真实文献后再导出"],
        )
        assert info.can_export is False
        assert len(info.block_reasons) == 1
        assert len(info.required_materials) == 1
        assert len(info.action_items) == 1

    def test_export_block_info_to_dict(self):
        from services.export_guard import ExportBlockInfo
        info = ExportBlockInfo(
            can_export=True,
        )
        d = info.to_dict()
        assert d["can_export"] is True
        assert "block_reasons" in d
        assert "required_materials" in d
        assert "action_items" in d

    def test_empty_block_info(self):
        from services.export_guard import ExportBlockInfo
        info = ExportBlockInfo()
        assert info.can_export is False
        assert info.block_reasons == []
        assert info.required_materials == []
        assert info.action_items == []


class TestExportGuardBlockInfo:
    """ExportGuard 生成 BlockInfo"""

    @pytest.fixture
    def guard(self):
        from services.export_guard import ExportGuard
        return ExportGuard()

    @pytest.fixture
    def project(self):
        from core.models import PaperProject
        from datetime import datetime
        return PaperProject(
            id="test-export",
            title="测试论文",
            created_at=datetime.now(),
        )

    def test_block_info_with_mock_literature(self, guard, project):
        from core.evidence_store import EvidenceStore
        from core.models import Evidence

        store = EvidenceStore()
        mock_ev = Evidence(
            source_type="mock_direction",
            title="候选方向文献",
            content="方向描述",
            citation="",
            is_mock_direction=True,
        )
        store.add_evidence(mock_ev)

        block_info = guard.get_export_block_info(project, [], store)

        assert block_info.can_export is False
        assert any("候选方向" in r or "mock" in r.lower() for r in block_info.block_reasons)
        assert any(
            m.get("material_type") == "real_literature"
            for m in block_info.missing_evidence
        )

    def test_block_info_with_mock_data(self, guard, project):
        from core.evidence_store import EvidenceStore
        from core.models import DataEvidence

        store = EvidenceStore()
        fake_data = DataEvidence(
            evidence_id="data-fake",
            title="模拟数据",
            is_real=False,
        )
        store.add_evidence(fake_data)

        block_info = guard.get_export_block_info(project, [], store)

        assert block_info.can_export is False
        assert any(
            m.get("material_type") == "platform_log"
            for m in block_info.required_materials
        )

    def test_block_info_action_items_not_empty(self, guard, project):
        from core.evidence_store import EvidenceStore
        from core.models import Evidence

        store = EvidenceStore()
        mock_ev = Evidence(
            source_type="mock_direction",
            title="候选方向",
            content="方向",
            citation="",
            is_mock_direction=True,
        )
        store.add_evidence(mock_ev)

        block_info = guard.get_export_block_info(project, [], store)

        assert len(block_info.action_items) > 0
        assert any("上传" in a for a in block_info.action_items)

    def test_clean_project_allows_export(self, guard, project):
        from core.evidence_store import EvidenceStore
        from core.models import LiteratureEvidence

        store = EvidenceStore()
        real_ev = LiteratureEvidence(
            evidence_id="lit-real",
            title="真实文献",
            authors=["张三"],
            year=2024,
            verification_status="verified",
            is_mock=False,
            is_verified=True,
        )
        store.add_evidence(real_ev)

        block_info = guard.get_export_block_info(project, [], store)

        assert block_info.can_export is True
        assert block_info.block_reasons == []

    def test_export_guard_old_api_still_works(self, guard, project):
        from core.evidence_store import EvidenceStore
        store = EvidenceStore()
        can, errors, warnings = guard.can_export_official_paper(project, [], store)
        assert isinstance(can, bool)
        assert isinstance(errors, list)
        assert isinstance(warnings, list)