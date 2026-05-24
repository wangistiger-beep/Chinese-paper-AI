"""
证据仓库（V1.1.3 新增）

每个 project 的 evidence 持久化到 storage/projects/{project_id}/evidence.json
支持 Evidence / LiteratureEvidence / DataEvidence / UserInputEvidence / GeneratedClaimEvidence
"""
import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

STORAGE_ROOT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "..",
    "storage",
    "projects",
)


def _get_storage_root() -> str:
    return os.path.abspath(STORAGE_ROOT)


class EvidenceRepository:
    """证据仓库：负责 evidence 的 JSON 持久化"""

    def __init__(self, project_id: str):
        self.project_id = project_id
        self._project_dir = os.path.join(_get_storage_root(), project_id)
        self._evidence_path = os.path.join(self._project_dir, "evidence.json")
        os.makedirs(self._project_dir, exist_ok=True)

    def load(self) -> dict[str, Any]:
        """加载当前项目的所有证据"""
        if not os.path.exists(self._evidence_path):
            logger.info(f"证据文件不存在，返回空: project={self.project_id}")
            return {}
        try:
            with open(self._evidence_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            logger.info(f"证据已加载: project={self.project_id}, count={len(data)}")
            return data
        except Exception as e:
            logger.error(f"证据加载失败: project={self.project_id}, error={e}")
            return {}

    def save(self, evidence_map: dict[str, Any]) -> None:
        """保存当前项目的所有证据"""
        serializable = {}
        for eid, ev in evidence_map.items():
            if isinstance(ev, dict):
                serializable[eid] = ev
            else:
                serializable[eid] = self._serialize_evidence(ev)
        with open(self._evidence_path, "w", encoding="utf-8") as f:
            json.dump(serializable, f, ensure_ascii=False, indent=2)
        logger.info(f"证据已保存: project={self.project_id}, count={len(serializable)}")

    def append(self, evidence: Any) -> None:
        """追加单条证据"""
        data = self.load()
        eid = getattr(evidence, "evidence_id", str(id(evidence)))
        data[eid] = self._serialize_evidence(evidence)
        self.save(data)

    def delete(self, evidence_id: str) -> bool:
        """删除单条证据"""
        data = self.load()
        if evidence_id in data:
            del data[evidence_id]
            self.save(data)
            return True
        return False

    def _serialize_evidence(self, ev: Any) -> dict:
        """将证据对象序列化为可 JSON 存储的字典"""
        return self._fallback_serialize(ev)

    def _fallback_serialize(self, ev: Any) -> dict:
        serialized = {
            "evidence_id": getattr(ev, "evidence_id", ""),
            "evidence_type": getattr(ev, "evidence_type", "literature"),
            "source_type": getattr(ev, "source_type", "") or getattr(ev, "source", ""),
            "source_file": getattr(ev, "source_file", ""),
            "parser_name": getattr(ev, "parser_name", ""),
            "project_id": getattr(ev, "project_id", ""),
            "title": getattr(ev, "title", ""),
            "authors": getattr(ev, "authors", []),
            "year": getattr(ev, "year", 2024),
            "journal": getattr(ev, "journal", ""),
            "doi": getattr(ev, "doi", None),
            "abstract": getattr(ev, "abstract", ""),
            "content": getattr(ev, "content", ""),
            "text_content": getattr(ev, "text_content", ""),
            "data_description": getattr(ev, "data_description", ""),
            "data_type": getattr(ev, "data_type", ""),
            "row_count": getattr(ev, "row_count", 0),
            "column_names": getattr(ev, "column_names", []),
            "sample_size": getattr(ev, "sample_size", None),
            "collection_method": getattr(ev, "collection_method", ""),
            "participant_count": getattr(ev, "participant_count", 0),
            "material_type": getattr(ev, "material_type", ""),
            "case_name": getattr(ev, "case_name", ""),
            "raw_text": getattr(ev, "raw_text", ""),
            "keywords": getattr(ev, "keywords", []),
            "citation": getattr(ev, "citation", "") or getattr(ev, "citation_gb7714", ""),
            "is_validated": getattr(ev, "is_validated", False) or getattr(ev, "is_verified", False),
            "is_mock_direction": getattr(ev, "is_mock_direction", False) or getattr(ev, "is_mock", False),
            "is_real": getattr(ev, "is_real", True),
            "is_publishable": getattr(ev, "is_publishable", True),
            "verification_status": getattr(ev, "verification_status", "pending"),
            "is_mock": getattr(ev, "is_mock", False),
            "metadata": getattr(ev, "metadata", {}),
            "usable_for_claim_types": getattr(ev, "usable_for_claim_types", []),
            "section_refs": getattr(ev, "section_refs", []),
            "evidence_ids": getattr(ev, "evidence_ids", getattr(ev, "supporting_evidence_ids", [])),
        }
        created = getattr(ev, "created_at", None)
        if created is not None:
            serialized["created_at"] = created.isoformat() if hasattr(created, "isoformat") else str(created)
        return serialized

    def exists(self) -> bool:
        return os.path.exists(self._evidence_path)