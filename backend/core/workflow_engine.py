"""
核心工作流引擎

实现论文写作流程状态机：
- 状态流转管理
- 合法转换校验
- 用户可见状态过滤
- 回退与重置能力
"""

from collections import defaultdict
from datetime import datetime
from typing import Callable, Optional
import logging

from .config import PaperState, USER_VISIBLE_STATES
from .models import PaperProject, AutopilotProgress

logger = logging.getLogger(__name__)


# ==================== 状态转换图 ====================

# 定义所有合法的状态转换 target -> [source states]
STATE_TRANSITIONS: dict[PaperState, list[PaperState]] = {
    PaperState.BEGINNER_WIZARD: [PaperState.START],
    PaperState.INTENT_PARSED: [PaperState.BEGINNER_WIZARD],
    PaperState.PAPER_TYPE_DECIDED: [PaperState.INTENT_PARSED],
    PaperState.RESEARCH_PLAN_GENERATED: [PaperState.PAPER_TYPE_DECIDED],
    PaperState.OUTLINE_GENERATED: [PaperState.RESEARCH_PLAN_GENERATED, PaperState.PAPER_TYPE_DECIDED],
    PaperState.USER_OUTLINE_FEEDBACK: [PaperState.OUTLINE_GENERATED],
    PaperState.OUTLINE_CONFIRMED: [PaperState.USER_OUTLINE_FEEDBACK, PaperState.OUTLINE_GENERATED],
    PaperState.AUTOPILOT_LITERATURE: [PaperState.OUTLINE_CONFIRMED],
    PaperState.AUTOPILOT_DATA_PLAN: [PaperState.AUTOPILOT_LITERATURE],
    PaperState.AUTOPILOT_ANALYSIS: [PaperState.AUTOPILOT_DATA_PLAN],
    PaperState.AUTOPILOT_CHARTS: [PaperState.AUTOPILOT_ANALYSIS],
    PaperState.AUTOPILOT_WRITING: [PaperState.AUTOPILOT_CHARTS],
    PaperState.AUTOPILOT_POLISHING: [PaperState.AUTOPILOT_WRITING],
    PaperState.AUTOPILOT_CITATION_CHECK: [PaperState.AUTOPILOT_POLISHING],
    PaperState.AUTOPILOT_REVIEW: [PaperState.AUTOPILOT_CITATION_CHECK],
    PaperState.AUTOPILOT_REVISION: [PaperState.AUTOPILOT_REVIEW],
    PaperState.EXPORT_READY: [PaperState.AUTOPILOT_REVISION],
}

# 允许回退到的状态（从当前状态可以回退到哪些状态）
ROLLBACK_ALLOWED: dict[PaperState, list[PaperState]] = {
    PaperState.USER_OUTLINE_FEEDBACK: [PaperState.OUTLINE_GENERATED],
    PaperState.AUTOPILOT_REVISION: [PaperState.AUTOPILOT_REVIEW],
    PaperState.EXPORT_READY: [PaperState.AUTOPILOT_REVISION],
}


