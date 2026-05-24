"""
Skill 调度器

管理所有 Skill 的注册、调度与执行：
- 动态注册/注销 Skill
- 异步执行 Skill 并记录日志
- 上下文传递与结果收集
"""

import time
import uuid
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Optional

from .config import PaperType

logger = logging.getLogger(__name__)


@dataclass
class SkillResult:
    """Skill 执行结果"""
    skill_name: str
    success: bool
    data: Any = None
    error: Optional[str] = None
    duration_ms: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class SkillContext:
    """Skill 执行上下文"""
    project_id: str
    paper_type: Optional[PaperType] = None
    outline: Optional[Any] = None
    evidence_map: dict = field(default_factory=dict)
    draft_content: Optional[str] = None
    metadata: dict = field(default_factory=dict)
    previous_results: list[SkillResult] = field(default_factory=list)


class SkillOrchestrator:
    """Skill 调度器"""

    def __init__(self):
        self._registry: dict[str, Callable] = {}
        self._execution_logs: list[SkillResult] = []
        self._skill_metadata: dict[str, dict] = {}

    # ==================== Skill 注册 ====================

    def register(
        self,
        name: str,
        handler: Callable,
        metadata: Optional[dict] = None,
    ) -> None:
        """
        注册一个 Skill

        Args:
            name: Skill 名称（唯一标识）
            handler: 异步执行函数 async def handler(context: SkillContext) -> Any
            metadata: Skill 元信息 {description, version, requires, ...}
        """
        if name in self._registry:
            logger.warning(f"Skill 已存在，将被覆盖: {name}")
        self._registry[name] = handler
        self._skill_metadata[name] = metadata or {}
        logger.info(f"Skill 已注册: {name}")

    def unregister(self, name: str) -> bool:
        """注销一个 Skill"""
        if name in self._registry:
            del self._registry[name]
            self._skill_metadata.pop(name, None)
            logger.info(f"Skill 已注销: {name}")
            return True
        return False

    def list_skills(self) -> list[dict]:
        """列出所有已注册的 Skill"""
        return [
            {
                "name": name,
                "metadata": self._skill_metadata.get(name, {}),
            }
            for name in self._registry
        ]

    def is_registered(self, name: str) -> bool:
        """检查 Skill 是否已注册"""
        return name in self._registry

    # ==================== Skill 执行 ====================

    async def execute_skill(
        self,
        skill_name: str,
        context: SkillContext,
        timeout_seconds: int = 300,
    ) -> SkillResult:
        """
        异步执行指定 Skill

        Args:
            skill_name: Skill 名称
            context: 执行上下文
            timeout_seconds: 超时时间（秒）

        Returns:
            SkillResult 执行结果
        """
        if skill_name not in self._registry:
            msg = f"Skill 未注册: {skill_name}"
            logger.error(msg)
            result = SkillResult(skill_name=skill_name, success=False, error=msg)
            self._execution_logs.append(result)
            return result

        handler = self._registry[skill_name]
        start_time = time.perf_counter()
        logger.info(f"开始执行 Skill: {skill_name} [project={context.project_id}]")

        try:
            import asyncio
            data = await asyncio.wait_for(
                handler(context),
                timeout=timeout_seconds,
            )
            duration_ms = (time.perf_counter() - start_time) * 1000
            result = SkillResult(
                skill_name=skill_name,
                success=True,
                data=data,
                duration_ms=round(duration_ms, 2),
            )
            logger.info(f"Skill 执行成功: {skill_name} [{duration_ms:.0f}ms]")
        except asyncio.TimeoutError:
            duration_ms = (time.perf_counter() - start_time) * 1000
            result = SkillResult(
                skill_name=skill_name,
                success=False,
                error=f"执行超时 ({timeout_seconds}s)",
                duration_ms=round(duration_ms, 2),
            )
            logger.error(f"Skill 执行超时: {skill_name}")
        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            result = SkillResult(
                skill_name=skill_name,
                success=False,
                error=str(e),
                duration_ms=round(duration_ms, 2),
            )
            logger.error(f"Skill 执行异常: {skill_name} - {e}")

        self._execution_logs.append(result)
        context.previous_results.append(result)
        return result

    async def execute_pipeline(
        self,
        skill_names: list[str],
        context: SkillContext,
        stop_on_failure: bool = True,
    ) -> list[SkillResult]:
        """
        按顺序执行一组 Skill（管道模式）

        Args:
            skill_names: Skill 名称列表
            context: 共享上下文（前一个 Skill 的结果可传递给下一个）
            stop_on_failure: 遇到失败是否中止

        Returns:
            所有 Skill 的执行结果列表
        """
        results: list[SkillResult] = []

        for name in skill_names:
            result = await self.execute_skill(name, context)
            results.append(result)
            if stop_on_failure and not result.success:
                logger.warning(f"管道执行中止于: {name}")
                break

        return results

    # ==================== 日志与统计 ====================

    def get_execution_logs(
        self,
        skill_name: Optional[str] = None,
        limit: int = 50,
    ) -> list[SkillResult]:
        """获取执行日志"""
        logs = self._execution_logs
        if skill_name:
            logs = [r for r in logs if r.skill_name == skill_name]
        return logs[-limit:]

    def get_skill_stats(self) -> dict:
        """获取 Skill 执行统计"""
        stats: dict[str, dict] = {}
        for result in self._execution_logs:
            name = result.skill_name
            if name not in stats:
                stats[name] = {"total": 0, "success": 0, "failed": 0, "total_ms": 0.0}
            stats[name]["total"] += 1
            stats[name]["total_ms"] += result.duration_ms
            if result.success:
                stats[name]["success"] += 1
            else:
                stats[name]["failed"] += 1

        for name, data in stats.items():
            data["avg_ms"] = round(data["total_ms"] / data["total"], 2)
            data["success_rate"] = round(data["success"] / data["total"] * 100, 1)

        return stats

    def clear_logs(self) -> None:
        """清除执行日志"""
        self._execution_logs.clear()


# 全局单例
_orchestrator: Optional[SkillOrchestrator] = None


def get_orchestrator() -> SkillOrchestrator:
    """获取 Skill 调度器单例"""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = SkillOrchestrator()
    return _orchestrator


def reset_orchestrator() -> None:
    """重置调度器（测试用）"""
    global _orchestrator
    _orchestrator = None