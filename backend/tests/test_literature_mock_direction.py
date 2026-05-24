"""
P0-01 V1.1.3 验证测试：Mock模式不再输出伪造文献

验收标准：
1. Mock 模式不得出现 DOI、卷期页码、完整期刊格式
2. Mock 文献不得进入参考文献列表
3. LiteratureCandidateDirection 模型正常工作
4. ExportGuard 检测到 mock_direction 时禁止正式导出
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestLiteratureCandidateDirection:
    """候选文献方向模型"""

    def test_candidate_direction_creation(self):
        from models.literature import LiteratureCandidateDirection
        d = LiteratureCandidateDirection(
            topic="AI教育研究",
            keywords_cn=["人工智能", "教育"],
            keywords_en=["AI", "education"],
            suggested_databases=["知网", "万方"],
            why_needed="理论支撑",
        )
        assert d.topic == "AI教育研究"
        assert len(d.keywords_cn) == 2
        assert "知网" in d.suggested_databases
        assert d.is_publishable == False

    def test_candidate_direction_format_as_markdown(self):
        from models.literature import LiteratureCandidateDirection
        d = LiteratureCandidateDirection(
            topic="数字化转型研究",
            keywords_cn=["数字化"],
            keywords_en=["digital"],
            suggested_databases=["知网"],
            why_needed="政策背景",
        )
        md = d.format_as_markdown(1)
        assert "候选文献方向 1" in md
        assert "数字化转型研究" in md
        assert "待用户检索并上传真实文献" in md
        # 不应出现 DOI、卷期、页码
        assert "doi" not in md.lower()
        assert "卷" not in md
        assert "期" not in md

    def test_verification_status_enum(self):
        from models.literature import VerificationStatus
        assert VerificationStatus.MOCK_DIRECTION.value == "mock_direction"
        assert VerificationStatus.VERIFIED.value == "verified"


class TestLiteratureAgentMockDirection:
    """LiteratureAgent Mock方向行为"""

    @pytest.fixture
    def mock_router(self):
        router = MagicMock()
        router._config = MagicMock()
        router._config.mock_mode = True
        router.generate = AsyncMock(return_value="文献综述测试文本")
        return router

    @pytest.fixture
    def agent(self, mock_router):
        from agents.literature_agent import LiteratureAgent
        agent = LiteratureAgent()
        agent._router = mock_router
        return agent

    @pytest.mark.asyncio
    async def test_mock_search_returns_directions(self, agent):
        """Mock检索返回候选方向而非假文献"""
        results = await agent.search_literature(
            topic="AI教育",
            keywords=["AI", "教育"],
        )
        assert len(results) > 0
        for ev in results:
            assert ev.is_mock_direction is True
            assert ev.citation == ""  # 无伪造引用
            assert ev.doi is None  # 无伪造DOI
            assert "候选文献方向" in ev.content or ev.source_type == "mock_direction"

    @pytest.mark.asyncio
    async def test_mock_direction_no_fake_citation(self, agent):
        """Mock方向不含GB/T引用格式"""
        results = await agent.search_literature(
            topic="数字化转型",
            keywords=["数字化"],
        )
        for ev in results:
            # 不应包含 [J] 等期刊标记
            assert "[J]" not in ev.citation
            assert "[D]" not in ev.citation
            assert "[M]" not in ev.citation

    @pytest.mark.asyncio
    async def test_search_and_filter_returns_candidate_directions(self, agent):
        """search_and_filter 返回候选方向列表"""
        result = await agent.search_and_filter(
            topic="AI教育",
            keywords=["AI"],
        )
        assert "candidate_directions" in result
        dirs = result["candidate_directions"]
        assert len(dirs) > 0
        for d in dirs:
            assert "direction_id" in d
            assert "topic" in d
            assert "keywords_cn" in d

    @pytest.mark.asyncio
    async def test_execute_mock_mode_output(self, agent):
        """execute 在Mock模式下输出候选方向"""
        from core.contracts import LiteratureReviewInput
        input_data = LiteratureReviewInput(
            project_id="test-lit-mock",
            research_topic="AI教育研究",
            keywords=["AI", "教育"],
            max_papers=5,
            context={"outline": {"title": "AI教育研究", "sections": []}},
        )
        output = await agent.execute(input_data)
        assert output.is_mock_literature is True
        assert len(output.candidate_directions) > 0
        assert output.reference_list == []  # Mock模式下参考文献为空
        assert output.is_publishable is False

    def test_direction_to_evidence(self, agent):
        """候选方向能正确转为Evidence"""
        direction = {
            "topic": "测试主题",
            "keywords_cn": ["K1", "K2"],
            "keywords_en": ["E1", "E2"],
            "databases": ["知网"],
            "why": "测试原因",
        }
        ev = agent._direction_to_evidence(direction)
        assert ev.is_mock_direction is True
        assert ev.title == "测试主题"
        assert ev.citation == ""
        assert ev.doi is None
        assert "候选文献方向" in ev.content


class TestExportGuardMockDirection:
    """ExportGuard 检测 mock_direction"""

    def test_mock_direction_blocks_export(self):
        from core.evidence_store import EvidenceStore
        from core.models import Evidence, PaperProject
        from services.export_guard import ExportGuard

        store = EvidenceStore()
        mock_ev = Evidence(
            source_type="mock_direction",
            title="候选方向: AI教育",
            content="候选文献方向：AI教育研究",
            citation="",
            doi=None,
            is_mock_direction=True,
        )
        store.add_evidence(mock_ev)

        guard = ExportGuard()
        project = PaperProject(
            id="test-proj",
            title="测试论文",
        )
        can_export, errors, warnings = guard.can_export_official_paper(
            project, [], store
        )
        assert can_export is False
        assert any("候选方向" in e or "mock_direction" in e for e in errors)

    def test_export_block_info_for_mock_literature(self):
        from core.evidence_store import EvidenceStore
        from core.models import Evidence, PaperProject
        from services.export_guard import ExportGuard

        store = EvidenceStore()
        mock_ev = Evidence(
            source_type="mock_direction",
            title="候选方向",
            content="方向内容",
            citation="",
            is_mock_direction=True,
        )
        store.add_evidence(mock_ev)

        guard = ExportGuard()
        project = PaperProject(id="test-proj", title="测试")
        block_info = guard.get_export_block_info(project, [], store)

        assert block_info.can_export is False
        assert len(block_info.block_reasons) > 0
        assert len(block_info.action_items) > 0
        # 必须有 real_literature 类型材料要求
        materials = block_info.missing_evidence
        assert any(m.get("material_type") == "real_literature" for m in materials)
        # 必须有操作指引
        assert any("上传" in a for a in block_info.action_items)