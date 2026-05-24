"""
DOI 列表解析器

输入：用户粘贴的 DOI 列表（每行一个或逗号分隔）
输出：UploadedReferenceEvidence 列表
"""
import logging
import re

from core.models import UploadedReferenceEvidence

logger = logging.getLogger(__name__)

DOI_REGEX = re.compile(r"10\.\d{4,}/[^\s,;]+")


class DoiListParser:
    """DOI 列表解析器"""

    def parse(self, text: str, project_id: str = "") -> list[UploadedReferenceEvidence]:
        """
        解析 DOI 列表

        支持格式：
        - 每行一个 DOI
        - 逗号/分号分隔
        - 带 URL 前缀 (https://doi.org/10.xxx)

        Returns:
            UploadedReferenceEvidence 列表 (verification_status=pending)
        """
        if not text.strip():
            return []

        raw_dois = DOI_REGEX.findall(text)
        cleaned = [d.rstrip(".],;:") for d in raw_dois]
        unique = list(dict.fromkeys(cleaned))

        if not unique:
            return []

        references = []
        for doi in unique:
            ref = UploadedReferenceEvidence(
                project_id=project_id,
                doi=doi,
                raw_text=f"DOI: {doi}",
                verification_status="pending",
                is_publishable=False,
                parser_name="doi_list_parser",
                source_type="uploaded_reference",
            )
            references.append(ref)

        logger.info(f"DOI 列表解析: {len(unique)} 个有效 DOI")
        return references