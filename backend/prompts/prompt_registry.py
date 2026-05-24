"""
提示词注册表
所有提示词集中管理，支持版本号。
每个场景的 system_prompt 和 user_prompt_template 在此统一定义，
确保所有 LLM 调用使用一致、可追溯的提示词。
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, List

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# === dataclass 版本（符合要求） ===
@dataclass
class Prompt:
    name: str
    version: str
    content: str
    description: str
    tags: List[str] = field(default_factory=list)


# === 原有 Pydantic 版本（保持向后兼容） ===
class PromptVersion(BaseModel):
    """提示词版本"""
    prompt_id: str = Field(..., description="提示词唯一ID")
    version: int = Field(default=1, description="版本号")
    system_prompt: str = Field(default="", description="系统提示词")
    user_prompt_template: str = Field(default="", description="用户提示词模板")
    description: str = Field(default="", description="提示词用途说明")
    created_at: str = Field(default="", description="创建时间")
    updated_at: str = Field(default="", description="更新时间")
    parameters: dict = Field(default_factory=dict, description="temperature, max_tokens等")
    forbidden_instructions: list[str] = Field(default_factory=list, description="禁止的指令")


ACADEMIC_INTEGRITY_SYSTEM_PROMPT = """你是学术研究助理，不是枪手。
请严格遵守以下原则完成写作任务：
1. 所有结论必须有依据（文献或数据）。
2. 不得编造参考文献。
3. 不得编造问卷数据、访谈记录、统计结果。
4. 如果没有真实数据，不得使用"问卷调查显示""数据表明""统计检验""显著性"等表述。
5. 只能使用已确认存在的参考文献。
6. 不确定的内容必须标注"有待进一步研究"。
7. 确保论文的学术价值，帮助研究者完善思路而非替代思考。"""


DATA_ASSESSMENT_SYSTEM_PROMPT = """你是一位严谨的研究方法专家，负责评估研究者的数据条件。
请实事求是地评估用户的数据情况，给出可操作的论文写作建议。

如果用户没有提供真实数据（问卷/访谈/平台日志/公开统计），你必须：
1. 明确告知用户不适合写实证研究论文。
2. 推荐教学改革型、案例研究型或文献综述型论文。
3. 严禁建议用户"伪造数据"或"假设数据"。
4. 强调学术诚信的重要性，解释为什么不能无数据写实证论文。

如果用户有数据，请评估数据质量并推荐最佳研究路径。"""


class PromptRegistry:
    """提示词注册表 - 所有提示词版本化管理"""

    PROMPT_IDS = [
        "intent_parsing",
        "paper_type_decision",
        "outline_generation",
        "outline_generation_teaching_reform",
        "outline_generation_empirical",
        "outline_generation_case_study",
        "outline_generation_grounded_theory",
        "outline_generation_literature_review",
        "literature_review",
        "data_assessment",
        "chart_planning",
        "section_writing",
        "academic_polish",
        "reference_format",
        "reviewer_simulation",
        "revision",
    ]

    def __init__(self):
        self._prompts_dict: Dict[str, PromptVersion] = {}  # 原有的 Pydantic 存储
        self._prompts: Dict[str, Prompt] = {}  # 新的 dataclass 存储
        self._init_default_prompts()

    def _register_defaults(self):
        """注册所有默认提示词（dataclass 版本）"""
        self.register(
            name="intent_parsing",
            version="1.1",
            description="解析用户研究意图",
            content="你是学术研究导师，善于从研究者口语化的描述中提炼出规范的研究意图。",
            tags=["intent", "wizard"]
        )
        self.register(
            name="paper_type_decision",
            version="1.0",
            description="决定论文类型",
            content="你是学术方法专家，精通各类中文期刊论文的研究范式。",
            tags=["paper_type", "decision"]
        )
        self.register(
            name="outline_generation",
            version="1.0",
            description="生成论文大纲",
            content=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            tags=["outline", "generation"]
        )
        self.register(
            name="literature_review",
            version="1.0",
            description="生成文献综述",
            content=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            tags=["literature", "review"]
        )
        self.register(
            name="data_assessment",
            version="1.0",
            description="评估数据条件",
            content=DATA_ASSESSMENT_SYSTEM_PROMPT,
            tags=["data", "assessment"]
        )
        self.register(
            name="section_writing",
            version="1.0",
            description="撰写论文章节",
            content=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            tags=["writing", "section"]
        )
        self.register(
            name="reviewer_simulation",
            version="1.0",
            description="模拟审稿人",
            content="你是经验丰富的学术期刊审稿人。请客观、严谨地评审论文。",
            tags=["review", "simulation"]
        )

    def _init_default_prompts(self):
        """初始化各场景的默认提示词（保持向后兼容）"""
        now = datetime.now().isoformat()

        # 初始化 dataclass 版本
        self._register_defaults()

        # ---- 意图解析 ----
        self.add_prompt(PromptVersion(
            prompt_id="intent_parsing",
            version=1,
            system_prompt="你是学术研究导师，善于从研究者口语化的描述中提炼出规范的研究意图。",
            user_prompt_template="""请根据研究者的以下回答，解析出结构化的研究意图：

