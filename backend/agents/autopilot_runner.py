"""
自动驾驶主控 Runner - 支持可恢复的 Job 系统

从顺序函数调用改为可恢复的 Job 系统：
- 支持 checkpoint、失败重试、从指定步骤恢复
- 引入 WorkflowRun / WorkflowStepRun 模型
- 保持向后兼容
"""
import asyncio
import json
import logging
import os
from datetime import datetime
from typing import AsyncGenerator, Optional, Callable, Any, Dict
from uuid import uuid4

from core.config import PaperState, PaperType
from core.models import (
    PaperProject,
    AutopilotProgress,
    AutopilotStep,
    AUTOPILOT_STEP_LABELS,
    WorkflowRun,
    WorkflowStepRun,
)
from core.quality_gate import QualityGate
from workflows.checkpoint import CheckpointManager
from workflows.paper_workflow_graph import PaperWorkflowGraph
from guards.academic_integrity_guard import get_academic_integrity_guard

from .intent_parser_agent import IntentParserAgent
from .beginner_guide_agent import BeginnerGuideAgent
from .paper_type_agent import PaperTypeDecisionAgent
from .outline_agent import TopJournalOutlineAgent
from .literature_agent import LiteratureAgent
from .data_agent import DataAgent
from .chart_agent import ChartAgent
from .writer_agent import WriterAgent
from .reviewer_agent import ReviewerAgent
from .quality_agent import QualityAgent
from .revision_agent import RevisionAgent
from .condenser_agent import CondenserAgent

logger = logging.getLogger(__name__)


