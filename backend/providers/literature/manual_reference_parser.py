"""
手工参考文献解析器

解析用户粘贴的 GB/T 7714 格式文献文本：
- 有 DOI 则用 Crossref 验证
- 无 DOI 则 status=needs_check
- needs_check 可用于草稿，但不能直接支持正式导出
"""
import logging
import re

from core.models import UploadedReferenceEvidence

logger = logging.getLogger(__name__)

DOI_PATTERN = re.compile(r"10\.\d{4,}/[^\s]+")
GB7714_PATTERN = re.compile(
    r"(?P<authors>[^\.]+?)\.\s*"
    r"(?P<title>[^\[]+?)\s*"
    r"\[(?P<type>[A-Z])\]\s*"
    r"(?P<journal>[^,]+?),\s*"
    r"(?P<year>\d{4})(?:,\s*(?P<volume>[^:]+)(?::\s*(?P<pages>[^\.]+))?)?"
)


class ManualReferenceParser:
    """手工参考文献解析器"""

    def parse_text(self, text: str, project_id: str = "") -> list[UploadedReferenceEvidence]:
        """
        解析用户粘贴的参考文献文本

        支持格式：
        - GB/T 7714: 作者. 标题[J]. 期刊, 年份, 卷(期): 页码.
        - 简单: 标题 + DOI

        Returns:
            UploadedReferenceEvidence 列表
        """
        if not text.strip():
            return []

        references: list[UploadedReferenceEvidence] = []
        blocks = self._split_references(text)

        for block in blocks:
            ref = self._parse_single_reference(block, project_id)
            if ref:
                references.append(ref)

        logger.info(f"手工文献解析完成: {len(references)}/{len(blocks)} 条")
        return references

    def parse_doi_text(self, text: str, project_id: str = "") -> list[UploadedReferenceEvidence]:
        """
        从文本中提取 DOI 列表
        """
        dois = DOI_PATTERN.findall(text)
        cleaned = [d.rstrip(".],;") for d in dois]
        unique = list(dict.fromkeys(cleaned))

        references = []
        for doi in unique:
            ref = UploadedReferenceEvidence(
                project_id=project_id,
                doi=doi,
                raw_text=f"DOI: {doi}",
                verification_status="pending",
                parser_name="manual_reference_parser",
                source_type="uploaded_reference",
            )
            references.append(ref)

        return references

    def _split_references(self, text: str) -> list[str]:
        """将文本按文献条目分割"""
        lines = text.strip().split("\n")
        blocks = []
        current = ""
        for line in lines:
            line = line.strip()
            if not line:
                if current:
                    blocks.append(current)
                    current = ""
                continue
            if re.match(r"^\[\d+\]", line) and current:
                blocks.append(current)
                current = line
            else:
                current = f"{current} {line}".strip()
        if current:
            blocks.append(current)
        return blocks

    def _parse_single_reference(
        self, text: str, project_id: str
    ) -> UploadedReferenceEvidence | None:
        doi_match = DOI_PATTERN.search(text)
        doi = doi_match.group(0).rstrip(".],;") if doi_match else ""

        authors = self._extract_authors(text)

        has_gb7714 = bool(GB7714_PATTERN.search(text))
        verification_status = "pending" if doi else "needs_check"

        title = self._extract_title(text)

        return UploadedReferenceEvidence(
            project_id=project_id,
            raw_text=text,
            title=title,
            authors=authors,
            doi=doi,
            verification_status=verification_status,
            is_publishable=bool(doi and has_gb7714),
            parser_name="manual_reference_parser",
            source_type="uploaded_reference",
        )

    def _extract_authors(self, text: str) -> list[str]:
        """提取作者列表"""
        match = re.match(r"^([^\.]+?)\.", text)
        if not match:
            return []
        author_str = match.group(1)
        possible_doi = DOI_PATTERN.search(author_str)
        if possible_doi:
            return []
        parts = re.split(r"[，,;；]", author_str)
        return [p.strip() for p in parts if len(p.strip()) > 1]

    def _extract_title(self, text: str) -> str:
        """尝试提取标题"""
        title_match = re.search(r"\.\s*(.+?)(?:\[[A-Z]\]|\.)", text)
        if title_match:
            title = title_match.group(1).strip()
            if len(title) > 5 and len(title) < 200:
                return title
        return text[:100].strip()