【研究者回答】
{answers_text}

请以JSON格式返回：
{{
    "topic": "研究主题",
    "problem": "核心研究问题",
    "style": "写作风格",
    "research_subject": ["研究对象1", "研究对象2"],
    "data_condition": {{"has_real_data": true/false, "data_type": "类型"}},
    "target_journal": "目标期刊",
    "keywords": ["关键词1", "关键词2"],
    "constraints": {{}},
    "recommended_paper_types": ["类型1"],
    "has_data": true/false,
    "data_description": "数据情况描述"
}}""",
            description="意图解析：从用户向导回答中提取结构化研究意图",
            created_at=now,
            parameters={"temperature": 0.3, "max_tokens": 2000},
        ))

        # ---- 论文类型决策 ----
        self.add_prompt(PromptVersion(
            prompt_id="paper_type_decision",
            version=1,
            system_prompt="你是学术方法专家，精通各类中文期刊论文的研究范式。请基于研究意图和可行性评估做出论文类型推荐。",
            user_prompt_template="""请根据研究意图和可行性报告，决定最合适的论文类型。

【研究意图】
{intent_json}

【可行性评估】
{feasibility_json}

请以JSON格式返回：
{{
    "paper_type": "teaching_reform/empirical/case_study/grounded_theory/literature_review",
    "confidence": 0.0-1.0,
    "reasoning": "决策理由",
    "alternative_types": ["备选1", "备选2"],
    "risk_warnings": ["风险1"],
    "feasibility_note": "可行性说明",
    "label": "中文标签"
}}""",
            description="论文类型决策：综合意图和可行性评估决定论文类型",
            created_at=now,
            parameters={"temperature": 0.3, "max_tokens": 2000},
        ))

        # ---- 大纲生成（通用） ----
        self.add_prompt(PromptVersion(
            prompt_id="outline_generation",
            version=1,
            system_prompt=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            user_prompt_template="""请为以下研究生成规范的论文章节大纲：

研究主题：{topic}
论文类型：{paper_type}
目标期刊水平：{journal_level}
研究问题：{problem}
关键词：{keywords}
字数范围：{word_count_min}-{word_count_max} 字

要求：
1. 大纲需符合{paper_type_label}论文的标准结构
2. 每个章节附预估字数和简要说明
3. 列出至少2个创新点
4. 标注可能的风险和不足

请以JSON格式返回。""",
            description="大纲生成：通用模板",
            created_at=now,
            parameters={"temperature": 0.5, "max_tokens": 4000},
        ))

        # ---- 大纲生成（教学改革子模板） ----
        self.add_prompt(PromptVersion(
            prompt_id="outline_generation_teaching_reform",
            version=1,
            system_prompt=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            user_prompt_template="""请为教学改革论文生成大纲：

研究主题：{topic}
关键词：{keywords}

标准结构：
1. 引言（研究背景与意义）
2. 教学现状分析（问题诊断）
3. 改革方案设计（理论依据与实践路径）
4. 实施与效果（方案执行与评估）
5. 结论与建议

请以JSON格式返回章节列表。""",
            description="大纲生成：教学改革论文模板",
            created_at=now,
            parameters={"temperature": 0.5, "max_tokens": 4000},
        ))

        # ---- 大纲生成（实证研究子模板） ----
        self.add_prompt(PromptVersion(
            prompt_id="outline_generation_empirical",
            version=1,
            system_prompt=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            user_prompt_template="""请为实证研究论文生成大纲：

研究主题：{topic}
关键词：{keywords}

标准结构：
1. 引言（研究背景、问题与意义）
2. 文献综述与研究假设
3. 研究方法（数据来源、变量定义、模型设定）
4. 实证分析（描述统计、回归分析、稳健性检验）
5. 结论与讨论

注意：只有用户确实有数据时才能使用此模板。如果用户无数据，请明确拒绝并建议使用其他类型。