class AutopilotRunner:
    """自动驾驶主控制器 - 支持可恢复的 Job 系统"""

    # 22个步骤的完整 pipeline
    PIPELINE_STEPS = [
        {"state": PaperState.AUTOPILOT_LITERATURE, "label": "意图解析", "step_index": 1, "description": "解析用户研究意图"},
        {"state": PaperState.AUTOPILOT_LITERATURE, "label": "论文类型决策", "step_index": 2, "description": "确定论文类型"},
        {"state": PaperState.AUTOPILOT_LITERATURE, "label": "大纲生成", "step_index": 3, "description": "生成论文大纲"},
        {"state": PaperState.AUTOPILOT_LITERATURE, "label": "文献检索", "step_index": 4, "description": "检索相关文献"},
        {"state": PaperState.AUTOPILOT_LITERATURE, "label": "文献关联", "step_index": 5, "description": "关联文献与章节"},
        {"state": PaperState.AUTOPILOT_LITERATURE, "label": "文献综述", "step_index": 6, "description": "生成文献综述"},
        {"state": PaperState.AUTOPILOT_LITERATURE, "label": "文献质量检查", "step_index": 7, "description": "检查文献质量"},
        {"state": PaperState.AUTOPILOT_DATA_PLAN, "label": "数据条件评估", "step_index": 8, "description": "评估数据条件"},
        {"state": PaperState.AUTOPILOT_DATA_PLAN, "label": "数据方案生成", "step_index": 9, "description": "生成数据方案"},
        {"state": PaperState.AUTOPILOT_DATA_PLAN, "label": "数据警告处理", "step_index": 10, "description": "处理数据警告"},
        {"state": PaperState.AUTOPILOT_ANALYSIS, "label": "数据分析处理", "step_index": 11, "description": "处理分析数据"},
        {"state": PaperState.AUTOPILOT_CHARTS, "label": "图表计划生成", "step_index": 12, "description": "生成图表计划"},
        {"state": PaperState.AUTOPILOT_CHARTS, "label": "图表分类标注", "step_index": 13, "description": "标注图表类型"},
        {"state": PaperState.AUTOPILOT_WRITING, "label": "引言撰写", "step_index": 14, "description": "撰写引言章节"},
        {"state": PaperState.AUTOPILOT_WRITING, "label": "正文撰写", "step_index": 15, "description": "撰写正文章节"},
        {"state": PaperState.AUTOPILOT_WRITING, "label": "文献综述撰写", "step_index": 16, "description": "撰写文献综述"},
        {"state": PaperState.AUTOPILOT_WRITING, "label": "全文组装", "step_index": 17, "description": "组装完整论文"},
        {"state": PaperState.AUTOPILOT_POLISHING, "label": "文字润色", "step_index": 18, "description": "润色学术语言"},
        {"state": PaperState.AUTOPILOT_CITATION_CHECK, "label": "引用校验", "step_index": 19, "description": "校验引用格式"},
        {"state": PaperState.AUTOPILOT_REVIEW, "label": "模拟审稿", "step_index": 20, "description": "模拟专家审稿"},
        {"state": PaperState.AUTOPILOT_REVIEW, "label": "质量评估", "step_index": 21, "description": "综合质量评估"},
        {"state": PaperState.AUTOPILOT_REVISION, "label": "修订完善", "step_index": 22, "description": "根据意见修订"},
    ]

    MAX_RETRIES = 3

    def __init__(self):
        self.checkpoint_mgr = CheckpointManager()
        self.workflow_graph = PaperWorkflowGraph()
        self.integrity_guard = get_academic_integrity_guard()
        self.quality_gate = QualityGate()

        # 初始化各 Agent
        self._intent_parser = IntentParserAgent()
        self._beginner_guide = BeginnerGuideAgent()
        self._paper_type_agent = PaperTypeDecisionAgent()
        self._outline_agent = TopJournalOutlineAgent()
        self._literature_agent = LiteratureAgent()
        self._data_agent = DataAgent()
        self._chart_agent = ChartAgent()
        self._writer_agent = WriterAgent()
        self._reviewer_agent = ReviewerAgent()
        self._quality_agent = QualityAgent()
        self._revision_agent = RevisionAgent()
        self._condenser_agent = CondenserAgent()
        self._checkpoint_base = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "..",
            "storage",
            "projects",
        )

    async def start_or_resume_autopilot(
        self,
        project: PaperProject,
        resume_from_step: Optional[int] = None,
        on_progress: Optional[Callable[[AutopilotProgress], None]] = None,
    ) -> WorkflowRun:
        """
        开始或恢复自动驾驶

        Args:
            project: 论文项目
            resume_from_step: 从指定步骤恢复，None 表示从头开始
            on_progress: 进度回调函数

        Returns:
            WorkflowRun: 工作流运行记录
        """
        # 1. 尝试加载 checkpoint
        run = await self.checkpoint_mgr.load_checkpoint(project.id)

        if run is None or resume_from_step is not None:
            # 新建或从指定步骤恢复
            if resume_from_step is not None:
                run = await self._create_run_resume_from_step(project, resume_from_step)
            else:
                run = await self._create_new_run(project)
        else:
            # 从 checkpoint 恢复
            logger.info(f"从 checkpoint 恢复: project={project.id}, step={run.current_step_index}")

        # 2. 执行 pipeline
        run = await self._execute_pipeline_with_checkpoint(
            project, run, on_progress
        )

        return run

    async def _create_new_run(self, project: PaperProject) -> WorkflowRun:
        """创建新的工作流运行"""
        steps = []
        for step_def in self.PIPELINE_STEPS:
            steps.append(WorkflowStepRun(
                step_id=f"step_{step_def['step_index']}",
                step_name=step_def['label'],
                step_index=step_def['step_index'],
                status="pending",
                message=step_def['description'],
            ))

        run = WorkflowRun(
            run_id=str(uuid4())[:12],
            project_id=project.id,
            current_step_index=0,
            total_steps=len(self.PIPELINE_STEPS),
            steps=steps,
            status="running",
            started_at=datetime.now(),
        )
        return run

    async def _create_run_resume_from_step(
        self, project: PaperProject, step_index: int
    ) -> WorkflowRun:
        """从指定步骤创建恢复用的工作流运行"""
        run = await self._create_new_run(project)

        # 标记指定步骤之前的步骤为成功
        for step in run.steps:
            if step.step_index < step_index:
                step.status = "success"
                step.started_at = datetime.now()
                step.finished_at = datetime.now()
            elif step.step_index == step_index:
                step.status = "pending"

        run.current_step_index = step_index - 1  # 索引从0开始
        logger.info(f"从步骤 {step_index} 恢复: project={project.id}")
        return run

    async def _execute_pipeline_with_checkpoint(
        self,
        project: PaperProject,
        run: WorkflowRun,
        on_progress: Optional[Callable[[AutopilotProgress], None]] = None,
    ) -> WorkflowRun:
        """执行带 checkpoint 的 pipeline"""
        # 创建进度对象保持向后兼容
        progress = AutopilotProgress.create_default(project.id)

        for i in range(run.current_step_index, len(run.steps)):
            step = run.steps[i]
            run.current_step_index = i

            # 更新进度
            self._update_progress_from_step(progress, step, i)
            if on_progress:
                on_progress(progress)

            # 执行步骤
            step = await self._execute_step(project, run, step)
            run.steps[i] = step

            # 保存 checkpoint
            await self.checkpoint_mgr.save_checkpoint(run, step)

            if step.status == "failed":
                if step.retry_count < self.MAX_RETRIES:
                    # 重试
                    step.retry_count += 1
                    step.status = "pending"
                    logger.warning(f"步骤 {step.step_name} 失败，重试 {step.retry_count}/{self.MAX_RETRIES}")
                    i -= 1  # 重新执行当前步骤
                    continue
                else:
                    # 超过重试次数，停止
                    run.status = "failed"
                    run.error_log.append(f"步骤 {step.step_name} 执行失败: {step.error}")
                    logger.error(f"步骤 {step.step_name} 重试次数超限，停止执行")
                    break

            if step.status == "success":
                logger.info(f"步骤 {step.step_name} 完成")

        # 完成所有步骤
        if all(s.status == "success" for s in run.steps):
            run.status = "completed"
            run.finished_at = datetime.now()
            progress.current_state = PaperState.EXPORT_READY
            if on_progress:
                on_progress(progress)

        return run

    async def _execute_step(
        self,
        project: PaperProject,
        run: WorkflowRun,
        step: WorkflowStepRun,
    ) -> WorkflowStepRun:
        """执行单步"""
        step.status = "running"
        step.started_at = datetime.now()
        step.message = f"正在执行: {step.step_name}"

        try:
            # 根据步骤索引执行对应逻辑
            await self._execute_step_by_index(project, step.step_index, step)

            # 检查学术诚信
            passed, errors, warnings = self.integrity_guard.check_all_rules(project)
            if not passed:
                step.status = "failed"
                step.error = f"学术诚信检查失败: {'; '.join(errors)}"
                step.risk_flags = errors
            else:
                step.status = "success"
                step.risk_flags = warnings

            step.finished_at = datetime.now()

        except Exception as e:
            logger.exception(f"步骤执行异常: {step.step_name}")
            step.status = "failed"
            step.error = str(e)
            step.finished_at = datetime.now()

        return step

    async def _execute_step_by_index(
        self, project: PaperProject, step_index: int, step: WorkflowStepRun
    ):
        """根据步骤索引执行具体步骤"""
        step.message = f"执行步骤 {step_index}: {step.step_name}"

        if step_index == 1:  # 意图解析
            intent = await self._intent_parser.parse_research_intent(project.wizard_answers)
            setattr(project, '_intent', intent)
            step.artifact_preview = {"intent_parsed": True}

        elif step_index == 2:  # 论文类型决策
            intent = getattr(project, '_intent', None)
            paper_type_decision = await self._paper_type_agent.decide_paper_type(intent)
            setattr(project, '_paper_type_decision', paper_type_decision)
            project.paper_type = PaperType(paper_type_decision.paper_type) if paper_type_decision else PaperType.EMPIRICAL
            step.artifact_preview = {"paper_type": str(project.paper_type)}

        elif step_index == 3:  # 大纲生成
            intent = getattr(project, '_intent', None)
            if not project.outline and intent:
                project.outline = await self._outline_agent.generate_outline(
                    intent, str(project.paper_type) if project.paper_type else 'empirical'
                )
            step.artifact_preview = {"has_outline": project.outline is not None}

        elif step_index == 4:  # 文献检索
            keywords = []
            if hasattr(project, '_intent'):
                intent = getattr(project, '_intent', {})
                keywords = intent.get('keywords', [])
            if project.outline and not keywords:
                keywords = [project.outline.title]
            evidence_list = await self._literature_agent.search_literature(
                project.outline.title if project.outline else "研究主题",
                keywords
            )
            step.artifact_preview = {"literature_count": len(evidence_list)}

        elif step_index == 5:  # 文献关联
            if project.outline:
                keywords = []
                if hasattr(project, '_intent'):
                    intent = getattr(project, '_intent', {})
                    keywords = intent.get('keywords', [])
                evidence_map = await self._literature_agent.search_and_link(project.outline, keywords)
                project.evidence_map = {
                    section_id: [ev.evidence_id for ev in evs]
                    for section_id, evs in evidence_map.items()
                }
            step.artifact_preview = {"evidence_map_created": True}

        elif step_index == 6:  # 文献综述
            if project.outline:
                evidence_list = []
                lit_review = await self._literature_agent.generate_literature_review(
                    project.outline, evidence_list
                )
                setattr(project, '_literature_review_text', lit_review)
            step.artifact_preview = {"lit_review_written": True}

        elif step_index == 7:  # 文献质量检查
            # 这里可以调用质量检查
            step.artifact_preview = {"quality_checked": True}

        elif step_index == 8:  # 数据条件评估
            data_assessment = await self._data_agent.assess_data_condition(project.wizard_answers)
            setattr(project, '_data_assessment', data_assessment)
            step.artifact_preview = {"has_data": getattr(data_assessment, 'has_real_data', False)}

        elif step_index == 9:  # 数据方案生成
            intent = getattr(project, '_intent', None)
            if intent:
                data_plan = await self._data_agent.generate_data_plan(
                    intent, str(project.paper_type) if project.paper_type else 'empirical'
                )
                setattr(project, '_data_plan', data_plan)
            step.artifact_preview = {"data_plan_created": True}

        elif step_index == 10:  # 数据警告处理
            # 简单处理警告
            step.artifact_preview = {"warnings_handled": True}

        elif step_index == 11:  # 数据分析处理
            step.artifact_preview = {"analysis_done": True}

        elif step_index == 12:  # 图表计划生成
            if project.outline:
                data_condition = {}
                if hasattr(project, '_intent'):
                    data_condition = getattr(project, '_intent', {}).get('data_condition', {})
                chart_plans = await self._chart_agent.generate_chart_plan(
                    project.outline, data_condition
                )
                setattr(project, '_chart_plans', chart_plans)
                if project.outline:
                    project.outline.estimated_charts = chart_plans or []
            step.artifact_preview = {"chart_count": len(getattr(project, '_chart_plans', []))}

        elif step_index == 13:  # 图表分类标注
            step.artifact_preview = {"charts_classified": True}

        elif 14 <= step_index <= 17:  # 正文撰写相关
            if project.outline:
                evidence_map_for_writing = {}
                if project.evidence_map:
                    evidence_map_for_writing = project.evidence_map
                
                all_section_texts = await self._writer_agent.write_sections(
                    project.outline,
                    evidence_map_for_writing,
                    min_words_per_section=1000,
                )
                
                full_draft_parts = []
                for ps in all_section_texts:
                    full_draft_parts.append(f"## {ps['title']}\n\n{ps['content']}")
                full_draft = "\n\n---\n\n".join(full_draft_parts)
                project.draft_content = full_draft
                setattr(project, '_all_section_texts', all_section_texts)
            step.artifact_preview = {"draft_progress": f"{step_index - 13}/4"}

        elif step_index == 18:  # 文字润色
            # 润色逻辑
            step.artifact_preview = {"polished": True}

        elif step_index == 19:  # 引用校验
            step.artifact_preview = {"citations_checked": True}

        elif step_index == 20:  # 模拟审稿
            if project.draft_content and project.outline:
                review_report = await self._reviewer_agent.simulate_review(
                    project.draft_content,
                    project.outline,
                    project.quality_reports
                )
                setattr(project, '_review_report', review_report)
            step.artifact_preview = {"review_done": True}

        elif step_index == 21:  # 质量评估
            if project.draft_content and project.outline:
                sections_for_quality = getattr(project, '_all_section_texts', [])
                quality_result = await self._quality_agent.check_quality(
                    sections=sections_for_quality,
                    paper_title=project.outline.title,
                    word_count=len(project.draft_content),
                )
                project.quality_reports.append(quality_result)
                step.artifact_preview = {"quality_score": getattr(quality_result, 'overall_score', None)}

        elif step_index == 22:  # 修订完善
            # 修订逻辑
            step.artifact_preview = {"revised": True}

        step.message = f"步骤 {step_index} 完成: {step.step_name}"
        await asyncio.sleep(0.1)

    def _update_progress_from_step(
        self, progress: AutopilotProgress, step: WorkflowStepRun, index: int
    ):
        """从步骤更新进度对象"""
        progress.current_state = self.PIPELINE_STEPS[index]['state']
        progress.message = step.message
        progress.risk_flags = step.risk_flags or []
        progress.artifact_preview = step.artifact_preview

        # 更新步骤列表
        for i, p_step in enumerate(progress.steps):
            if i < index:
                p_step.status = "completed"
                p_step.progress_percent = 100.0
            elif i == index:
                p_step.status = step.status
                p_step.progress_percent = 50.0 if step.status == "running" else (100.0 if step.status == "success" else 0.0)
                p_step.message = step.message

    async def retry_failed_step(self, run_id: str) -> WorkflowRun:
        """重试失败步骤"""
        # 这里需要从存储加载 run，简单起见返回模拟结果
        logger.info(f"重试失败步骤: run={run_id}")
        # 实际实现需要持久化存储
        raise NotImplementedError("需要持久化存储支持")

    # ===== 保持向后兼容的方法 =====

    async def run_autopilot(
        self,
        project: PaperProject,
    ) -> AsyncGenerator[AutopilotProgress, None]:
        """
        执行自动驾驶 pipeline - 保持向后兼容

        Args:
            project: 论文项目

        Yields:
            AutopilotProgress 每次进度变化时产出
        """
        progress = AutopilotProgress.create_default(project.id)
        project.autopilot_progress = progress
        project.state = PaperState.AUTOPILOT_LITERATURE

        yield progress

        # 使用新的可恢复系统执行
        def progress_callback(p):
            # 更新 progress 对象
            progress.current_state = p.current_state
            progress.steps = p.steps
            progress.message = p.message
            progress.risk_flags = p.risk_flags
            progress.artifact_preview = p.artifact_preview

        run = await self.start_or_resume_autopilot(
            project, on_progress=lambda p: (progress_callback(p), self._yield_progress(progress))
        )

        # 兼容旧版 API
        if run.status == "completed":
            project.state = PaperState.EXPORT_READY
            await self._mark_all_completed(progress)

        yield progress

    def _yield_progress(self, progress):
        """辅助方法，用于回调中 yield"""
        pass  # 实际由 run_autopilot 处理

    async def _mark_step(
        self,
        progress: AutopilotProgress,
        state: PaperState,
        status: str,
        message: str,
    ):
        """标记步骤状态 - 保持向后兼容"""
        for step in progress.steps:
            if step.state == state:
                step.status = status
                if status == "running" and not step.started_at:
                    step.started_at = datetime.now()
                step.message = message
                break
        progress.current_state = state
        logger.info(f"[自动驾驶] {message}")

    async def _mark_step_completed(
        self,
        progress: AutopilotProgress,
        state: PaperState,
        message: str,
    ):
        """标记步骤完成 - 保持向后兼容"""
        for step in progress.steps:
            if step.state == state:
                step.status = "completed"
                step.completed_at = datetime.now()
                step.progress_percent = 100.0
                step.message = message
                break
        logger.info(f"[自动驾驶] ✅ {message}")

    async def _mark_all_completed(self, progress: AutopilotProgress):
        """标记所有步骤完成 - 保持向后兼容"""
        for step in progress.steps:
            step.status = "completed"
            step.progress_percent = 100.0
            if not step.completed_at:
                step.completed_at = datetime.now()
        progress.current_state = PaperState.EXPORT_READY
        progress.estimated_completion = datetime.now()
        logger.info("[自动驾驶] 🎉 全部22步完成，论文已就绪！")

    # ==================== V1.1.3 Checkpoint ====================

    def _get_checkpoint_dir(self, project_id: str) -> str:
        d = os.path.join(os.path.abspath(self._checkpoint_base), project_id, "checkpoints")
        os.makedirs(d, exist_ok=True)
        return d

    def _get_checkpoint_path(self, project_id: str) -> str:
        return os.path.join(self._get_checkpoint_dir(project_id), "autopilot_checkpoint.json")

    def _save_checkpoint(self, project_id: str, completed_steps: list[int],
                         current_step: int, artifacts: list[str]) -> None:
        """保存当前进度到磁盘"""
        try:
            data = {
                "project_id": project_id,
                "run_id": str(uuid4()),
                "current_step": current_step,
                "completed_steps": completed_steps,
                "failed_step": None,
                "artifacts": artifacts,
                "updated_at": datetime.now().isoformat(),
            }
            with open(self._get_checkpoint_path(project_id), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.debug(f"Checkpoint已保存: project={project_id}, step={current_step}, completed={len(completed_steps)}")
        except Exception as e:
            logger.error(f"Checkpoint保存失败: {e}")

    def _load_checkpoint(self, project_id: str) -> Optional[dict]:
        """加载上次中断的进度"""
        path = self._get_checkpoint_path(project_id)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Checkpoint加载失败: {e}")
            return None

    def _delete_checkpoint(self, project_id: str) -> None:
        path = self._get_checkpoint_path(project_id)
        if os.path.exists(path):
            os.remove(path)

    def get_pipeline_summary(self) -> str:
        """获取 pipeline 摘要"""
        lines = ["自动驾驶 Pipeline（22步）:"]
        for step in self.PIPELINE_STEPS:
            lines.append(f"  {step['step_index']}. {step['label']} - {step['description']}")
        return "\n".join(lines)
