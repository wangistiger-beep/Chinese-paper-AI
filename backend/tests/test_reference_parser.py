"""
V1.1.4 文献解析器测试
"""
import pytest

from providers.literature.manual_reference_parser import ManualReferenceParser
from providers.literature.doi_list_parser import DoiListParser


class TestManualReferenceParser:
    """手工参考文献解析器"""

    def test_parse_single_reference(self):
        parser = ManualReferenceParser()
        text = "张三, 李四. 数字化转型对企业绩效的影响[J]. 管理世界, 2024, 40(3): 100-115."
        refs = parser.parse_text(text, "test-proj")

        assert len(refs) == 1
        assert refs[0].verification_status == "needs_check"
        assert refs[0].is_publishable is False
        assert refs[0].parser_name == "manual_reference_parser"

    def test_parse_reference_with_doi(self):
        parser = ManualReferenceParser()
        text = "Wang L. Digital Transformation in Education[J]. Education Journal, 2023. DOI: 10.1234/test.5678"
        refs = parser.parse_text(text, "test-proj")

        assert len(refs) >= 1
        assert refs[0].doi == "10.1234/test.5678"
        assert refs[0].verification_status == "pending"

    def test_parse_multiple_references(self):
        parser = ManualReferenceParser()
        text = (
            "张三. 论文A[J]. 期刊A, 2024.\n"
            "李四. 论文B[J]. 期刊B, 2023.\n"
            "王五. 论文C[M]. 出版社C, 2022."
        )
        refs = parser.parse_text(text, "test-proj")

        assert len(refs) <= 3
        for ref in refs:
            assert ref.project_id == "test-proj"
            assert ref.source_type == "uploaded_reference"

    def test_empty_text_returns_empty(self):
        parser = ManualReferenceParser()
        refs = parser.parse_text("   \n  ", "test-proj")
        assert refs == []


class TestDoiListParser:
    """DOI 列表解析器"""

    def test_parse_simple_doi_list(self):
        parser = DoiListParser()
        text = "10.1000/xyz123\n10.1000/abc456\n10.1000/def789"
        refs = parser.parse(text, "test-proj")

        assert len(refs) == 3
        assert refs[0].doi == "10.1000/xyz123"
        assert refs[0].verification_status == "pending"
        assert refs[0].parser_name == "doi_list_parser"

    def test_parse_comma_separated_dois(self):
        parser = DoiListParser()
        text = "10.1000/a, 10.1000/b, 10.1000/c"
        refs = parser.parse(text, "test-proj")

        assert len(refs) == 3

    def test_deduplicate_dois(self):
        parser = DoiListParser()
        text = "10.1000/test\n10.1000/test\n10.1000/test"
        refs = parser.parse(text, "test-proj")

        assert len(refs) == 1
        assert refs[0].doi == "10.1000/test"

    def test_no_valid_doi_returns_empty(self):
        parser = DoiListParser()
        refs = parser.parse("这不是DOI", "test-proj")
        assert refs == []

    def test_url_prefixed_doi(self):
        parser = DoiListParser()
        text = "https://doi.org/10.1000/test123"
        refs = parser.parse(text, "test-proj")

        assert len(refs) == 1
        assert refs[0].doi == "10.1000/test123"