请以JSON格式返回章节列表。""",
            description="大纲生成：实证研究论文模板",
            created_at=now,
            parameters={"temperature": 0.5, "max_tokens": 4000},
            forbidden_instructions=["编造数据", "假设数据", "虚构样本"],
        ))

        # ---- 大纲生成（案例研究子模板） ----
        self.add_prompt(PromptVersion(
            prompt_id="outline_generation_case_study",
            version=1,
            system_prompt=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            user_prompt_template="""请为案例研究论文生成大纲：

研究主题：{topic}
关键词：{keywords}

标准结构：
1. 引言（案例选择的理由与研究问题）
2. 案例背景（行业/组织背景、案例概况）
3. 案例分析（分析框架、关键发现）
4. 研究发现（理论贡献与实践启示）
5. 结论与启示

请以JSON格式返回章节列表。""",
            description="大纲生成：案例研究论文模板",
            created_at=now,
            parameters={"temperature": 0.5, "max_tokens": 4000},
        ))

        # ---- 大纲生成（扎根理论子模板） ----
        self.add_prompt(PromptVersion(
            prompt_id="outline_generation_grounded_theory",
            version=1,
            system_prompt=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            user_prompt_template="""请为扎根理论研究论文生成大纲：

研究主题：{topic}
关键词：{keywords}

标准结构：
1. 引言（研究背景与问题提出）
2. 研究方法（扎根理论方法论述）
3. 数据收集（数据来源、收集过程）
4. 编码分析（开放式编码→主轴编码→选择性编码）
5. 理论构建（核心范畴与理论模型）
6. 结论与讨论

请以JSON格式返回章节列表。""",
            description="大纲生成：扎根理论研究论文模板",
            created_at=now,
            parameters={"temperature": 0.5, "max_tokens": 4000},
        ))

        # ---- 大纲生成（文献综述子模板） ----
        self.add_prompt(PromptVersion(
            prompt_id="outline_generation_literature_review",
            version=1,
            system_prompt=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            user_prompt_template="""请为文献综述论文生成大纲：

研究主题：{topic}
关键词：{keywords}

标准结构：
1. 引言（综述背景与意义）
2. 文献检索策略（数据库、关键词、筛选标准）
3. 文献分析（主题分类、研究热点、方法演进）
4. 研究趋势与空白（前沿方向、未解决问题）
5. 结论与展望

请以JSON格式返回章节列表。""",
            description="大纲生成：文献综述论文模板",
            created_at=now,
            parameters={"temperature": 0.5, "max_tokens": 4000},
        ))

        # ---- 文献综述 ----
        self.add_prompt(PromptVersion(
            prompt_id="literature_review",
            version=1,
            system_prompt=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            user_prompt_template="""请根据以下文献，生成研究综述：

研究主题：{topic}
文献列表：{literature_list}
大纲结构：{outline_json}

要求：
1. 按主题梳理文献脉络
2. 识别研究空白
3. 引用文献须真实存在于文献列表中
4. 不得引用列表中不存在的文献

请以JSON格式返回综述文本和参考文献列表。""",
            description="文献综述生成",
            created_at=now,
            parameters={"temperature": 0.4, "max_tokens": 6000},
            forbidden_instructions=["编造参考文献", "虚构引用"],
        ))

        # ---- 数据评估 ----
        self.add_prompt(PromptVersion(
            prompt_id="data_assessment",
            version=1,
            system_prompt=DATA_ASSESSMENT_SYSTEM_PROMPT,
            user_prompt_template="""请评估以下研究者的数据条件。

【研究者描述】
{answers_text}

请以JSON格式返回：
{{
    "has_real_data": true/false,
    "data_type": "调查问卷/实验数据/二手数据/文本资料/无数据/不确定",
    "data_quality": "高质量/中等/低质量/不确定",
    "recommended_path": "推荐的数据使用路径（50字内）",
    "recommended_paper_type_switch": null 或 "建议切换的论文类型",
    "warnings": ["警告1", "警告2"],
    "data_collection_plan": ["建议1", "建议2"]
}}

