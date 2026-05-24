"""
中文期刊论文自动研究与写作系统 - API 模块

API 路由：
- wizard_api   : 小白问答（新手引导问答流程）
- outline_api  : 大纲确认（大纲生成与用户确认）
- autopilot_api: 自动驾驶（论文自动生成流程与SSE实时进度）
- result_api   : 结果导出（论文成品查看、Word/Markdown下载、质量报告）
- project_api  : 项目管理（项目列表、详情、删除）
"""

from .wizard_api import router as wizard_router
from .outline_api import router as outline_router
from .autopilot_api import router as autopilot_router
from .result_api import router as result_router
from .project_api import router as project_router

__all__ = [
    "wizard_router",
    "outline_router",
    "autopilot_router",
    "result_router",
    "project_router",
]