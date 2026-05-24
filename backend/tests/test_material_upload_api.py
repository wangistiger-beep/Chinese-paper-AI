"""
V1.1.4 材料上传 API 测试
直接测试 MaterialService 而非 HTTP endpoint
"""
import io
import pytest

from services.material_service import MaterialService


class TestMaterialUploadAPI:
    """材料上传服务测试"""

    def test_doi_list_parser(self):
        svc = MaterialService()
        result = svc._doi_parser.parse("10.1000/xyz\n10.1000/abc", "test-pid")
        assert len(result) == 2
        assert result[0].doi == "10.1000/xyz"
        assert result[0].parser_name == "doi_list_parser"

    def test_manual_reference_parser(self):
        svc = MaterialService()
        refs = svc._manual_parser.parse_text(
            "张三, 李四. 数字化转型研究[J]. 管理世界, 2024.",
            "test-pid"
        )
        assert len(refs) >= 1
        assert refs[0].project_id == "test-pid"

    def test_upload_data_file_csv(self):
        svc = MaterialService()
        csv_content = b"name,age,score\nAlice,25,85\nBob,30,92"
        result = svc.upload_data_file("test-pid", csv_content, "test.csv", "platform_log")
        assert result.success is True
        assert result.parsed_count == 1

    def test_upload_text_material(self):
        svc = MaterialService()
        content = b"# Course Material Content\n## Objectives\nTest material text here"
        result = svc.upload_text_material(
            "test-pid", content, "course.md", "course_material"
        )
        assert result.success is True
        assert result.parsed_count == 1

    def test_list_materials_returns_list(self):
        svc = MaterialService()
        materials = svc.list_materials("test-pid")
        assert isinstance(materials, list)

    def test_recheck_empty_project(self):
        svc = MaterialService()
        result = svc.recheck_project_evidence("test-pid")
        assert result["can_export_official"] is False
        assert result["verified_literature_count"] == 0