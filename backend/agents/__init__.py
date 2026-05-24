"""
中文期刊论文自动研究与写作系统 - Agent 模块

Agent 层：系统决策与内容生成的智能体集合。

Agent 列表：
- IntentParserAgent     : 意图解析（用户回答→结构化意图）
- BeginnerGuideAgent    : 小小白向导（6组引导问题）
- PaperTypeDecisionAgent: 论文类型决策（有数据→实证，无数据→综述）
- TopJournalOutlineAgent: 大纲生成（5种中文核心期刊模板）
- LiteratureAgent       : 文献检索与综述（模拟文献库 + LLM综述）
- DataAgent             : 数据路径判断（严格禁止无数据写实证）
- ChartAgent            : 图表计划（数据图/理论模型图分类）
- WriterAgent           : 分章节写作（结论绑定evidence_id）
- ReviewerAgent         : 模拟审稿（6维度评分+修改建议）
- QualityAgent          : 综合质量评估（文献+写作+引用）
- AutopilotRunner       : 自动驾驶主控（22步完整pipeline）
"""

from .intent_parser_agent import IntentParserAgent
from .beginner_guide_agent import BeginnerGuideAgent
from .paper_type_agent import PaperTypeDecisionAgent, PaperTypeDecision
from .outline_agent import TopJournalOutlineAgent
from .literature_agent import LiteratureAgent
from .data_agent import DataAgent, DataAssessment
from .chart_agent import ChartAgent
from .writer_agent import WriterAgent
from .reviewer_agent import ReviewerAgent, ReviewResult
from .quality_agent import QualityAgent
from .autopilot_runner import AutopilotRunner

__all__ = [
    "IntentParserAgent",
    "BeginnerGuideAgent",
    "PaperTypeDecisionAgent",
    "PaperTypeDecision",
    "TopJournalOutlineAgent",
    "LiteratureAgent",
    "DataAgent",
    "DataAssessment",
    "ChartAgent",
    "WriterAgent",
    "ReviewerAgent",
    "ReviewResult",
    "QualityAgent",
    "AutopilotRunner",
]