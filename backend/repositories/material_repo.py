"""
材料上传仓库（V1.1.4 新增）

管理项目上传的原始材料文件：
storage/projects/{project_id}/materials/
"""
import json
import logging
import os
import shutil
from pathlib import Path
from datetime import datetime
from typing import Any, Optional

logger = logging.getLogger(__name__)

STORAGE_ROOT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "..",
    "storage",
    "projects",
)


class MaterialRepository:
    """材料仓库：管理材料文件存储与清单"""

    def __init__(self, project_id: str):
        self.project_id = project_id
        self._project_dir = os.path.join(os.path.abspath(STORAGE_ROOT), project_id)
        self._materials_dir = os.path.join(self._project_dir, "materials")
        self._manifest_path = os.path.join(self._materials_dir, "manifest.json")
        os.makedirs(self._materials_dir, exist_ok=True)

    def save_file(self, content: bytes, filename: str) -> str:
        """保存材料文件，返回存储路径"""
        safe_name = self._safe_filename(filename)
        filepath = os.path.join(self._materials_dir, safe_name)

        if isinstance(content, str):
            content = content.encode("utf-8")

        with open(filepath, "wb") as f:
            f.write(content)

        self._update_manifest(safe_name, len(content))
        logger.info(f"材料已保存: project={self.project_id}, file={safe_name}")
        return filepath

    def list_files(self) -> list[dict]:
        """列出所有已上传材料"""
        manifest = self._load_manifest()
        files = []
        for name, info in manifest.items():
            filepath = os.path.join(self._materials_dir, name)
            files.append({
                "filename": name,
                "size_bytes": info.get("size", 0),
                "uploaded_at": info.get("uploaded_at", ""),
                "material_type": info.get("material_type", ""),
                "filepath": filepath,
            })
        return files

    def delete_file(self, filename: str) -> bool:
        """删除材料文件"""
        filepath = os.path.join(self._materials_dir, filename)
        if os.path.exists(filepath):
            os.remove(filepath)
            manifest = self._load_manifest()
            manifest.pop(filename, None)
            self._save_manifest(manifest)
            return True
        return False

    def _safe_filename(self, filename: str) -> str:
        name, ext = os.path.splitext(filename)
        safe = "".join(c for c in name if c.isalnum() or c in "_-")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{safe}_{timestamp}{ext}" if safe else f"material_{timestamp}{ext}"

    def _load_manifest(self) -> dict:
        if not os.path.exists(self._manifest_path):
            return {}
        try:
            with open(self._manifest_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_manifest(self, manifest: dict) -> None:
        with open(self._manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)

    def _update_manifest(self, filename: str, size: int, material_type: str = "") -> None:
        manifest = self._load_manifest()
        manifest[filename] = {
            "size": size,
            "uploaded_at": datetime.now().isoformat(),
            "material_type": material_type,
        }
        self._save_manifest(manifest)