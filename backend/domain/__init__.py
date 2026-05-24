"""
领域模型层（V1.1 工程加固）

包含论文写作领域的核心概念模型：
- ResearchFeasibilityReport: 研究可行性评估
- JournalProfile: 期刊画像配置
"""

from .research_feasibility import ResearchFeasibilityReport
from .journal_profile import JournalProfile, PRESET_JOURNALS

__all__ = [
    "ResearchFeasibilityReport",
    "JournalProfile",
    "PRESET_JOURNALS",
]