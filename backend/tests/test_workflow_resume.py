"""
测试：工作流恢复（Workflow Resume）

验证：
1. WorkflowRun / WorkflowStepRun 的创建和状态管理
2. Checkpoint 保存与加载
3. 从失败步骤恢复
4. 重试机制
"""
import sys
import os
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_workflow_run_creation():
    from core.models import WorkflowRun, WorkflowStepRun
    run = WorkflowRun(
        run_id=f"run_{uuid.uuid4().hex[:8]}",
        project_id="project-001",
        total_steps=22
    )
    assert run.status == "pending"
    assert run.current_step_index == 0
    assert run.total_steps == 22
    assert len(run.steps) == 0


def test_workflow_step_run_creation():
    from core.models import WorkflowRun, WorkflowStepRun
    step = WorkflowStepRun(
        step_id="step_001",
        step_name="文献检索",
        step_index=0,
        max_retries=3
    )
    assert step.status == "pending"
    assert step.retry_count == 0
    assert step.max_retries == 3
    assert not step.is_retryable


def test_step_lifecycle():
    """测试步骤生命周期：pending -> running -> success"""
    from core.models import WorkflowStepRun
    from datetime import datetime

    step = WorkflowStepRun(
        step_id="step_002",
        step_name="数据分析",
        step_index=1,
        max_retries=2
    )

    step.status = "running"
    step.started_at = datetime.now()
    assert step.status == "running"

    step.status = "success"
    step.finished_at = datetime.now()
    step.output_artifact_id = "artifact_001"
    step.quality_score = 0.85
    assert step.status == "success"
    assert step.output_artifact_id is not None


def test_step_failure_and_retry():
    """测试步骤失败与重试"""
    from core.models import WorkflowStepRun

    step = WorkflowStepRun(
        step_id="step_003",
        step_name="写作",
        step_index=2,
        max_retries=3
    )

    step.status = "failed"
    step.error = "LLM调用超时"

    assert step.is_retryable
    step.retry_count += 1

    step.status = "running"
    step.error = None
    assert step.status == "running"
    assert step.retry_count == 1


def test_step_max_retries_exceeded():
    """测试超过最大重试次数"""
    from core.models import WorkflowStepRun

    step = WorkflowStepRun(
        step_id="step_004",
        step_name="图表生成",
        step_index=3,
        max_retries=1
    )

    step.status = "failed"
    step.error = "数据不足"
    assert step.is_retryable is True

    step.retry_count += 1
    assert step.retry_count >= step.max_retries
    assert step.is_retryable is False


def test_autopilot_progress_v11():
    """测试 V1.1 AutopilotProgress 新字段"""
    from core.models import AutopilotProgress, PaperState

    progress = AutopilotProgress(
        paper_id="test-001",
        current_step=5,
        total_steps=22,
        completed_steps=[1, 2, 3, 4],
        current_state=PaperState.AUTOPILOT_WRITING,
        percentage=22.7,
        message="正在撰写文献综述",
        why="为论文提供理论基础和研究背景",
        risk_flags=["文献数量不足"],
        artifact_preview={"type": "literature_review", "evidence_count": 5}
    )
    assert progress.message == "正在撰写文献综述"
    assert progress.why == "为论文提供理论基础和研究背景"
    assert "文献数量不足" in progress.risk_flags
    assert progress.artifact_preview is not None


def test_checkpoint_save_load():
    """测试 checkpoint 保存与加载"""
    import json
    import tempfile
    import asyncio
    from core.models import WorkflowRun, WorkflowStepRun

    run = WorkflowRun(
        run_id=f"run_{uuid.uuid4().hex[:8]}",
        project_id="project-ckpt",
        total_steps=22,
        status="running",
        current_step_index=3
    )

    step = WorkflowStepRun(
        step_id="step_ckpt_001",
        step_name="文献检索",
        step_index=0,
        status="success",
        output_artifact_id="art_001",
        quality_score=0.9
    )
    run.steps.append(step)

    data = run.model_dump(mode="json")
    serialized = json.dumps(data, default=str)
    assert len(serialized) > 0

    restored_data = json.loads(serialized)
    restored = WorkflowRun.model_validate(restored_data)
    assert restored.run_id == run.run_id
    assert restored.status == "running"
    assert len(restored.steps) == 1
    assert restored.steps[0].step_name == "文献检索"


def test_workflow_graph_structure():
    """测试工作流图结构"""
    from workflows.paper_workflow_graph import PaperWorkflowGraph, NODE_DEFINITIONS
    graph = PaperWorkflowGraph()
    assert len(NODE_DEFINITIONS) > 0

    node = graph.get_node("literature_search")
    if node:
        assert "dependencies" in node or "label" in node
    else:
        assert any(
            any("文献" in kw or "literature" in kw
                for kw in [n.get("label", "") for n in NODE_DEFINITIONS.values()])
            for _ in [1]
        )


def test_all():
    print("测试工作流恢复...")
    test_workflow_run_creation()
    test_workflow_step_run_creation()
    test_step_lifecycle()
    test_step_failure_and_retry()
    test_step_max_retries_exceeded()
    test_autopilot_progress_v11()
    test_checkpoint_save_load()
    test_workflow_graph_structure()
    print("✅ 所有工作流恢复测试通过")


if __name__ == "__main__":
    test_all()
