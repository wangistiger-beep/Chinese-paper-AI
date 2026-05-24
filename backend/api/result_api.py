"""
结果导出API - 论文成品查看、下载与质量报告
"""

import json
import os
import logging
from datetime import datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from core.config import PaperState
from core.workflow_engine import get_workflow_engine
from core.evidence_store import get_evidence_store, get_evidence_store_for_project
from services.export_guard import get_export_guard
from services.workflow_service import get_workflow_service

from agents.quality_agent import QualityAgent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/result", tags=["结果导出"])

_EXPORTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "storage", "exports",
)
os.makedirs(_EXPORTS_DIR, exist_ok=True)

_RESULTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "storage", "results",
)
os.makedirs(_RESULTS_DIR, exist_ok=True)


@router.get("/{project_id}")
async def get_result(project_id: str):
    """获取论文成品信息"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    if project.state not in [PaperState.EXPORT_READY, PaperState.AUTOPILOT_REVISION]:
        raise HTTPException(
            status_code=400,
            detail=f"论文尚未完成，当前状态: {project.state.value}",
        )

    outline = project.outline
    draft = project.draft_content or ""
    word_count = _count_chinese_words(draft)

    export_files = {}
    for filename in os.listdir(_EXPORTS_DIR):
        if filename.startswith(project_id):
            ext = os.path.splitext(filename)[1]
            filepath = os.path.join(_EXPORTS_DIR, filename)
            export_files[ext.lstrip(".")] = {
                "filename": filename,
                "size_kb": round(os.path.getsize(filepath) / 1024, 2),
            }

    quality_reports = project.quality_reports
    latest_report = quality_reports[-1] if quality_reports else None

    evidence_list = _list_evidence_for_project(project_id)

    return {
        "project_id": project_id,
        "title": outline.title if outline else project.title,
        "paper_type": project.paper_type.value if project.paper_type else None,
        "state": project.state.value,
        "word_count": word_count,
        "page_estimate": max(1, word_count // 800),
        "export_files": export_files,
        "has_word": "docx" in export_files,
        "has_markdown": "md" in export_files,
        "quality_summary": {
            "overall_score": latest_report.overall_score if latest_report else 0,
            "passed": latest_report.passed if latest_report else False,
            "summary": latest_report.summary if latest_report else "",
        } if latest_report else None,
        "evidence_count": len(evidence_list),
        "export_status": _get_export_status(project_id, project),
        "created_at": project.created_at.isoformat(),
        "updated_at": project.updated_at.isoformat(),
    }


@router.get("/{project_id}/download/word")
async def download_word(project_id: str):
    """下载Word格式论文"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    # 查找已有导出文件
    for filename in os.listdir(_EXPORTS_DIR):
        if filename.startswith(project_id) and filename.endswith(".docx"):
            filepath = os.path.join(_EXPORTS_DIR, filename)
            title = (project.outline.title if project.outline else "论文").replace("/", "_")
            return FileResponse(
                path=filepath,
                filename=f"{title}.docx",
                media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )

    # 没有现成文件，尝试即时生成
    if not project.draft_content:
        raise HTTPException(status_code=400, detail="论文正文为空，无法导出")

    output_path = os.path.join(_EXPORTS_DIR, f"{project_id}.docx")

    try:
        from skills.word_export_cn import execute as export_word

        outline_dict = project.outline.model_dump(mode="json") if project.outline else {}

        references = ""
        review_report = getattr(project, "_review_report", None)
        if review_report:
            references = getattr(review_report, "formatted_references", "")

        result = await export_word({
            "mock_mode": False,
            "full_text": project.draft_content,
            "outline": outline_dict,
            "formatted_references": references,
            "output_path": output_path,
            "project_id": project_id,
        })

        if result.get("export_status") != "exported":
            raise HTTPException(status_code=500, detail=f"导出失败: {result.get('export_status')}")

        title = (project.outline.title if project.outline else "论文").replace("/", "_")
        return FileResponse(
            path=result["file_path"],
            filename=f"{title}.docx",
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Word导出异常: {e}")
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")


@router.get("/{project_id}/download/markdown")
async def download_markdown(project_id: str):
    """下载Markdown格式论文"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    if not project.draft_content:
        raise HTTPException(status_code=400, detail="论文正文为空，无法导出")

    # 生成Markdown文件
    md_path = os.path.join(_EXPORTS_DIR, f"{project_id}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        if project.outline:
            f.write(f"# {project.outline.title}\n\n")

            paper_type_label = ""
            if project.paper_type:
                from core.config import PAPER_TYPE_LABELS
                paper_type_label = PAPER_TYPE_LABELS.get(project.paper_type.value, "")

            if paper_type_label:
                f.write(f"**论文类型**: {paper_type_label}\n\n")

            if project.outline.recommended_reason:
                f.write(f"**推荐理由**: {project.outline.recommended_reason}\n\n")

            f.write("---\n\n")

        f.write(project.draft_content)

    title = (project.outline.title if project.outline else "论文").replace("/", "_")
    return FileResponse(
        path=md_path,
        filename=f"{title}.md",
        media_type="text/markdown; charset=utf-8",
    )


@router.get("/{project_id}/quality-report")
async def get_quality_report(project_id: str):
    """获取质量报告"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    quality_reports = project.quality_reports

    # 如果没有报告，尝试生成
    if not quality_reports and project.draft_content:
        try:
            quality_agent = QualityAgent()
            report = await quality_agent.generate_final_quality_report(project)
            project.quality_reports.append(report)
            quality_reports = [report]
        except Exception as e:
            logger.warning(f"质量报告生成失败: {e}")

    if not quality_reports:
        raise HTTPException(status_code=404, detail="暂无可用的质量报告")

    latest = quality_reports[-1]

    stage_reports = []
    for r in quality_reports:
        stage_reports.append({
            "stage": r.stage,
            "overall_score": r.overall_score,
            "passed": r.passed,
            "created_at": r.created_at.isoformat() if r.created_at else "",
            "summary": r.summary,
            "item_count": len(r.items),
            "passed_count": sum(1 for i in r.items if i.passed),
        })

    return {
        "project_id": project_id,
        "latest_report": {
            "report_id": latest.report_id,
            "stage": latest.stage,
            "overall_score": latest.overall_score,
            "passed": latest.passed,
            "summary": latest.summary,
            "items": [
                {
                    "check_name": item.check_name,
                    "passed": item.passed,
                    "score": item.score,
                    "detail": item.detail,
                    "suggestion": item.suggestion,
                }
                for item in latest.items
            ],
            "created_at": latest.created_at.isoformat() if latest.created_at else "",
        },
        "all_reports": stage_reports,
        "total_reports": len(quality_reports),
    }


@router.get("/{project_id}/evidence-table")
async def get_evidence_table(project_id: str):
    """获取文献证据表"""
    workflow = get_workflow_engine()
    project = workflow.get_project(project_id)

    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    evidence_list = _list_evidence_for_project(project_id)

    if not evidence_list:
        store = get_evidence_store()
        evidence_list = store.get_all_evidence()

    evidence_table = []
    for ev in evidence_list:
        if isinstance(ev, dict):
            evidence_table.append({
                "evidence_id": ev.get("evidence_id", ""),
                "source_type": ev.get("source_type", ""),
                "title": ev.get("title", ""),
                "authors": ev.get("authors", []),
                "year": ev.get("year", ""),
                "citation": ev.get("citation", ""),
                "doi": ev.get("doi"),
                "keywords": ev.get("keywords", []),
                "is_validated": ev.get("is_validated", False),
                "section_refs": ev.get("section_refs", []),
            })
        else:
            evidence_table.append({
                "evidence_id": ev.evidence_id,
                "source_type": ev.source_type,
                "title": ev.title,
                "authors": ev.authors,
                "year": ev.year,
                "citation": ev.citation,
                "doi": ev.doi,
                "keywords": ev.keywords,
                "is_validated": ev.is_validated,
                "section_refs": ev.section_refs,
            })

    # 关联到章节
    section_evidence_map = project.evidence_map if project.evidence_map else {}

    return {
        "project_id": project_id,
        "total_evidence": len(evidence_table),
        "evidence_list": evidence_table,
        "section_evidence_map": section_evidence_map,
        "outline_sections": [
            {"id": s.id, "title": s.title}
            for s in (project.outline.sections if project.outline else [])
        ] if project.outline else [],
    }


def _get_export_status(project_id: str, project) -> dict:
    """获取导出状态（V1.1.3新增：ExportGuard检查）"""
    try:
        store = get_evidence_store_for_project(project_id)
        guard = get_export_guard()
        block_info = guard.get_export_block_info(project, [], store)
        return block_info.to_dict()
    except Exception as e:
        logger.warning(f"导出状态检查失败: {e}")
        return {
            "can_export": False,
            "block_reasons": [f"导出状态检查失败: {str(e)}"],
            "required_materials": [],
            "action_items": [],
        }


def _list_evidence_for_project(project_id: str) -> list:
    """获取项目关联的文献证据"""
    evidence_path = os.path.join(_RESULTS_DIR, f"{project_id}_evidence.json")
    if os.path.exists(evidence_path):
        with open(evidence_path, "r", encoding="utf-8") as f:
            return json.load(f)

    store = get_evidence_store()
    return store.get_all_evidence()


def _count_chinese_words(text: str) -> int:
    """统计中文字数"""
    import re
    return len(re.findall(r'[\u4e00-\u9fff]', text))