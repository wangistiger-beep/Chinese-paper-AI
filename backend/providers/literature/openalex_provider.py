"""
OpenAlex 文献检索 Provider

根据题目关键词检索候选文献：
- 只返回元数据（title/authors/year/doi/journal/abstract）
- 不下载全文
- 候选结果必须让用户选择后才能进入 LiteratureEvidence
"""
import logging
from typing import Optional

from core.models import RealLiteratureEvidence

logger = logging.getLogger(__name__)


class OpenAlexCandidate:
    """OpenAlex 候选文献"""

    def __init__(
        self,
        openalex_id: str = "",
        title: str = "",
        authors: list[str] | None = None,
        year: int = 2024,
        doi: str = "",
        journal: str = "",
        abstract: str = "",
        cited_by_count: int = 0,
        relevance_score: float = 0.0,
    ):
        self.openalex_id = openalex_id
        self.title = title
        self.authors = authors or []
        self.year = year
        self.doi = doi
        self.journal = journal
        self.abstract = abstract
        self.cited_by_count = cited_by_count
        self.relevance_score = relevance_score

    def to_dict(self) -> dict:
        return {
            "openalex_id": self.openalex_id,
            "title": self.title,
            "authors": self.authors,
            "year": self.year,
            "doi": self.doi,
            "journal": self.journal,
            "abstract": self.abstract,
            "cited_by_count": self.cited_by_count,
            "relevance_score": self.relevance_score,
        }


class OpenAlexProvider:
    """OpenAlex API 文献检索器"""

    def __init__(self, email: str = ""):
        self.email = email
        self.base_url = "https://api.openalex.org/works"

    async def search_by_keywords(
        self, keywords: list[str], max_results: int = 20
    ) -> list[OpenAlexCandidate]:
        """
        按关键词检索候选文献

        Args:
            keywords: 检索关键词列表
            max_results: 最大返回数量

        Returns:
            OpenAlexCandidate 列表（用户选择后转为 RealLiteratureEvidence）
        """
        if not keywords:
            return []

        if not self.email:
            return self._mock_search(keywords, max_results)

        return await self._api_search(keywords, max_results)

    async def _api_search(
        self, keywords: list[str], max_results: int
    ) -> list[OpenAlexCandidate]:
        """真实 API 调用"""
        import aiohttp
        import urllib.parse

        query = " ".join(keywords)
        params = {
            "search": query,
            "per_page": min(max_results, 50),
            "filter": "type:article",
        }
        url = f"{self.base_url}?{urllib.parse.urlencode(params)}"

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=15) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return self._parse_openalex_response(data)
        except Exception as e:
            logger.error(f"OpenAlex API 调用失败: {e}")
        return []

    def _parse_openalex_response(self, data: dict) -> list[OpenAlexCandidate]:
        results = data.get("results", [])
        candidates = []
        for item in results:
            title = item.get("title", "")
            authors_raw = item.get("authorships", [])
            authors = [a.get("author", {}).get("display_name", "") for a in authors_raw]
            year = item.get("publication_year", 2024)
            doi = item.get("doi", "").replace("https://doi.org/", "")
            journal = item.get("primary_location", {}).get("source", {}).get("display_name", "")
            abstract = item.get("abstract_inverted_index", {})
            cited = item.get("cited_by_count", 0)
            relevance = item.get("relevance_score", 0.0)

            abstract_text = ""
            if isinstance(abstract, dict):
                words = sorted(abstract.items(), key=lambda x: x[1][0] if x[1] else 0)
                abstract_text = " ".join(w[0] for w in words)

            candidates.append(OpenAlexCandidate(
                openalex_id=item.get("id", ""),
                title=title,
                authors=authors,
                year=year,
                doi=doi,
                journal=journal,
                abstract=abstract_text[:500],
                cited_by_count= cited,
                relevance_score=relevance,
            ))
        return candidates

    def _mock_search(
        self, keywords: list[str], max_results: int
    ) -> list[OpenAlexCandidate]:
        """Mock 模式：构造虚拟候选结果"""
        import hashlib

        kw = " ".join(keywords)
        seed = int(hashlib.md5(kw.encode()).hexdigest()[:8], 16)
        count = min(max_results, 8)

        mock_templates = [
            "基于「{kw}」的文献计量与知识图谱分析",
            "「{kw}」领域的国际研究热点与前沿演进",
            "{kw}研究：理论框架、方法创新与实践反思",
            "国内「{kw}」研究述评——基于CSSCI期刊的分析",
            "「{kw}」视角下的教学模式重构与实践探索",
            "从「{kw}」到教育数字化转型：路径与挑战",
            "面向「{kw}」的实证研究与理论建构",
            "{kw}研究的新进展：方法、工具与评价",
        ]

        candidates = []
        for i in range(count):
            tmpl_idx = (seed + i) % len(mock_templates)
            candidates.append(OpenAlexCandidate(
                openalex_id=f"W{seed + i:08d}",
                title=mock_templates[tmpl_idx].format(kw=kw),
                authors=[f"学者{(seed + i * 7) % 100}"],
                year=2020 + (seed + i) % 5,
                doi=f"10.{(seed + i) % 10000:04d}/mock.{seed + i:06d}",
                journal="教育研究" if i % 3 == 0 else "高等教育研究" if i % 3 == 1 else "开放教育研究",
                abstract=f"本文围绕「{kw}」展开系统研究，梳理了相关理论基础，提出了分析框架，并结合案例进行了验证。",
                cited_by_count=(seed + i * 13) % 200,
                relevance_score=1.0 - i * 0.08,
            ))
        return candidates