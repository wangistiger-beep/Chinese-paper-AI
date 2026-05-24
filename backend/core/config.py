"""
系统配置模块

管理项目全局配置，包括：
- 存储路径、LLM API 配置
- 论文类型枚举、状态机状态枚举
- 各 Skill 的独立配置参数
"""

import os
from enum import Enum
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

# ==================== 论文类型枚举 ====================


class PaperType(str, Enum):
    """中文期刊论文类型"""
    TEACHING_REFORM = "teaching_reform"
    EMPIRICAL = "empirical"
    CASE_STUDY = "case_study"
    GROUNDED_THEORY = "grounded_theory"
    LITERATURE_REVIEW = "literature_review"
    MECHANISM_RESEARCH = "mechanism_research"


PAPER_TYPE_LABELS: dict[str, str] = {
    "teaching_reform": "教学改革",
    "empirical": "实证研究",
    "case_study": "案例研究",
    "grounded_theory": "扎根理论",
    "literature_review": "文献综述",
    "mechanism_research": "机制研究",
}


# ==================== 状态机状态枚举 ====================


class PaperState(str, Enum):
    """论文写作流程状态机"""
    START = "start"
    BEGINNER_WIZARD = "beginner_wizard"
    INTENT_PARSED = "intent_parsed"
    PAPER_TYPE_DECIDED = "paper_type_decided"
    RESEARCH_PLAN_GENERATED = "research_plan_generated"
    OUTLINE_GENERATED = "outline_generated"
    USER_OUTLINE_FEEDBACK = "user_outline_feedback"
    OUTLINE_CONFIRMED = "outline_confirmed"
    AUTOPILOT_LITERATURE = "autopilot_literature"
    AUTOPILOT_DATA_PLAN = "autopilot_data_plan"
    AUTOPILOT_ANALYSIS = "autopilot_analysis"
    AUTOPILOT_CHARTS = "autopilot_charts"
    AUTOPILOT_WRITING = "autopilot_writing"
    AUTOPILOT_POLISHING = "autopilot_polishing"
    AUTOPILOT_CITATION_CHECK = "autopilot_citation_check"
    AUTOPILOT_REVIEW = "autopilot_review"
    AUTOPILOT_REVISION = "autopilot_revision"
    EXPORT_READY = "export_ready"


# 用户可见的状态列表（隐藏内部中间态）
USER_VISIBLE_STATES: list[PaperState] = [
    PaperState.BEGINNER_WIZARD,
    PaperState.OUTLINE_GENERATED,
    PaperState.USER_OUTLINE_FEEDBACK,
    PaperState.OUTLINE_CONFIRMED,
    PaperState.AUTOPILOT_LITERATURE,
    PaperState.AUTOPILOT_WRITING,
    PaperState.AUTOPILOT_POLISHING,
    PaperState.AUTOPILOT_REVIEW,
    PaperState.AUTOPILOT_REVISION,
    PaperState.EXPORT_READY,
]

# 自动驾驶阶段状态列表
AUTOPILOT_STATES: list[PaperState] = [
    PaperState.AUTOPILOT_LITERATURE,
    PaperState.AUTOPILOT_DATA_PLAN,
    PaperState.AUTOPILOT_ANALYSIS,
    PaperState.AUTOPILOT_CHARTS,
    PaperState.AUTOPILOT_WRITING,
    PaperState.AUTOPILOT_POLISHING,
    PaperState.AUTOPILOT_CITATION_CHECK,
    PaperState.AUTOPILOT_REVIEW,
    PaperState.AUTOPILOT_REVISION,
]


# ==================== LLM 模型配置 ====================


@dataclass
class LLMConfig:
    """LLM API 配置，兼容 OpenAI 接口"""
    api_base: str = "https://api.openai.com/v1"
    api_key: str = ""
    model_map: dict[str, str] = field(default_factory=lambda: {
        "writing": os.getenv("LLM_WRITING_MODEL", "gpt-4o"),
        "analysis": os.getenv("LLM_ANALYSIS_MODEL", "gpt-4o"),
        "polishing": os.getenv("LLM_POLISHING_MODEL", "gpt-4o"),
        "citation": os.getenv("LLM_CITATION_MODEL", "gpt-4o-mini"),
        "default": os.getenv("LLM_DEFAULT_MODEL", "gpt-4o-mini"),
    })
    temperature: float = 0.7
    max_tokens: int = 4096
    timeout: int = 120
    mock_mode: bool = False


# ==================== Skill 配置 ====================


@dataclass
class LiteratureSkillConfig:
    """文献检索 Skill 配置"""
    max_papers: int = 50
    min_year: int = 2018
    search_sources: list[str] = field(default_factory=lambda: ["cnki", "wanfang", "google_scholar"])
    use_local_cache: bool = True


@dataclass
class WritingSkillConfig:
    """论文写作 Skill 配置"""
    default_word_count: int = 8000
    section_min_words: int = 500
    use_academic_style: bool = True
    auto_heading_numbers: bool = True


@dataclass
class PolishingSkillConfig:
    """润色 Skill 配置"""
    check_grammar: bool = True
    check_logic: bool = True
    check_format: bool = True
    target_repetition_rate: float = 0.15


@dataclass
class CitationSkillConfig:
    """引用校验 Skill 配置"""
    validate_doi: bool = True
    check_citation_format: bool = True
    required_style: str = "gb7714"


# ==================== 系统主配置 ====================


@dataclass
class SystemConfig:
    """系统主配置类"""
    # 项目存储路径
    project_root: str = field(default_factory=lambda: os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "projects"
    ))
    temp_dir: str = field(default_factory=lambda: os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "temp"
    ))

    # LLM 配置
    llm: LLMConfig = field(default_factory=LLMConfig)

    # Skill 配置
    literature_skill: LiteratureSkillConfig = field(default_factory=LiteratureSkillConfig)
    writing_skill: WritingSkillConfig = field(default_factory=WritingSkillConfig)
    polishing_skill: PolishingSkillConfig = field(default_factory=PolishingSkillConfig)
    citation_skill: CitationSkillConfig = field(default_factory=CitationSkillConfig)

    # 系统限制
    max_concurrent_projects: int = 10
    max_retry_count: int = 3
    log_level: str = "INFO"

    def __post_init__(self):
        os.makedirs(self.project_root, exist_ok=True)
        os.makedirs(self.temp_dir, exist_ok=True)


# 全局单例
_system_config: Optional[SystemConfig] = None


def get_config() -> SystemConfig:
    """获取系统配置单例"""
    global _system_config
    if _system_config is None:
        _system_config = SystemConfig()
    return _system_config


def reset_config() -> None:
    """重置系统配置（测试用）"""
    global _system_config
    _system_config = None