"""
精简 Agent（占位）

V1.1.3: 创建最小stub，避免 import 错误。
完整功能将在后续版本中实现。
"""
import logging

logger = logging.getLogger(__name__)


class CondenserAgent:
    """精简 Agent - 根据字数限制压缩论文"""

    def __init__(self):
        pass

    async def condense(self, paper_text: str, target_words: int) -> str:
        """精简论文至目标字数"""
        return paper_text[:target_words] if len(paper_text) > target_words else paper_text