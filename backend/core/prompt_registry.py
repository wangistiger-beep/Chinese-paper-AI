"""
提示词注册表 - 所有提示词统一管理，版本化
"""
from dataclasses import dataclass, field
from typing import Dict, Optional, List
import logging

logger = logging.getLogger(__name__)


@dataclass
class Prompt:
    """提示词模型"""
    name: str
    version: str
    content: str
    description: str = ""
    tags: List[str] = field(default_factory=list)


class PromptRegistry:
    """提示词注册表"""

    def __init__(self):
        self._prompts: Dict[str, Prompt] = {}
        self._register_defaults()

    def _register_defaults(self):
        """注册所有默认提示词"""
        # 1. 意图解析提示词
        self.register(
            name="intent_parsing",
            version="1.1",
            description="解析用户研究意图",
            content="""你是一个学术写作助手。请分析用户对以下问题的回答，提取研究意图：
- research_topic（研究主题）
- research_problem（研究问题）
- preferred_style（偏好风格）
- research_subject（研究对象）
- data_condition（数据条件）
- target_journal（目标期刊）
- keywords（关键词）
- constraints（约束条件）

请用JSON格式输出。
""",
            tags=["intent", "wizard", "parsing"]
        )

        # 2. 论文类型决策提示词
        self.register(
            name="paper_type_decision",
            version="1.1",
            description="根据用户回答自动判断论文类型",
            content="""你是一个学术论文专家。请根据用户回答和数据条件，判断最适合的论文类型：
- empirical（实证研究）
- teaching_reform（教学改革）
- case_study（案例研究）
- grounded_theory（扎根理论）
- literature_review（文献综述）

请输出：
- paper_type
- confidence
- reasoning
- alternative_types
- risk_warnings

请用JSON格式输出。
""",
            tags=["paper_type", "decision"]
        )

        # 3. 中文大纲生成提示词
        self.register(
            name="chinese_outline",
            version="1.1",
            description="生成中文高水平期刊风格的大纲",
            content="""你是一个中文期刊论文写作专家。请根据：
- 研究主题
- 论文类型
- 研究问题
- 数据条件

生成符合中文高水平期刊风格的论文大纲。每章包含：
- title（章节标题）
- summary（通俗解释）
- estimated_words（预计字数）
- estimated_charts（预计图表）

请用JSON格式输出。
""",
            tags=["outline", "chinese", "top_journal"]
        )

        # 4. 文献综述提示词
        self.register(
            name="literature_review",
            version="1.1",
            description="根据文献证据库生成综述",
            content="""你是一个文献综述专家。请根据文献证据库中的证据，撰写综述：
- 研究背景
- 核心概念界定
- 相关研究进展
- 研究评述
- 研究缺口

每一个重要论断都必须标注evidence_id。
""",
            tags=["literature", "review", "chinese"]
        )

        # 5. 中文论文润色提示词
        self.register(
            name="chinese_polish",
            version="1.1",
            description="中文论文学术润色",
            content="""你是一个中文论文润色专家。请对以下内容进行润色：
- 用词学术化
- 句式调整
- 逻辑连贯性提升
- 标点符号规范
- 避免口语化表达

请保持原意不变。
""",
            tags=["polish", "chinese", "academic"]
        )

        # 6. 模拟审稿提示词
        self.register(
            name="reviewer_simulation",
            version="1.1",
            description="模拟中文期刊专家审稿",
            content="""你是一位中文期刊审稿专家。请从以下6个维度对论文进行评审：
1. 选题意义
2. 理论基础
3. 研究方法
4. 数据/案例
5. 写作质量
6. 创新贡献

请输出：
- overall_score
- dimension_scores
- comments
- recommendation
- revision_suggestions

请用JSON格式输出。
""",
            tags=["reviewer", "simulation", "chinese"]
        )

        logger.info(f"已注册 {len(self._prompts)} 个默认提示词")

    def register(
        self,
        name: str,
        version: str,
        content: str,
        description: str = "",
        tags: Optional[List[str]] = None
    ):
        """
        注册一个提示词
        如果该名称已存在，自动覆盖
        """
        prompt = Prompt(
            name=name,
            version=version,
            content=content,
            description=description,
            tags=tags or []
        )
        key = f"{name}@v{version}"
        self._prompts[key] = prompt
        logger.debug(f"提示词已注册: {key}")

    def get(self, name: str, version: Optional[str] = None) -> Optional[Prompt]:
        """
        获取提示词
        如果version=None，返回最新版本
        """
        if version is not None:
            key = f"{name}@v{version}"
            return self._prompts.get(key)

        # 查找所有同名提示词，返回最新版本
        matches = [
            p for p in self._prompts.values()
            if p.name == name
        ]
        if not matches:
            return None

        # 按版本号简单排序（假设格式正确）
        matches.sort(key=lambda p: p.version, reverse=True)
        return matches[0]

    def list_all(self) -> List[Prompt]:
        """列出所有注册的提示词"""
        return list(self._prompts.values())

    def list_by_tag(self, tag: str) -> List[Prompt]:
        """根据标签列出提示词"""
        return [p for p in self._prompts.values() if tag in p.tags]


# 全局单例
_registry: Optional[PromptRegistry] = None


def get_prompt_registry() -> PromptRegistry:
    """获取提示词注册表单例"""
    global _registry
    if _registry is None:
        _registry = PromptRegistry()
    return _registry


def reset_prompt_registry():
    """重置提示词注册表（测试用）"""
    global _registry
    _registry = None
