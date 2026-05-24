"""
期刊画像模型（V1.1 工程加固）

定义目标期刊的特征画像, 用于指导论文风格、字数、摘要类型等写作参数。
"""

from pydantic import BaseModel, Field


class JournalProfile(BaseModel):
    """期刊画像 - 描述目标期刊的特征与要求"""
    name: str = Field(..., description="期刊名称")
    level: str = Field(..., description="期刊等级: 普通 | 本科学报 | 核心")
    category: str = Field(..., description="学科类别: 教育 | 社科 | 管理")
    preferred_paper_types: list[str] = Field(default_factory=list, description="偏好论文类型")
    word_count_range: tuple[int, int] = Field(default=(5000, 8000), description="字数范围 (min, max)")
    abstract_style: str = Field(default="报道性", description="摘要风格: 报道性 | 指示性 | 混合型")
    reference_style: str = Field(default="GB7714", description="参考文献格式规范")
    note: str = Field(default="", description="备注说明")


# ==================== 预设期刊配置 ====================


PRESET_JOURNALS: list[JournalProfile] = [
    JournalProfile(
        name="教育研究",
        level="核心",
        category="教育",
        preferred_paper_types=["empirical", "case_study", "grounded_theory", "mechanism_research"],
        word_count_range=(8000, 15000),
        abstract_style="报道性",
        reference_style="GB7714",
        note="偏好有扎实数据支撑的实证研究, 理论分析需深入",
    ),
    JournalProfile(
        name="高等教育研究",
        level="核心",
        category="教育",
        preferred_paper_types=["empirical", "case_study", "teaching_reform"],
        word_count_range=(8000, 12000),
        abstract_style="混合型",
        reference_style="GB7714",
        note="关注高等教育理论与实践, 教学改革类论文需有具体案例",
    ),
    JournalProfile(
        name="教育理论与实践",
        level="核心",
        category="教育",
        preferred_paper_types=["empirical", "teaching_reform", "literature_review"],
        word_count_range=(6000, 10000),
        abstract_style="报道性",
        reference_style="GB7714",
        note="理论与实践并重, 教学改革类论文需结合学科教学实践",
    ),
    JournalProfile(
        name="课程·教材·教法",
        level="核心",
        category="教育",
        preferred_paper_types=["teaching_reform", "case_study", "grounded_theory"],
        word_count_range=(6000, 9000),
        abstract_style="报道性",
        reference_style="GB7714",
        note="聚焦课程与教学方法创新, 需有具体教学实践案例",
    ),
    JournalProfile(
        name="管理世界",
        level="核心",
        category="管理",
        preferred_paper_types=["empirical", "case_study", "mechanism_research"],
        word_count_range=(10000, 20000),
        abstract_style="报道性",
        reference_style="GB7714",
        note="偏好大样本实证研究或深度案例研究, 理论贡献要求高",
    ),
    JournalProfile(
        name="社会科学",
        level="核心",
        category="社科",
        preferred_paper_types=["empirical", "grounded_theory", "literature_review"],
        word_count_range=(8000, 15000),
        abstract_style="报道性",
        reference_style="GB7714",
        note="综合性社会科学期刊, 接受多学科交叉研究",
    ),
    JournalProfile(
        name="某某教育学院学报",
        level="本科学报",
        category="教育",
        preferred_paper_types=["teaching_reform", "case_study", "literature_review"],
        word_count_range=(5000, 8000),
        abstract_style="指示性",
        reference_style="GB7714",
        note="本科学报定位, 对研究方法要求相对灵活",
    ),
    JournalProfile(
        name="某某师专学报",
        level="普通",
        category="教育",
        preferred_paper_types=["teaching_reform", "literature_review", "case_study"],
        word_count_range=(4000, 6000),
        abstract_style="指示性",
        reference_style="GB7714",
        note="普通期刊, 注重教学实践经验总结",
    ),
]


def get_journal_by_name(name: str) -> JournalProfile | None:
    """按名称查找预设期刊"""
    for j in PRESET_JOURNALS:
        if j.name == name:
            return j
    return None


def get_journals_by_level(level: str) -> list[JournalProfile]:
    """按等级筛选期刊"""
    return [j for j in PRESET_JOURNALS if j.level == level]


def get_journals_by_category(category: str) -> list[JournalProfile]:
    """按类别筛选期刊"""
    return [j for j in PRESET_JOURNALS if j.category == category]