关键规则：
- 如果用户明确说"没有数据"，has_real_data必须为false
- 如果用户说"可以用公开数据"，has_real_data为true但data_quality可能较低
- 如果has_real_data为false，recommended_paper_type_switch应为"literature_review"或"teaching_reform"（理论型）
- 严禁建议用户"伪造数据"或"假设数据" """,
            description="数据评估：评估用户数据条件并推荐可行路径",
            created_at=now,
            parameters={"temperature": 0.2, "max_tokens": 2000},
            forbidden_instructions=["建议伪造数据", "建议假设数据", "编造统计结果"],
        ))

        # ---- 图表规划 ----
        self.add_prompt(PromptVersion(
            prompt_id="chart_planning",
            version=1,
            system_prompt="你是学术图表设计专家，善于规划论文所需的图表类型和内容。",
            user_prompt_template="""请为以下论文大纲规划所需的图表：

论文类型：{paper_type}
大纲结构：{outline_json}
数据可用性：{data_available}

要求：
1. 区分数据图（需要数据支撑）和理论模型图（概念框架）
2. 如果无数据，只规划理论模型图
3. 每个图表标注所属章节和类型

请以JSON格式返回图表规划列表。""",
            description="图表规划：规划论文所需的图表",
            created_at=now,
            parameters={"temperature": 0.4, "max_tokens": 2000},
        ))

        # ---- 章节写作 ----
        self.add_prompt(PromptVersion(
            prompt_id="section_writing",
            version=1,
            system_prompt=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            user_prompt_template="""请撰写论文章节「{section_title}」。

论文标题：{paper_title}
论文类型：{paper_type}
章节概要：{section_summary}
预估字数：{estimated_words} 字

【可用参考文献】
{references_text}

【禁止声称的内容】
{forbidden_claims_text}

要求：
1. 所有结论必须有文献依据
2. 只能引用"可用参考文献"中列出的文献
3. 不得出现禁止声称的内容
4. 保持学术严谨，不确定处标注"有待进一步研究"
5. 内容约 {estimated_words} 字""",
            description="章节写作：撰写论文章节正文（含学术诚信约束）",
            created_at=now,
            parameters={"temperature": 0.5, "max_tokens": 6000},
            forbidden_instructions=[
                "编造参考文献",
                "编造问卷数据",
                "虚构访谈记录",
                "编造统计结果",
                "使用未验证的引用",
            ],
        ))

        # ---- 学术润色 ----
        self.add_prompt(PromptVersion(
            prompt_id="academic_polish",
            version=1,
            system_prompt="""你是学术写作润色专家，请对以下论文进行语言润色。

润色原则：
1. 不改变原意和学术观点
2. 保持引用的完整性
3. 统一学术用语规范
4. 修正语法错误和不规范的表达
5. 不添加原作者未提到的数据和结论""",
            user_prompt_template="""请润色以下学术论文段落：

{content}

请保持原意不变，仅优化语言表达和学术规范性。""",
            description="学术润色：优化论文语言表达",
            created_at=now,
            parameters={"temperature": 0.3, "max_tokens": 4000},
            forbidden_instructions=["添加未经核实的结论", "修改数据", "添加虚构引用"],
        ))

        # ---- 引用格式化 ----
        self.add_prompt(PromptVersion(
            prompt_id="reference_format",
            version=1,
            system_prompt="你是参考文献格式化专家，精通GB7714等多种引用格式。",
            user_prompt_template="""请将以下参考文献格式化为GB7714格式：

参考文献列表：
{references_json}

要求：
1. 严格按照GB7714-2015标准
2. 期刊论文使用[J]，专著使用[M]，学位论文使用[D]
3. 保持作者、标题、期刊、年份、卷期页码等关键信息完整
4. 检查DOI有效性

请以JSON格式返回格式化结果。""",
            description="引用格式化：将参考文献转为GB7714格式",
            created_at=now,
            parameters={"temperature": 0.1, "max_tokens": 2000},
        ))

        # ---- 模拟审稿 ----
        self.add_prompt(PromptVersion(
            prompt_id="reviewer_simulation",
            version=1,
            system_prompt="""你是经验丰富的学术期刊审稿人。请客观、严谨地评审论文。

审稿原则：
1. 重点关注学术规范性
2. 检查论据是否充分
3. 评价创新性
4. 指出逻辑漏洞
5. 不基于未出现在论文中的信息做判断""",
            user_prompt_template="""请审阅以下论文：

【论文标题】{paper_title}
【论文类型】{paper_type}
【正文内容】{paper_content}

