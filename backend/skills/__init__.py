# 中文期刊论文自动研究与写作系统 - Skill 模块
#
# 所有 Skill 暴露统一的 execute(context: dict) -> dict 接口，
# 可被 SkillOrchestrator 独立调度。

from skills import beginner_questionnaire_cn
from skills import top_journal_outline_cn
from skills import literature_review_cn
from skills import data_path_planner
from skills import chart_plan_cn
from skills import chinese_paper_writer
from skills import chinese_academic_polish
from skills import reference_format_cn
from skills import reviewer_simulation_cn
from skills import revision_agent_skill
from skills import word_export_cn
from skills import quality_report_cn

SKILL_REGISTRY: dict[str, object] = {
    "beginner_questionnaire_cn": beginner_questionnaire_cn,
    "top_journal_outline_cn": top_journal_outline_cn,
    "literature_review_cn": literature_review_cn,
    "data_path_planner": data_path_planner,
    "chart_plan_cn": chart_plan_cn,
    "chinese_paper_writer": chinese_paper_writer,
    "chinese_academic_polish": chinese_academic_polish,
    "reference_format_cn": reference_format_cn,
    "reviewer_simulation_cn": reviewer_simulation_cn,
    "revision_agent_skill": revision_agent_skill,
    "word_export_cn": word_export_cn,
    "quality_report_cn": quality_report_cn,
}

SKILL_METADATA: dict[str, dict] = {
    "beginner_questionnaire_cn": {
        "description": "小白问答 - 生成引导问题并验证回答完整性",
        "version": "1.0",
        "requires": ["BeginnerGuideAgent"],
    },
    "top_journal_outline_cn": {
        "description": "中文顶刊大纲 - 生成高水平期刊风格论文大纲",
        "version": "1.0",
        "requires": ["TopJournalOutlineAgent"],
    },
    "literature_review_cn": {
        "description": "文献综述 - 检索文献并生成综述文本",
        "version": "1.0",
        "requires": ["LiteratureAgent"],
    },
    "data_path_planner": {
        "description": "数据路径规划 - 评估数据条件并生成数据方案",
        "version": "1.0",
        "requires": ["DataAgent"],
    },
    "chart_plan_cn": {
        "description": "图表计划 - 生成论文图表规划",
        "version": "1.0",
        "requires": ["ChartAgent"],
    },
    "chinese_paper_writer": {
        "description": "中文论文写作 - 分章节撰写论文正文",
        "version": "1.0",
        "requires": ["WriterAgent", "PaperOutline"],
    },
    "chinese_academic_polish": {
        "description": "学术润色 - 优化论文用词、句式和逻辑",
        "version": "1.0",
        "requires": ["ModelRouter"],
    },
    "reference_format_cn": {
        "description": "参考文献格式化 - GB7714格式校验与输出",
        "version": "1.0",
        "requires": ["EvidenceStore"],
    },
    "reviewer_simulation_cn": {
        "description": "模拟审稿 - 生成多维度审稿意见",
        "version": "1.0",
        "requires": ["ReviewerAgent"],
    },
    "revision_agent_skill": {
        "description": "自动修改 - 根据审稿意见自动修订论文",
        "version": "1.0",
        "requires": ["ModelRouter"],
    },
    "word_export_cn": {
        "description": "Word导出 - 导出为.docx格式论文文件",
        "version": "1.0",
        "requires": ["python-docx"],
    },
    "quality_report_cn": {
        "description": "质量报告 - 生成综合质量评估报告",
        "version": "1.0",
        "requires": ["QualityAgent", "QualityGate"],
    },
}

__all__ = [
    "SKILL_REGISTRY",
    "SKILL_METADATA",
    "beginner_questionnaire_cn",
    "top_journal_outline_cn",
    "literature_review_cn",
    "data_path_planner",
    "chart_plan_cn",
    "chinese_paper_writer",
    "chinese_academic_polish",
    "reference_format_cn",
    "reviewer_simulation_cn",
    "revision_agent_skill",
    "word_export_cn",
    "quality_report_cn",
]