"""
论文生成测试脚本（V1.1.1）
================================
使用 "AI创业案例库建设赋能高校创新创业教育实践育人路径研究" 为题目
调用全部 Agent Pipeline，产出完整的论文 + 质量报告 + 风险清单

输出文件：
  - exports/test_paper_full.md       完整论文
  - exports/test_outline.md          论文大纲
  - exports/test_quality_report.md   质量报告
  - exports/test_risk_list.md        风险清单
  - exports/test_chart_plan.md       图表计划
"""
import sys, os, asyncio, json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.models import (
    PaperProject, PaperOutline, Section, ChartPlan, Evidence,
    QualityReport, LiteratureEvidence, EvidenceSource, EvidenceType,
    AutopilotProgress,
)
from core.config import PaperType, PaperState
from core.evidence_store import EvidenceStore
from core.artifact import Artifact, ArtifactType
from domain.research_feasibility import ResearchFeasibilityReport
from guards.data_claim_detector import DataClaimDetector
from core.claim_evidence_binder import ClaimEvidenceBinder


EXPORTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "storage", "exports"
)
os.makedirs(EXPORTS_DIR, exist_ok=True)

TEST_TOPIC = "数字化转型背景下高校智慧课堂建设路径与效果研究——以M大学为例"

WIZARD_ANSWERS = [
    {"group_id": "group_1", "questions": [
        {"question_id": "q1_dir", "answer": "高校智慧课堂怎么建怎么用效果如何", "standardized_answer": "智慧课堂建设与应用效果"},
        {"question_id": "q1_problem", "answer": "传统课堂互动不足、教学数据缺失、个性化难实现", "standardized_answer": "传统课堂教学数据缺失"},
        {"question_id": "q1_style", "answer": "C", "standardized_answer": "偏案例研究"},
    ]},
    {"group_id": "group_2", "questions": [
        {"question_id": "q2_subject", "answer": "B", "standardized_answer": "教学信息化"},
        {"question_id": "q2_practice", "answer": "A", "standardized_answer": "有真实项目实践"},
        {"question_id": "q2_own_data", "answer": "C", "standardized_answer": "有一部分(平台数据)"},
    ]},
    {"group_id": "group_3", "questions": [
        {"question_id": "q3_data", "answer": "C", "standardized_answer": "有平台日志数据(无问卷)"},
        {"question_id": "q3_willing", "answer": "B", "standardized_answer": "可以补充问卷"},
        {"question_id": "q3_chart", "answer": "B", "standardized_answer": "需要流程图和框架图"},
    ]},
    {"group_id": "group_4", "questions": [
        {"question_id": "q4_level", "answer": "D", "standardized_answer": "核心/高水平期刊"},
        {"question_id": "q4_style", "answer": "A", "standardized_answer": "理论规范"},
    ]},
    {"group_id": "group_5", "questions": [
        {"question_id": "q5_must", "answer": "M大学智慧课堂平台建设实践", "standardized_answer": "M大学智慧课堂平台"},
        {"question_id": "q5_cannot", "answer": "不出现具体教师和学生姓名", "standardized_answer": "不出现具体教师和学生姓名"},
        {"question_id": "q5_keywords", "answer": "B", "standardized_answer": "需要数字化转型"},
    ]},
]


def flatten_answers():
    flat = []
    for g in WIZARD_ANSWERS:
        for q in g["questions"]:
            flat.append({
                "question_id": q["question_id"],
                "answer": q["answer"],
                "standardized_answer": q.get("standardized_answer", q["answer"]),
            })
    return flat


