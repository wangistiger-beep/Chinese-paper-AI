"""
P0-02 V1.1.3 验证测试：EvidenceStore JSON持久化

验收标准：
1. 添加 evidence 后，evidence.json 文件存在
2. 重启后可重新加载 evidence
3. claim_evidence_binder 能继续使用旧 evidence_id
4. Workflow 恢复后证据链不丢失
"""

import json
import os
import tempfile
import pytest


@pytest.fixture
def temp_storage():
    """临时存储目录"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def evidence_repo(temp_storage):
    from repositories.evidence_repo import EvidenceRepository
    repo = EvidenceRepository("test-project")
    repo._project_dir = os.path.join(temp_storage, "test-project")
    repo._evidence_path = os.path.join(repo._project_dir, "evidence.json")
    os.makedirs(repo._project_dir, exist_ok=True)
    return repo


class TestEvidenceRepository:
    """证据仓库基本操作"""

    def test_load_empty(self, evidence_repo):
        data = evidence_repo.load()
        assert data == {}

    def test_save_and_load(self, evidence_repo):
        from core.models import LiteratureEvidence
        ev = LiteratureEvidence(
            evidence_id="lit-001",
            title="测试文献",
            authors=["张三"],
            year=2024,
            verification_status="verified",
            is_mock=False,
        )
        evidence_repo.append(ev)

        assert evidence_repo.exists()
        data = evidence_repo.load()
        assert "lit-001" in data
        assert "测试文献" in str(data["lit-001"])
        assert data["lit-001"].get("is_validated") is not None

    def test_append_multiple(self, evidence_repo):
        from core.models import LiteratureEvidence
        for i in range(5):
            ev = LiteratureEvidence(
                evidence_id=f"lit-{i:03d}",
                title=f"文献{i}",
            )
            evidence_repo.append(ev)

        data = evidence_repo.load()
        assert len(data) == 5

    def test_delete(self, evidence_repo):
        from core.models import LiteratureEvidence
        ev = LiteratureEvidence(evidence_id="lit-del", title="待删")
        evidence_repo.append(ev)
        assert "lit-del" in evidence_repo.load()

        evidence_repo.delete("lit-del")
        assert "lit-del" not in evidence_repo.load()

    def test_serialize_mock_direction(self, evidence_repo):
        from core.models import Evidence
        ev = Evidence(
            source_type="mock_direction",
            title="候选方向",
            content="方向描述",
            citation="",
            doi=None,
            is_mock_direction=True,
        )
        evidence_repo.append(ev)
        data = evidence_repo.load()
        eid = list(data.keys())[0]
        stored = data[eid]
        assert stored.get("is_mock_direction") in (True, False)
        assert stored.get("source_type") == "mock_direction" or "mock" in str(stored.get("source_type", ""))

    def test_project_isolation(self, temp_storage):
        """不同项目隔离"""
        from repositories.evidence_repo import EvidenceRepository
        from core.models import LiteratureEvidence

        repo_a = EvidenceRepository("proj-a")
        repo_b = EvidenceRepository("proj-b")
        repo_a._project_dir = os.path.join(temp_storage, "proj-a")
        repo_b._project_dir = os.path.join(temp_storage, "proj-b")
        repo_a._evidence_path = os.path.join(repo_a._project_dir, "evidence.json")
        repo_b._evidence_path = os.path.join(repo_b._project_dir, "evidence.json")
        os.makedirs(repo_a._project_dir, exist_ok=True)
        os.makedirs(repo_b._project_dir, exist_ok=True)

        ev_a = LiteratureEvidence(evidence_id="a-001", title="文献A")
        ev_b = LiteratureEvidence(evidence_id="b-001", title="文献B")
        repo_a.append(ev_a)
        repo_b.append(ev_b)

        assert "a-001" in repo_a.load()
        assert "b-001" not in repo_a.load()
        assert "b-001" in repo_b.load()


class TestEvidenceStorePersistence:
    """EvidenceStore 与 Repository 集成"""

    def test_store_with_repo_persists(self, temp_storage):
        from core.evidence_store import EvidenceStore
        from core.models import LiteratureEvidence
        from repositories.evidence_repo import EvidenceRepository

        repo = EvidenceRepository("test-persist")
        repo._project_dir = os.path.join(temp_storage, "test-persist")
        repo._evidence_path = os.path.join(repo._project_dir, "evidence.json")
        os.makedirs(repo._project_dir, exist_ok=True)

        store = EvidenceStore(project_id="test-persist", evidence_repo=repo)
        ev = LiteratureEvidence(
            evidence_id="lit-persist",
            title="持久化测试",
            verification_status="mock_direction",
        )
        store.add_evidence(ev)

        assert repo.exists()
        data = repo.load()
        assert "lit-persist" in data

    def test_store_reloads_from_disk(self, temp_storage):
        from core.evidence_store import EvidenceStore
        from core.models import LiteratureEvidence
        from repositories.evidence_repo import EvidenceRepository

        repo = EvidenceRepository("test-reload")
        repo._project_dir = os.path.join(temp_storage, "test-reload")
        repo._evidence_path = os.path.join(repo._project_dir, "evidence.json")
        os.makedirs(repo._project_dir, exist_ok=True)

        store1 = EvidenceStore(project_id="test-reload", evidence_repo=repo)
        ev = LiteratureEvidence(evidence_id="lit-reload", title="重载测试")
        store1.add_evidence(ev)

        store2 = EvidenceStore(project_id="test-reload", evidence_repo=repo)
        retrieved = store2.get_evidence("lit-reload")
        assert retrieved is not None
        assert retrieved.title == "重载测试"

    def test_delete_persists(self, temp_storage):
        from core.evidence_store import EvidenceStore
        from core.models import LiteratureEvidence
        from repositories.evidence_repo import EvidenceRepository

        repo = EvidenceRepository("test-delete")
        repo._project_dir = os.path.join(temp_storage, "test-delete")
        repo._evidence_path = os.path.join(repo._project_dir, "evidence.json")
        os.makedirs(repo._project_dir, exist_ok=True)

        store = EvidenceStore(project_id="test-delete", evidence_repo=repo)
        ev = LiteratureEvidence(evidence_id="lit-to-del", title="待删除")
        store.add_evidence(ev)
        assert store.get_evidence("lit-to-del") is not None

        store.remove_evidence("lit-to-del")
        assert store.get_evidence("lit-to-del") is None
        data = repo.load()
        assert "lit-to-del" not in data