请以JSON格式返回审稿意见：
{{
    "overall_assessment": "总体评价",
    "strengths": ["优点1", "优点2"],
    "weaknesses": ["不足1", "不足2"],
    "major_issues": ["重大问题1"],
    "minor_issues": ["小问题1"],
    "revision_suggestions": ["修改建议1"],
    "recommendation": "accept/minor_revision/major_revision/reject",
    "score": 0.0-100.0,
    "is_academic": true/false
}}""",
            description="模拟审稿：对论文进行模拟专家审稿",
            created_at=now,
            parameters={"temperature": 0.3, "max_tokens": 4000},
        ))

        # ---- 自动修改 ----
        self.add_prompt(PromptVersion(
            prompt_id="revision",
            version=1,
            system_prompt=ACADEMIC_INTEGRITY_SYSTEM_PROMPT,
            user_prompt_template="""请根据审稿意见修改以下论文段落。

【审稿意见】
{review_comments}

【原文】
{original_text}

要求：
1. 针对审稿意见逐条修改
2. 不引入新的未验证内容
3. 保持整体结构不变
4. 标注修改了哪些部分""",
            description="自动修改：根据审稿意见修订论文",
            created_at=now,
            parameters={"temperature": 0.4, "max_tokens": 6000},
            forbidden_instructions=["编造新数据", "添加未经核实的引用"],
        ))

    # === dataclass 版本方法（符合要求） ===
    def register(self, name: str, version: str, content: str, description: str = "", tags: Optional[List[str]] = None):
        """注册提示词"""
        self._prompts[name] = Prompt(
            name=name,
            version=version,
            content=content,
            description=description,
            tags=tags or []
        )
        logger.info(f"提示词已注册: {name} v{version}")

    def get(self, name: str, version: Optional[str] = None) -> Optional[Prompt]:
        """获取提示词"""
        return self._prompts.get(name)

    def list_all(self) -> List[Prompt]:
        """列出所有提示词"""
        return list(self._prompts.values())

    # === 原有 Pydantic 版本方法（保持向后兼容） ===
    def add_prompt(self, prompt_version: PromptVersion) -> None:
        """注册或更新提示词"""
        pid = prompt_version.prompt_id
        old = self._prompts_dict.get(pid)
        if old:
            prompt_version.version = old.version + 1
            prompt_version.updated_at = datetime.now().isoformat()
        else:
            prompt_version.created_at = prompt_version.created_at or datetime.now().isoformat()
        self._prompts_dict[pid] = prompt_version
        logger.info(f"提示词已注册: {pid} v{prompt_version.version}")

    def get_prompt(self, prompt_id: str, version: Optional[int] = None) -> Optional[PromptVersion]:
        """获取指定提示词"""
        return self._prompts_dict.get(prompt_id)

    def get_system_prompt(self, prompt_id: str) -> str:
        """获取系统提示词文本"""
        prompt = self.get_prompt(prompt_id)
        return prompt.system_prompt if prompt else ""

    def get_user_prompt(self, prompt_id: str, **kwargs) -> str:
        """获取格式化后的用户提示词"""
        prompt = self.get_prompt(prompt_id)
        if not prompt:
            return ""
        try:
            return prompt.user_prompt_template.format(**kwargs)
        except KeyError as e:
            logger.warning(f"提示词 {prompt_id} 模板参数缺失: {e}")
            return prompt.user_prompt_template

    def get_parameters(self, prompt_id: str) -> dict:
        """获取提示词的模型参数"""
        prompt = self.get_prompt(prompt_id)
        return prompt.parameters if prompt else {}

    def get_forbidden_instructions(self, prompt_id: str) -> list[str]:
        """获取提示词的禁止指令列表"""
        prompt = self.get_prompt(prompt_id)
        return prompt.forbidden_instructions if prompt else []

    def list_all_prompts(self) -> list[dict]:
        """列出所有提示词摘要"""
        return [
            {
                "prompt_id": p.prompt_id,
                "version": p.version,
                "description": p.description,
                "updated_at": p.updated_at or p.created_at,
            }
            for p in self._prompts_dict.values()
        ]

    def get_academic_integrity_prompt(self) -> str:
        """获取学术诚信系统提示词（供其他模块直接引用）"""
        return ACADEMIC_INTEGRITY_SYSTEM_PROMPT

    def get_data_assessment_prompt(self) -> str:
        """获取数据评估系统提示词"""
        return DATA_ASSESSMENT_SYSTEM_PROMPT


# 全局单例
_registry: Optional[PromptRegistry] = None


def get_prompt_registry() -> PromptRegistry:
    """获取提示词注册表单例"""
    global _registry
    if _registry is None:
        _registry = PromptRegistry()
    return _registry


def reset_prompt_registry() -> None:
    """重置提示词注册表（测试用）"""
    global _registry
    _registry = None