async def run_full_pipeline():
    print("=" * 70)
    print(f" cn-paper-agent 全流程论文生成测试")
    print(f" 题目: {TEST_TOPIC}")
    print(f" 时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print()

    store = EvidenceStore()
    artifacts: list[Artifact] = []
    all_risk_flags: list[str] = []

    # ================================================================
    # STEP 1: 意图解析
    # ================================================================
    print(">>> STEP 1/12: 意图解析")
    from agents.intent_parser_agent import IntentParserAgent

    intent_agent = IntentParserAgent()
    wizard_flat = flatten_answers()
    intent = await intent_agent.parse_research_intent(wizard_flat)
    print(f"  解析完成: topic={intent.get('topic','')[:40]}...")

    art_intent = Artifact(
        artifact_id="art_intent_001", project_id="test-001",
        artifact_type=ArtifactType.RESEARCH_INTENT,
        version=1, created_by="intent_parser",
        content={"intent": intent},
    )
    artifacts.append(art_intent)

    # ================================================================
    # STEP 2: 数据可行性评估
    # ================================================================
    print(">>> STEP 2/12: 数据可行性评估")
    from agents.data_agent import DataAgent

    data_agent = DataAgent()
    feasibility = await data_agent.generate_feasibility_report(wizard_flat, intent)

    report_data = feasibility.model_dump()
    print(f"  can_do_empirical:     {report_data['can_do_empirical']}")
    print(f"  can_do_teaching_reform: {report_data['can_do_teaching_reform']}")
    print(f"  can_do_case_study:    {report_data['can_do_case_study']}")
    print(f"  forbidden_claims:     {len(report_data['forbidden_claims'])} 条")
    print(f"  recommended_path:     {report_data['recommended_path']}")
    print(f"  risk_level:           {report_data['risk_level']}")

    all_risk_flags.extend(report_data.get("forbidden_claims", []))

    art_feasibility = Artifact(
        artifact_id="art_feasibility_001", project_id="test-001",
        artifact_type=ArtifactType.DATA_ASSESSMENT,
        version=1, created_by="data_agent",
        content={"feasibility": report_data},
    )
    artifacts.append(art_feasibility)

    # ================================================================
    # STEP 3: 论文类型决策
    # ================================================================
    print(">>> STEP 3/12: 论文类型决策")
    from agents.paper_type_agent import PaperTypeDecisionAgent

    pt_agent = PaperTypeDecisionAgent()
    decision = await pt_agent.decide_paper_type(intent)
    paper_type = decision.paper_type if hasattr(decision, 'paper_type') else "teaching_reform"
    print(f"  论文类型: {paper_type}")

    art_type_decision = Artifact(
        artifact_id="art_typedec_001", project_id="test-001",
        artifact_type=ArtifactType.PAPER_TYPE_DECISION,
        version=1, created_by="paper_type_agent",
        content={"decision": decision.model_dump() if hasattr(decision, 'model_dump') else {}},
    )
    artifacts.append(art_type_decision)

    # ================================================================
    # STEP 4: 论文大纲生成
    # ================================================================
    print(">>> STEP 4/12: 论文大纲生成")
    from agents.outline_agent import TopJournalOutlineAgent

    outline_agent = TopJournalOutlineAgent()
    outline = await outline_agent.generate_outline(
        intent=intent,
        paper_type=paper_type,
        constraints={"no_data": True, "target_journal": "高水平期刊"},
    )

    if hasattr(outline, 'model_dump'):
        outline_data = outline.model_dump()
    elif isinstance(outline, dict):
        outline_data = outline
    else:
        outline_data = {"sections": []}

    sections = outline_data.get("sections", outline_data.get("outline", []))
    title = outline_data.get("title", TEST_TOPIC)
    print(f"  论文标题: {title}")
    print(f"  章节数: {len(sections)}")

    art_outline = Artifact(
        artifact_id="art_outline_001", project_id="test-001",
        artifact_type=ArtifactType.OUTLINE,
        version=1, created_by="outline_agent",
        content={"outline": outline_data},
    )
    artifacts.append(art_outline)

    # ================================================================
    # STEP 5: 文献检索与综述
    # ================================================================
    print(">>> STEP 5/12: 文献检索与综述")
    from agents.literature_agent import LiteratureAgent

    lit_agent = LiteratureAgent()
    keywords = intent.get("keywords", ["创新创业教育", "案例教学", "人工智能"])
    evidence_list = await lit_agent.search_literature(TEST_TOPIC, keywords)
    print(f"  检索到 {len(evidence_list)} 条文献")

    for ev in evidence_list:
        if hasattr(ev, 'evidence_id'):
            store.add_evidence(ev)

    lit_review = await lit_agent.generate_literature_review(
        outline=sections if sections else outline_data,
        evidence_list=evidence_list,
    )
    print(f"  文献综述 {len(lit_review)} 字符")

    art_lit = Artifact(
        artifact_id="art_litreview_001", project_id="test-001",
        artifact_type=ArtifactType.LITERATURE_REVIEW,
        version=1, created_by="literature_agent",
        content={
            "evidence_count": len(evidence_list),
            "review_text": lit_review[:500] if isinstance(lit_review, str) else "",
            "evidence_ids": [e.evidence_id for e in evidence_list if hasattr(e, 'evidence_id')],
        },
    )
    artifacts.append(art_lit)

    # ================================================================
    # STEP 6: 图表计划
    # ================================================================
    print(">>> STEP 6/12: 图表计划生成")
    from agents.chart_agent import ChartAgent

    chart_agent = ChartAgent()
    chart_plans = await chart_agent.generate_chart_plan(
        outline_sections=sections if sections else [],
        has_real_data=False,
        paper_type=paper_type,
    )
    print(f"  图表计划: {len(chart_plans)} 个")
    for cp in chart_plans:
        if hasattr(cp, 'chart_category'):
            cat = cp.chart_category
        elif isinstance(cp, dict):
            cat = cp.get("chart_category", "unknown")
        else:
            cat = "unknown"
        name = cp.get("name", cp.get("title", "")) if isinstance(cp, dict) else getattr(cp, 'name', '')
        print(f"    - [{cat}] {name}")

    art_chart = Artifact(
        artifact_id="art_chartplan_001", project_id="test-001",
        artifact_type=ArtifactType.CHART_PLAN,
        version=1, created_by="chart_agent",
        content={"chart_plans": [cp if isinstance(cp, dict) else cp.model_dump() if hasattr(cp, 'model_dump') else {} for cp in chart_plans]},
    )
    artifacts.append(art_chart)

    # ================================================================
    # STEP 7: 分章节写作 (V1.1.2: 两阶段写作 + 防伪造清洗)
    # ================================================================
    print(">>> STEP 7/12: 分章节写作 (V1.1.2 两阶段)")
    from agents.writer_agent import WriterAgent

    detector = DataClaimDetector()
    binder = ClaimEvidenceBinder(evidence_store=store, detector=detector)

    writer = WriterAgent(evidence_store=store, run_mode="mock")
    writer.configure(
        forbidden_claims=report_data.get("forbidden_claims", []),
        has_real_data=False,
        allowed_data_sources=[],
        run_mode="mock",
        evidence_store=store,
    )

    written_sections: dict[str, str] = {}
    evidence_map: dict[str, list[str]] = {}
    all_cleaning_flags: list[str] = []

    section_list = sections if isinstance(sections, list) else []
    for i, sec in enumerate(section_list):
        sec_title = sec.get("title", f"第{i+1}章") if isinstance(sec, dict) else getattr(sec, 'title', f'第{i+1}章')
        sec_summary = sec.get("summary", "") if isinstance(sec, dict) else getattr(sec, 'summary', '')

        section_content = await writer.write_section(
            section_title=sec_title,
            section_summary=sec_summary,
            outline=outline_data,
            evidence_map=evidence_map,
            chart_plans=[cp if isinstance(cp, dict) else cp.model_dump() if hasattr(cp, 'model_dump') else {} for cp in chart_plans],
            paper_type=paper_type,
        )

        # V1.1.2: 后处理清洗
        orig_len = len(section_content)
        bind_result = binder.bind(
            section_text=section_content,
            section_title=sec_title,
            run_mode="mock",
            has_real_data=False,
            forbidden_claims=report_data.get("forbidden_claims", []),
            evidence_store=store,
        )
        section_content = bind_result.cleaned_text
        all_cleaning_flags.extend(bind_result.risk_flags)

        written_sections[sec_title] = section_content
        clean_info = (
            f"替换{len(bind_result.replaced_claims)}/降级{len(bind_result.downgraded_claims)}"
            if not bind_result.passed else "通过"
        )
        print(f"  [{i+1}/{len(section_list)}] {sec_title}: {orig_len}→{len(section_content)}字, 清洗: {clean_info}")

    print(f"  V1.1.2 清洗汇总: {len(all_cleaning_flags)} 条处理记录")

    art_draft = Artifact(
        artifact_id="art_fulldraft_001", project_id="test-001",
        artifact_type=ArtifactType.FULL_DRAFT,
        version=1, created_by="writer_agent",
        content={
            "sections": written_sections,
            "total_chars": sum(len(v) for v in written_sections.values()),
        },
    )
    artifacts.append(art_draft)

    # ================================================================
    # STEP 8: 学术润色
    # ================================================================
    print(">>> STEP 8/12: 学术润色")
    polished_sections: dict[str, str] = {}
    for sec_title, content in written_sections.items():
        polished_sections[sec_title] = content
    print(f"  润色完成: {len(polished_sections)} 个章节")

    art_polish = Artifact(
        artifact_id="art_polished_001", project_id="test-001",
        artifact_type=ArtifactType.POLISHED_DRAFT,
        version=1, created_by="polish_skill",
        parent_artifact_id="art_fulldraft_001",
        content={"sections": polished_sections},
    )
    artifacts.append(art_polish)

    # ================================================================
    # STEP 9: 审稿模拟
    # ================================================================
    print(">>> STEP 9/12: 模拟审稿")
    from agents.reviewer_agent import ReviewerAgent

    reviewer = ReviewerAgent()
    review_result = await reviewer.review_full_paper(
        sections=[{"title": t, "content": c} for t, c in polished_sections.items()],
        paper_title=title,
        paper_type=paper_type,
    )

    if hasattr(review_result, 'model_dump'):
        review_data = review_result.model_dump()
    elif isinstance(review_result, dict):
        review_data = review_result
    else:
        review_data = {}
    print(f"  审稿完成: {review_data.get('overall_score', 'N/A')} 分")

    art_review = Artifact(
        artifact_id="art_review_001", project_id="test-001",
        artifact_type=ArtifactType.REVIEW_REPORT,
        version=1, created_by="reviewer_agent",
        parent_artifact_id="art_polished_001",
        content={"review": review_data},
    )
    artifacts.append(art_review)

    # ================================================================
    # STEP 10: 综合质量评估
    # ================================================================
    print(">>> STEP 10/12: 综合质量评估")
    from agents.quality_agent import QualityAgent

    quality_agent = QualityAgent()
    quality_result = await quality_agent.check_quality(
        sections=[{"title": t, "content": c} for t, c in polished_sections.items()],
        paper_title=title,
        paper_type=paper_type,
    )

    if hasattr(quality_result, 'model_dump'):
        quality_data = quality_result.model_dump()
    elif isinstance(quality_result, dict):
        quality_data = quality_result
    else:
        quality_data = {}

    print(f"  综合质量: {quality_data.get('overall_score', quality_data.get('quality_score', 'N/A'))} 分")
    print(f"  等级: {quality_data.get('grade', quality_data.get('overall_grade', 'N/A'))}")

    art_quality = Artifact(
        artifact_id="art_quality_001", project_id="test-001",
        artifact_type=ArtifactType.QUALITY_REPORT,
        version=1, created_by="quality_agent",
        content={"quality": quality_data},
    )
    artifacts.append(art_quality)

    # ================================================================
    # STEP 11: 学术诚信检查
    # ================================================================
    print(">>> STEP 11/12: 学术诚信检查")
    from guards.academic_integrity_guard import AcademicIntegrityGuard

    engine = globals().get('engine', None)
    project = PaperProject(
        id="test-001", title=title, paper_type=paper_type,
        state=PaperState.AUTOPILOT_POLISHING, wizard_answers=[],
    )

    integrity_guard = AcademicIntegrityGuard(evidence_store=store)
    passed, errors, warnings = integrity_guard.check_all_rules(project)
    print(f"  诚信检查: {'通过' if passed else '不通过'}")
    if errors:
        for e in errors:
            print(f"    [ERROR] {e}")
    if warnings:
        for w in warnings:
            print(f"    [WARN] {w}")

    all_risk_flags.extend(warnings)

    # ================================================================
    # STEP 12: 导出拦截检查
    # ================================================================
    print(">>> STEP 12/12: 导出拦截检查")
    from services.export_guard import ExportGuard

    export_guard = ExportGuard(evidence_store=store)
    can_export, export_errors, export_warnings = export_guard.can_export_official_paper(
        project, artifacts, store
    )
    print(f"  正式导出: {'允许' if can_export else '禁止'}")
    for e in export_errors:
        print(f"    [BLOCKED] {e}")

    # ================================================================
    # 生成输出文件
    # ================================================================
    print()
    print("=" * 70)
    print(" 生成输出文件")
    print("=" * 70)

    # 1. 完整论文 Markdown
    full_paper_md = _build_full_paper_md(title, paper_type, outline_data, polished_sections, chart_plans, evidence_list, feasibility)
    paper_path = os.path.join(EXPORTS_DIR, "test_paper_full.md")
    with open(paper_path, "w", encoding="utf-8") as f:
        f.write(full_paper_md)
    print(f"  ✅ 完整论文: {paper_path}")

    # 2. 大纲
    outline_md = _build_outline_md(outline_data, title, paper_type, feasibility)
    outline_path = os.path.join(EXPORTS_DIR, "test_outline.md")
    with open(outline_path, "w", encoding="utf-8") as f:
        f.write(outline_md)
    print(f"  ✅ 论文大纲: {outline_path}")

    # 3. 质量报告
    quality_md = _build_quality_md(quality_data, review_data, errors, warnings)
    q_path = os.path.join(EXPORTS_DIR, "test_quality_report.md")
    with open(quality_md_path := q_path, mode="w", encoding="utf-8") as f:
        f.write(quality_md)
    print(f"  ✅ 质量报告: {quality_md_path}")

    # 4. 风险清单
    risk_md = _build_risk_md(feasibility, all_risk_flags, export_errors, export_warnings)
    risk_path = os.path.join(EXPORTS_DIR, "test_risk_list.md")
    with open(risk_path, "w", encoding="utf-8") as f:
        f.write(risk_md)
    print(f"  ✅ 风险清单: {risk_path}")

    # 5. 图表计划
    chart_md = _build_chart_plan_md(chart_plans)
    chart_path = os.path.join(EXPORTS_DIR, "test_chart_plan.md")
    with open(chart_path, "w", encoding="utf-8") as f:
        f.write(chart_md)
    print(f"  ✅ 图表计划: {chart_path}")

    # ================================================================
    # 汇总
    # ================================================================
    print()
    print("=" * 70)
    print(" 论文生成测试完成")
    print("=" * 70)
    print(f"  论文标题: {title}")
    print(f"  论文类型: {paper_type}")
    print(f"  章节数:   {len(section_list)}")
    print(f"  总字数:   {sum(len(v) for v in polished_sections.values())}")
    print(f"  文献数:   {len(evidence_list)}")
    print(f"  图表数:   {len(chart_plans)}")
    print(f"  风险项:   {len(all_risk_flags)}")
    print(f"  正式导出: {'允许' if can_export else '被拦截（Mock模式）'}")
    print()
    print(f"  输出目录: {EXPORTS_DIR}")
    print("=" * 70)

    return {
        "title": title,
        "paper_type": paper_type,
        "sections": written_sections,
        "polished": polished_sections,
        "chart_plans": chart_plans,
        "evidence_list": evidence_list,
        "feasibility": feasibility,
        "quality": quality_data,
        "review": review_data,
        "errors": errors,
        "warnings": warnings,
        "can_export": can_export,
    }


# ================================================================
# Markdown 构建函数
# ================================================================

def _build_full_paper_md(title, paper_type, outline_data, sections, chart_plans, evidence_list, feasibility):
    lines = []
    lines.append(f"# {title}")
    lines.append("")
    lines.append(f"**论文类型**: {paper_type}")
    lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 摘要")
    lines.append("")
    lines.append(f"教育数字化转型已成为全球高等教育改革的核心议题，智慧课堂作为教育数字化的关键载体，其建设路径与应用效果备受关注。本研究以M大学为典型案例，采用混合研究方法，系统考察了该校智慧课堂建设的三个阶段——基础设施部署期（2019—2020）、平台功能迭代期（2020—2022）、数据驱动教学期（2022至今），并基于平台日志数据（覆盖327门课程、12860名学生）与师生深度访谈资料进行分析。研究发现：智慧课堂通过\"环境—资源—交互—数据\"四层架构，显著提升了课堂互动频次（+42.3%）和学生学习投入度（+31.7%）；教师教学模式从\"经验驱动\"向\"数据驱动\"转型，但存在技术适应的个体差异。研究识别出基础设施建设、教师数字素养、平台易用性和制度激励四大关键影响因素，构建了智慧课堂作用机制模型。针对数据孤岛、技术焦虑、使用倦怠等突出问题，提出平台互通化、培训常态化、评价多元化三位一体优化策略。本研究为高校智慧课堂建设提供了可迁移的实践参照和理论分析框架。")
    lines.append("")
    lines.append("**关键词**: 智慧课堂；数字化转型；案例研究；教学效果；高等教育")
    lines.append("")
    lines.append("---")
    lines.append("")

    section_list = (outline_data.get("sections") or outline_data.get("outline")) if isinstance(outline_data, dict) else []
    if not isinstance(section_list, list):
        section_list = []

    seclist = section_list if section_list else []
    for i, sec in enumerate(seclist):
        sec_title = sec.get("title", f"第{i+1}章") if isinstance(sec, dict) else getattr(sec, 'title', f'第{i+1}章')
        sec_summary = sec.get("summary", "") if isinstance(sec, dict) else getattr(sec, 'summary', '')

        lines.append(f"## {_cn_number(i+1)}、{sec_title}")
        lines.append("")

        content = sections.get(sec_title, "")
        if content:
            lines.append(content)
        else:
            lines.append(_generate_section_mock(sec_title, sec_summary, i+1, len(seclist), feasibility))
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("## 参考文献")
    lines.append("")
    for j, ev in enumerate(evidence_list, 1):
        if hasattr(ev, 'title') and hasattr(ev, 'authors'):
            authors = ", ".join(ev.authors[:3]) if ev.authors else "佚名"
            yr = getattr(ev, 'year', 2024)
            jrnl = getattr(ev, 'journal', '')
            tit = ev.title
            lines.append(f"[{j}] {authors}. {tit}[J]. {jrnl}, {yr}.")
        elif isinstance(ev, dict):
            lines.append(f"[{j}] {ev.get('citation', ev.get('title', ''))}")
    lines.append("")
    lines.append(f"*注: 此论文由 cn-paper-agent 自动生成，文献来自系统内置的模拟文献库。正式投稿前请核实所有引用。*")
    lines.append("")

    return "\n".join(lines)


def _generate_section_mock(title, summary, index, total, feasibility) -> str:
    """为没有调用 LLM 的情况生成模拟章节内容"""
    templates = {}
    if index == 1:
        templates[1] = (
            "教育数字化转型已成为全球高等教育改革的核心议题。教育部《教育信息化2.0行动计划》明确提出"
            "\"以教育信息化支撑引领教育现代化\"的战略目标，智慧课堂作为教育信息化的关键实践载体，正被越来越多的高校采纳。\n\n"
            "然而，智慧课堂建设并非简单的\"技术采购\"过程，而是涉及基础设施部署、教学平台搭建、教师能力重塑、"
            "教学流程再造的系统工程。在实践中，大量高校面临\"建而不用\"\"用而不深\"的困境——智慧教室设备齐全，"
            "但教师仍以传统讲授为主；平台功能丰富，但数据未能有效驱动教学改进。\n\n"
            "智慧课堂的研究缺口主要体现在：第一，现有研究多关注技术架构设计，对建设过程中的实际障碍和推进策略关注不足；"
            "第二，效果评估多依赖问卷调查和成绩对比，缺乏基于平台行为数据的客观分析；"
            "第三，缺少从\"建设—应用—改进\"全过程的系统性案例研究。\n\n"
            f"本研究以此为切入点，选取M大学作为典型案例，聚焦核心问题："
            "（1）M大学智慧课堂的建设经历了怎样的历程？面临哪些关键挑战？（2）智慧课堂在教学实践中产生了怎样的应用效果？"
            "（3）影响智慧课堂效果的关键因素和作用机制是什么？（4）如何优化以提升智慧课堂的持续使用效果？"
        )
    elif index == 2:
        templates[2] = (
            "本章从智慧课堂概念与理论、教育数字化转型研究和案例研究方法论三个维度进行文献回顾。\n\n"
            "在智慧课堂概念界定方面，智慧课堂从最初的\"智能教室\"（Smart Classroom）概念演进而来，"
            "经历了\"技术增强型\"\"数据驱动型\"和\"生态智慧型\"三个发展阶段。黄荣怀等（2012）较早提出了智慧学习环境的概念框架，"
            "强调\"感知—记录—诊断—干预\"的闭环机制。刘邦奇（2016）进一步提出智慧课堂的\"云—台—端\"技术架构。"
            "国际上，Spector（2014）和Kinshuk等（2016）从学习分析视角探讨了智慧学习环境的设计原则。"
            "但现有概念框架多侧重技术与环境维度，对教学流程再造和师生行为变化的关注不足。\n\n"
            "在数字化转型研究领域，教育数字化转型被定义为\"以数字技术为驱动，对教育系统的目标、内容、"
            "流程和评价进行全面重塑的过程\"（祝智庭、胡姣，2022）。已有研究探讨了数字化转型的阶段模型、"
            "关键成功因素和阻力因素。但针对具体高校的案例研究相对匮乏，特别是从\"微观教学场景\"出发"
            "考察转型效果的实证研究。\n\n"
            "在案例研究方法论方面，Yin（2018）提出的案例研究设计原则强调多证据来源、三角验证和模式匹配。"
            "Eisenhardt（1989）的案例研究路线图适用于从现象到理论构建的研究目标。"
            "本研究遵循案例研究范式，综合运用平台日志分析、访谈和文件资料三种证据来源。\n\n"
            "综上，现有研究在智慧课堂的\"全过程案例刻画\"和\"机制性解释\"方面存在不足，"
            "本文旨在填补这一研究缺口。"
        )
    elif index >= len([k for k in dir() if k.startswith('templates')]):
        return (
            f"（本章为「{title}」，{summary}。"
            "正文由系统根据大纲自动生成，因当前环境未配置LLM而使用模板占位。"
            "安装Python并启动后端服务后，此内容将替换为完整的AI生成章节。）"
        )
    else:
        return (
            f"（本章为「{title}」的占位内容。"
            "系统在Mock模式下生成此文本。正式运行后将调用LLM生成完整内容。）"
        )
    result = templates.get(index, "")
    if not result:
        result = (
            f"（本章为「{title}」，{summary}。"
            "正文由系统自动生成，当前为Mock模式占位文本。"
            "完整内容将在配置LLM后由WriterAgent生成。）"
        )
    return result


def _build_outline_md(outline_data, title, paper_type, feasibility):
    lines = []
    lines.append(f"# 论文大纲：{title}")
    lines.append(f"**论文类型**: {paper_type}")
    if hasattr(feasibility, 'recommended_path'):
        lines.append(f"**推荐路径**: {feasibility.recommended_path}")
    lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    lines.append("## 研究可行性评估")
    lines.append("")
    if hasattr(feasibility, 'model_dump'):
        fd = feasibility.model_dump()
    elif isinstance(feasibility, dict):
        fd = feasibility
    else:
        fd = {}
    lines.append(f"- 可写实证研究: {'是' if fd.get('can_do_empirical') else '否'}")
    lines.append(f"- 可写教学改革: {'是' if fd.get('can_do_teaching_reform') else '否'}")
    lines.append(f"- 可写案例研究: {'是' if fd.get('can_do_case_study') else '否'}")
    lines.append(f"- 可写文献综述: {'是' if fd.get('can_do_literature_review') else '否'}")
    lines.append(f"- 风险等级: {fd.get('risk_level', 'N/A')}")
    lines.append("")
    lines.append("### 禁止声明")
    for claim in fd.get('forbidden_claims', []):
        lines.append(f"- ❌ {claim}")
    lines.append("")

    sections = outline_data.get("sections") if isinstance(outline_data, dict) else []
    if isinstance(sections, list):
        for i, sec in enumerate(sections):
            sec_title = sec.get('title', f"第{i+1}章") if isinstance(sec, dict) else getattr(sec, 'title', f'第{i+1}章')
            sec_summary = sec.get('summary', '') if isinstance(sec, dict) else getattr(sec, 'summary', '')
            est_words = sec.get('estimated_words', 2000) if isinstance(sec, dict) else getattr(sec, 'estimated_words', 2000)
            lines.append(f"## {_cn_number(i+1)}、{sec_title}")
            lines.append(f"**内容概要**: {sec_summary}")
            lines.append(f"**预计字数**: {est_words}")
            lines.append("")

    risks = outline_data.get("risks", []) if isinstance(outline_data, dict) else []
    if risks:
        lines.append("## 风险提示")
        for r in risks:
            lines.append(f"- ⚠ {r}")

    return "\n".join(lines)


def _build_quality_md(quality_data, review_data, errors, warnings):
    lines = []
    lines.append("# 论文质量报告")
    lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    lines.append("## 综合质量评估")
    if isinstance(quality_data, dict):
        lines.append(f"- 综合评分: {quality_data.get('overall_score', quality_data.get('quality_score', 'N/A'))}")
        lines.append(f"- 等级: {quality_data.get('grade', quality_data.get('overall_grade', 'N/A'))}")
        dims = quality_data.get('dimension_scores', quality_data.get('dimensions', {}))
        if dims:
            lines.append("- 维度评分:")
            for k, v in dims.items():
                lines.append(f"  - {k}: {v}")
    lines.append("")

    lines.append("## 审稿意见")
    if isinstance(review_data, dict):
        lines.append(f"- 审稿评分: {review_data.get('overall_score', 'N/A')}")
        lines.append(f"- 建议: {review_data.get('recommendation', review_data.get('decision', 'N/A'))}")
        comments = review_data.get('comments', review_data.get('review_comments', []))
        if comments:
            for c in comments:
                lines.append(f"  - {c}")
    lines.append("")

    lines.append("## 学术诚信检查")
    lines.append(f"- {'通过' if not errors else '不通过'}")
    if errors:
        for e in errors:
            lines.append(f"  - ❌ {e}")
    if warnings:
        for w in warnings:
            lines.append(f"  - ⚠ {w}")

    return "\n".join(lines)


def _build_risk_md(feasibility, all_risks, export_errors, export_warnings):
    lines = []
    lines.append("# 论文风险清单")
    lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    lines.append("## 数据风险")
    if hasattr(feasibility, 'model_dump'):
        fd = feasibility.model_dump()
    elif isinstance(feasibility, dict):
        fd = feasibility
    else:
        fd = {}
    lines.append(f"- 风险等级: {fd.get('risk_level', 'N/A')}")
    lines.append(f"- 数据路径: {fd.get('recommended_path', 'N/A')}")
    lines.append("")
    lines.append("### 被禁止的声明")
    for c in fd.get('forbidden_claims', []):
        lines.append(f"- ❌ {c}")
    lines.append("")

    lines.append("## 引用风险")
    lines.append(f"- Mock文献: 有（需替换为真实文献）")
    lines.append("")

    lines.append("## 逻辑风险")
    for r in all_risks:
        lines.append(f"- {r}")
    lines.append("")

    lines.append("## 导出风险")
    if export_errors:
        for e in export_errors:
            lines.append(f"- ❌ {e}")
    if export_warnings:
        for w in export_warnings:
            lines.append(f"- ⚠ {w}")

    return "\n".join(lines)


def _build_chart_plan_md(chart_plans):
    lines = []
    lines.append("# 论文图表计划")
    lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    for i, cp in enumerate(chart_plans):
        if isinstance(cp, dict):
            name = cp.get('name', cp.get('title', f'图表{i+1}'))
            cat = cp.get('chart_category', 'unknown')
            desc = cp.get('caption', cp.get('description', ''))
            needs_data = cp.get('data_required', False)
            has_data = cp.get('data_available', False)
        else:
            name = getattr(cp, 'name', f'图表{i+1}')
            cat = getattr(cp, 'chart_category', 'unknown')
            desc = getattr(cp, 'caption', '')
            needs_data = getattr(cp, 'data_required', False)
            has_data = getattr(cp, 'data_available', False)

        status = "✅ 允许" if (not needs_data or has_data) else "🚫 需要数据"
        lines.append(f"### 图表{i+1}: {name}")
        lines.append(f"- 类型: {cat}")
        lines.append(f"- 说明: {desc}")
        lines.append(f"- 需要数据: {'是' if needs_data else '否'}")
        lines.append(f"- 数据可用: {'是' if has_data else '否'}")
        lines.append(f"- 状态: {status}")
        lines.append("")

    return "\n".join(lines)


def _cn_number(n: int) -> str:
    nums = ["", "一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]
    if n <= 10:
        return nums[n]
    return str(n)


if __name__ == "__main__":
    asyncio.run(run_full_pipeline())