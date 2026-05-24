"""
材料上传 API（V1.1.4 新增）

POST /api/material/{project_id}/literature/file    - 上传文献题录文件
POST /api/material/{project_id}/literature/doi      - 上传 DOI 列表
POST /api/material/{project_id}/literature/reference - 粘贴参考文献文本
POST /api/material/{project_id}/literature/openalex/search - OpenAlex 候选检索
POST /api/material/{project_id}/literature/openalex/confirm - 确认候选文献
POST /api/material/{project_id}/data/file           - 上传数据文件
POST /api/material/{project_id}/text                - 上传文本材料
GET  /api/material/{project_id}/list                - 查看已上传材料
POST /api/material/{project_id}/recheck             - 重新检查证据链
"""
import logging

from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Query
from services.material_service import MaterialService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/material", tags=["材料上传"])

_material_svc = MaterialService()


@router.get("/{project_id}/list")
async def list_materials(project_id: str):
    """查看已上传材料清单"""
    try:
        materials = _material_svc.list_materials(project_id)
        store = _material_svc.get_store(project_id)
        summary = store.get_evidence_summary()
        return {
            "project_id": project_id,
            "materials": materials,
            "evidence_summary": summary,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/literature/file")
async def upload_literature_file(
    project_id: str,
    file: UploadFile = File(...),
):
    """上传文献题录文件（CSV/TXT，每行一条参考文献）"""
    try:
        content = await file.read()
        result = await _material_svc.upload_literature_file(
            project_id, content, file.filename or "literature.txt"
        )
        return result.to_dict()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/literature/doi")
async def upload_doi_list(
    project_id: str,
    doi_text: str = Form(..., description="DOI 列表（每行一个或逗号分隔）"),
):
    """上传 DOI 列表，自动通过 Crossref 验证"""
    try:
        result = await _material_svc.upload_doi_list(project_id, doi_text)
        return result.to_dict()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/literature/reference")
async def upload_reference_text(
    project_id: str,
    text: str = Form(..., description="GB/T 7714 格式参考文献文本"),
):
    """粘贴参考文献文本，自动解析"""
    try:
        result = await _material_svc.upload_reference_text(project_id, text)
        return result.to_dict()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/literature/openalex/search")
async def search_openalex_candidates(
    project_id: str,
    keywords: str = Form(..., description="检索关键词（逗号分隔）"),
    max_results: int = Form(default=20),
):
    """通过 OpenAlex 检索候选文献"""
    try:
        kw_list = [k.strip() for k in keywords.split(",") if k.strip()]
        candidates = await _material_svc.search_openalex_candidates(kw_list, max_results)
        return {"project_id": project_id, "candidates": candidates, "count": len(candidates)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/literature/openalex/confirm")
async def confirm_openalex_candidate(project_id: str, candidate: dict):
    """确认并保存 OpenAlex 候选文献"""
    try:
        evidence_id = _material_svc.confirm_openalex_candidate(project_id, candidate)
        return {"project_id": project_id, "evidence_id": evidence_id, "success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/data/file")
async def upload_data_file(
    project_id: str,
    file: UploadFile = File(...),
    data_type: str = Form(default="platform_log", description="platform_log | course_evaluation | student_feedback"),
):
    """上传数据文件（CSV/Excel）"""
    try:
        content = await file.read()
        result = _material_svc.upload_data_file(
            project_id, content, file.filename or "data.csv", data_type
        )
        return result.to_dict()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/text")
async def upload_text_material(
    project_id: str,
    file: UploadFile = File(...),
    material_type: str = Form(default="course_material",
        description="course_material | case_material | interview_text | student_feedback"),
):
    """上传文本材料（课程材料/案例材料/访谈文本/学生反馈）"""
    try:
        content = await file.read()
        result = _material_svc.upload_text_material(
            project_id, content, file.filename or "material.txt", material_type
        )
        return result.to_dict()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/recheck")
async def recheck_evidence(project_id: str):
    """重新检查项目证据链完整性"""
    try:
        result = _material_svc.recheck_project_evidence(project_id)
        return {"project_id": project_id, **result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))