class WorkflowEngine:
    """论文写作工作流引擎"""

    def __init__(self):
        self._projects: dict[str, PaperProject] = {}
        self._state_listeners: dict[PaperState, list[Callable]] = defaultdict(list)
        self._global_listeners: list[Callable] = []

    # ==================== 项目管理 ====================

    def register_project(self, project: PaperProject) -> None:
        """注册论文项目"""
        self._projects[project.id] = project
        logger.info(f"项目已注册: {project.id} [{project.title}]")

    def get_project(self, project_id: str) -> Optional[PaperProject]:
        """获取论文项目"""
        return self._projects.get(project_id)

    def list_projects(self) -> list[PaperProject]:
        """列出所有项目"""
        return list(self._projects.values())

    # ==================== 状态转换 ====================

    def can_transition(self, current: PaperState, target: PaperState) -> bool:
        """判断是否可以从当前状态转换到目标状态"""
        allowed_sources = STATE_TRANSITIONS.get(target, [])
        return current in allowed_sources

    def transition(
        self,
        project: PaperProject,
        target_state: PaperState,
        force: bool = False,
    ) -> tuple[bool, str]:
        """
        执行状态转换

        Args:
            project: 论文项目
            target_state: 目标状态
            force: 是否强制转换（跳过合法性校验）

        Returns:
            (是否成功, 消息)
        """
        if not force and not self.can_transition(project.state, target_state):
            msg = (
                f"非法状态转换: {project.state.value} -> {target_state.value}。"
                f"允许的来源状态: {[s.value for s in STATE_TRANSITIONS.get(target_state, [])]}"
            )
            logger.warning(msg)
            return False, msg

        old_state = project.state
        project.state = target_state
        project.updated_at = datetime.now()

        # 更新自动驾驶进度
        if project.autopilot_progress:
            project.autopilot_progress.current_state = target_state

        logger.info(f"状态转换: {old_state.value} -> {target_state.value} [project={project.id}]")
        self._notify_state_change(project, old_state, target_state)

        return True, f"状态已更新: {target_state.value}"

    def rollback(
        self,
        project: PaperProject,
        target_state: PaperState,
    ) -> tuple[bool, str]:
        """
        回退到之前的状态

        Args:
            project: 论文项目
            target_state: 回退目标状态

        Returns:
            (是否成功, 消息)
        """
        allowed = ROLLBACK_ALLOWED.get(project.state, [])
        if target_state not in allowed:
            msg = (
                f"不允许从 {project.state.value} 回退到 {target_state.value}。"
                f"允许回退到: {[s.value for s in allowed]}"
            )
            logger.warning(msg)
            return False, msg

        old_state = project.state
        project.state = target_state
        project.updated_at = datetime.now()
        logger.info(f"状态回退: {old_state.value} -> {target_state.value} [project={project.id}]")
        return True, f"已回退到: {target_state.value}"

    def reset(self, project: PaperProject) -> None:
        """重置项目到初始状态"""
        project.state = PaperState.START
        project.wizard_answers.clear()
        project.outline = None
        project.draft_content = None
        project.evidence_map.clear()
        project.quality_reports.clear()
        project.autopilot_progress = None
        project.updated_at = datetime.now()
        logger.info(f"项目已重置: {project.id}")

    # ==================== 状态查询 ====================

    @staticmethod
    def get_user_visible_states() -> list[PaperState]:
        """获取用户可见的状态列表"""
        return USER_VISIBLE_STATES

    @staticmethod
    def get_state_label(state: PaperState) -> str:
        """获取状态的中文标签"""
        labels: dict[PaperState, str] = {
            PaperState.START: "开始",
            PaperState.BEGINNER_WIZARD: "新手向导",
            PaperState.INTENT_PARSED: "意图已解析",
            PaperState.PAPER_TYPE_DECIDED: "论文类型已确定",
            PaperState.RESEARCH_PLAN_GENERATED: "研究方案已生成",
            PaperState.OUTLINE_GENERATED: "大纲已生成",
            PaperState.USER_OUTLINE_FEEDBACK: "大纲反馈",
            PaperState.OUTLINE_CONFIRMED: "大纲已确认",
            PaperState.AUTOPILOT_LITERATURE: "文献检索",
            PaperState.AUTOPILOT_DATA_PLAN: "数据方案",
            PaperState.AUTOPILOT_ANALYSIS: "数据分析",
            PaperState.AUTOPILOT_CHARTS: "图表生成",
            PaperState.AUTOPILOT_WRITING: "正文撰写",
            PaperState.AUTOPILOT_POLISHING: "文字润色",
            PaperState.AUTOPILOT_CITATION_CHECK: "引用校验",
            PaperState.AUTOPILOT_REVIEW: "综合审查",
            PaperState.AUTOPILOT_REVISION: "修订完善",
            PaperState.EXPORT_READY: "可导出",
        }
        return labels.get(state, state.value)

    @staticmethod
    def is_autopilot_state(state: PaperState) -> bool:
        """判断是否为自动驾驶阶段状态"""
        return state.value.startswith("autopilot_")

    @staticmethod
    def get_next_state(current: PaperState) -> Optional[PaperState]:
        """获取当前状态的默认下一状态"""
        ordered = list(PaperState)
        try:
            idx = ordered.index(current)
            return ordered[idx + 1] if idx + 1 < len(ordered) else None
        except (ValueError, IndexError):
            return None

    # ==================== 事件监听 ====================

    def on_state_change(
        self,
        state: PaperState,
        callback: Callable,
    ) -> None:
        """注册状态变更回调"""
        self._state_listeners[state].append(callback)

    def on_any_state_change(self, callback: Callable) -> None:
        """注册全局状态变更回调"""
        self._global_listeners.append(callback)

    def _notify_state_change(
        self,
        project: PaperProject,
        old_state: PaperState,
        new_state: PaperState,
    ) -> None:
        """通知所有相关监听器"""
        for callback in self._state_listeners.get(new_state, []):
            try:
                callback(project, old_state, new_state)
            except Exception as e:
                logger.error(f"状态监听器异常 [{new_state.value}]: {e}")

        for callback in self._global_listeners:
            try:
                callback(project, old_state, new_state)
            except Exception as e:
                logger.error(f"全局监听器异常: {e}")


# 全局单例
_workflow_engine: Optional[WorkflowEngine] = None


def get_workflow_engine() -> WorkflowEngine:
    """获取工作流引擎单例"""
    global _workflow_engine
    if _workflow_engine is None:
        _workflow_engine = WorkflowEngine()
    return _workflow_engine


def reset_workflow_engine() -> None:
    """重置工作流引擎（测试用）"""
    global _workflow_engine
    _workflow_engine = None