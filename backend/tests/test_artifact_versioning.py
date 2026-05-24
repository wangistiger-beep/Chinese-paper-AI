"""
测试：Artifact 版本化

验证：
1. Artifact 创建与类型枚举
2. 版本链追溯 (parent_artifact_id)
3. 大纲 v1 → 用户反馈 → 大纲 v2 版本链
4. 正文 v1 → 审稿意见 → 正文 v2 版本链
5. Mock 产物不可发布
6. Artifact 序列化/反序列化
"""
import sys, os, uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_artifact_creation():
    from core.artifact import Artifact, ArtifactType
    art = Artifact(
        artifact_id=f"art_{uuid.uuid4().hex[:8]}",
        project_id="proj-001",
        run_id="run-001",
        artifact_type=ArtifactType.OUTLINE,
        version=1,
        content={"title": "测试大纲", "sections": []},
        created_by="outline_agent",
        quality_score=0.85,
    )
    assert art.artifact_type == ArtifactType.OUTLINE
    assert art.version == 1
    assert art.quality_score == 0.85
    assert art.type_label == "大纲"


def test_artifact_version_chain():
    """大纲 v1 → v2 版本链"""
    from core.artifact import Artifact, ArtifactType

    v1 = Artifact(
        artifact_id="outline_v1",
        project_id="proj-001",
        artifact_type=ArtifactType.OUTLINE,
        version=1, created_by="outline_agent",
        content={"title": "初版大纲"},
    )

    v2 = Artifact(
        artifact_id="outline_v2",
        project_id="proj-001",
        artifact_type=ArtifactType.OUTLINE,
        version=2, created_by="outline_agent",
        content={"title": "修订版大纲"},
        parent_artifact_id="outline_v1",
    )

    assert v1.version == 1
    assert v1.parent_artifact_id is None
    assert v2.version == 2
    assert v2.parent_artifact_id == "outline_v1"


def test_draft_version_chain():
    """正文 v1 → 审稿 → 正文 v2"""
    from core.artifact import Artifact, ArtifactType

    draft_v1 = Artifact(
        artifact_id="draft_v1", project_id="proj-001",
        artifact_type=ArtifactType.FULL_DRAFT,
        version=1, created_by="writer_agent",
        content={"sections": {"引言": "v1内容"}},
    )

    review = Artifact(
        artifact_id="review_001", project_id="proj-001",
        artifact_type=ArtifactType.REVIEW_REPORT,
        version=1, created_by="reviewer_agent",
        content={"suggestions": ["修改引言"]},
        parent_artifact_id="draft_v1",
    )

    draft_v2 = Artifact(
        artifact_id="draft_v2", project_id="proj-001",
        artifact_type=ArtifactType.POLISHED_DRAFT,
        version=2, created_by="writer_agent",
        content={"sections": {"引言": "v2修改后内容"}},
        parent_artifact_id="review_001",
    )

    assert draft_v1.parent_artifact_id is None
    assert review.parent_artifact_id == "draft_v1"
    assert draft_v2.parent_artifact_id == "review_001"


def test_artifact_type_labels():
    from core.artifact import Artifact, ArtifactType
    expected_labels = {
        ArtifactType.WIZARD_ANSWERS: "向导回答",
        ArtifactType.RESEARCH_INTENT: "研究意图",
        ArtifactType.PAPER_TYPE_DECISION: "论文类型决策",
        ArtifactType.OUTLINE: "大纲",
        ArtifactType.LITERATURE_REVIEW: "文献综述",
        ArtifactType.DATA_ASSESSMENT: "数据评估",
        ArtifactType.CHART_PLAN: "图表规划",
        ArtifactType.SECTION_DRAFT: "章节初稿",
        ArtifactType.FULL_DRAFT: "全文初稿",
        ArtifactType.POLISHED_DRAFT: "润色稿",
        ArtifactType.REVIEW_REPORT: "审稿报告",
        ArtifactType.FINAL_PAPER: "终稿",
        ArtifactType.QUALITY_REPORT: "质量报告",
    }
    for atype, label in expected_labels.items():
        art = Artifact(
            artifact_id=f"art_{uuid.uuid4().hex[:8]}",
            project_id="p", artifact_type=atype,
            created_by="test",
        )
        assert art.type_label == label, f"{atype} => expected '{label}', got '{art.type_label}'"


def test_artifact_serialization():
    import json
    from core.artifact import Artifact, ArtifactType

    art = Artifact(
        artifact_id="art_serial", project_id="p",
        artifact_type=ArtifactType.FINAL_PAPER,
        version=1, created_by="writer_agent",
        content={"text": "论文内容"}, quality_score=88.0,
    )
    data = art.model_dump_safe()
    assert data["artifact_id"] == "art_serial"
    assert data["version"] == 1
    assert "created_at" in data
    json_str = json.dumps(data, ensure_ascii=False)
    assert len(json_str) > 0

    restored = Artifact.model_validate(json.loads(json_str))
    assert restored.artifact_id == "art_serial"
    assert restored.version == 1


def test_mock_artifact_blocked():
    from core.artifact import Artifact, ArtifactType
    art = Artifact(
        artifact_id="art_mock", project_id="p",
        artifact_type=ArtifactType.FULL_DRAFT,
        version=1, created_by="writer_agent",
        content={"text": "Mock 生成文本"},
        is_mock=True,
    )
    assert art.is_mock is True
    assert art.is_publishable is False


def test_trace_artifact_chain():
    """构造完整追溯链：意图 → 大纲 → 综述 → 正文 → 审稿 → 终稿"""
    from core.artifact import Artifact, ArtifactType

    chain = [
        Artifact(artifact_id="a_intent", project_id="p", artifact_type=ArtifactType.RESEARCH_INTENT, version=1, created_by="intent_parser"),
        Artifact(artifact_id="a_outline", project_id="p", artifact_type=ArtifactType.OUTLINE, version=1, created_by="outline_agent", parent_artifact_id="a_intent"),
        Artifact(artifact_id="a_lit_review", project_id="p", artifact_type=ArtifactType.LITERATURE_REVIEW, version=1, created_by="literature_agent", parent_artifact_id="a_outline"),
        Artifact(artifact_id="a_draft", project_id="p", artifact_type=ArtifactType.FULL_DRAFT, version=1, created_by="writer_agent", parent_artifact_id="a_lit_review"),
        Artifact(artifact_id="a_review", project_id="p", artifact_type=ArtifactType.REVIEW_REPORT, version=1, created_by="reviewer_agent", parent_artifact_id="a_draft"),
        Artifact(artifact_id="a_final", project_id="p", artifact_type=ArtifactType.FINAL_PAPER, version=2, created_by="writer_agent", parent_artifact_id="a_review"),
    ]

    ids = {a.artifact_id for a in chain}
    assert len(ids) == 6

    for art in chain[1:]:
        assert art.parent_artifact_id in ids


def test_all():
    print("测试 Artifact 版本化...")
    test_artifact_creation()
    test_artifact_version_chain()
    test_draft_version_chain()
    test_artifact_type_labels()
    test_artifact_serialization()
    test_mock_artifact_blocked()
    test_trace_artifact_chain()
    print("✅ 所有 Artifact 版本化测试通过")


if __name__ == "__main__":
    test_all()