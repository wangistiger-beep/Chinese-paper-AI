"""
自动驾驶API - 论文自动生成流程与实时进度推送
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import AsyncGenerator

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from core.config import PaperState
from core.models import AutopilotProgress
from core.workflow_engine import get_workflow_engine
from services.workflow_service import get_workflow_service, WorkflowTransitionError

from agents.autopilot_runner import AutopilotRunner

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/autopilot", tags=["自动驾驶"])

_RUNNER = AutopilotRunner()

# SSE 事件队列：project_id -> asyncio.Queue
_event_queues: dict[str, asyncio.Queue] = {}

# 当前运行的自动驾驶任务
_running_tasks: dict[str, asyncio.Task] = {}


async def _publish_event(project_id: str, progress: AutopilotProgress) -> None:
    """向SSE队列发布进度事件"""
    q = _event_queues.get(project_id)
    if q:
        event_data = json.dumps(
            progress.model_dump(mode="json"), ensure_ascii=False
        )
        await q.put(event_data)


@router.post("/{project_id}/start")
async def start_autopilot(project_id: str):
    """启动自动驾驶流程"""
    workflow_svc = get_workflow_service()

    try:
        project = workflow_svc.get_project(project_id)
    except Exception:
        raise HTTPException(status_code=404, detail="项目不存在")

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    try:
        workflow_svc.require_transition(project_id, PaperState.AUTOPILOT_LITERATURE)
    except WorkflowTransitionError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if project_id in _running_tasks:
        raise HTTPException(status_code=409, detail="该项目已在自动驾驶运行中")

    _event_queues[project_id] = asyncio.Queue()
    task = asyncio.create_task(_run_autopilot_background(project, project_id))
    _running_tasks[project_id] = task

    logger.info(f"[{project_id}] 自动驾驶已启动")

    return {
        "success": True,
        "project_id": project_id,
        "state": project.state.value,
        "message": "自动驾驶已启动，可通过 SSE 端点获取实时进度",
        "sse_url": f"/api/autopilot/{project_id}/events",
    }


async def _run_autopilot_background(project, project_id: str) -> None:
    """后台执行自动驾驶pipeline"""
    try:
        async for progress in _RUNNER.run_autopilot(project):
            await _publish_event(project_id, progress)
    except Exception as e:
        logger.error(f"[{project_id}] 自动驾驶异常: {e}")
        project.autopilot_progress.current_state = PaperState.AUTOPILOT_REVISION
        await _publish_event(project_id, project.autopilot_progress)
    finally:
        _running_tasks.pop(project_id, None)
        logger.info(f"[{project_id}] 自动驾驶任务结束")


@router.get("/{project_id}/status")
async def get_autopilot_status(project_id: str):
    """获取当前自动驾驶进度（轮询模式）"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    if not project.autopilot_progress:
        raise HTTPException(
            status_code=404,
            detail="该项目未启动自动驾驶",
        )

    progress = project.autopilot_progress
    is_running = project_id in _running_tasks

    return {
        "project_id": project_id,
        "is_running": is_running,
        "current_state": progress.current_state.value,
        "current_state_label": workflow.get_state_label(progress.current_state),
        "overall_progress": progress.overall_progress,
        "started_at": progress.started_at.isoformat() if progress.started_at else None,
        "estimated_completion": (
            progress.estimated_completion.isoformat()
            if progress.estimated_completion else None
        ),
        "steps": [
            {
                "state": s.state.value,
                "label": s.label,
                "status": s.status,
                "progress_percent": s.progress_percent,
                "message": s.message,
                "started_at": s.started_at.isoformat() if s.started_at else None,
                "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            }
            for s in progress.steps
        ],
    }


@router.get("/{project_id}/events")
async def autopilot_events(project_id: str, request: Request):
    """SSE事件流，实时推送自动驾驶进度"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    if project_id not in _event_queues:
        _event_queues[project_id] = asyncio.Queue()

    q = _event_queues[project_id]

    async def event_generator() -> AsyncGenerator[str, None]:
        """SSE事件生成器"""
        # 先发送一个连接确认事件
        yield f"event: connected\ndata: {json.dumps({'project_id': project_id})}\n\n"

        if project.autopilot_progress:
            init_data = json.dumps(
                project.autopilot_progress.model_dump(mode="json"),
                ensure_ascii=False,
            )
            yield f"event: progress\ndata: {init_data}\n\n"

        try:
            while True:
                if await request.is_disconnected():
                    break

                try:
                    data = await asyncio.wait_for(q.get(), timeout=30.0)
                    yield f"event: progress\ndata: {data}\n\n"
                except asyncio.TimeoutError:
                    yield f"event: heartbeat\ndata: {json.dumps({'timestamp': datetime.now().isoformat()})}\n\n"

                # 检查自动驾驶是否完成
                if project_id not in _running_tasks:
                    yield f"event: completed\ndata: {json.dumps({'message': '自动驾驶已完成', 'state': project.state.value})}\n\n"
                    break
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"SSE异常 [{project_id}]: {e}")
            yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )