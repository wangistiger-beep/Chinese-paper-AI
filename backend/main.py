"""
中文期刊论文自动研究与写作系统 - FastAPI 主应用入口
"""

import os
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from core.config import get_config
from core.skill_orchestrator import get_orchestrator
from core.workflow_engine import get_workflow_engine

from api.wizard_api import router as wizard_router
from api.outline_api import router as outline_router
from api.autopilot_api import router as autopilot_router
from api.result_api import router as result_router
from api.project_api import router as project_router
from api.material_api import router as material_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    启动时初始化 SkillOrchestrator 并注册所有 Skill
    """
    logger.info("正在初始化 SkillOrchestrator 并注册 Skill...")
    orchestrator = get_orchestrator()
    workflow = get_workflow_engine()

    from skills import SKILL_REGISTRY, SKILL_METADATA

    for name, module in SKILL_REGISTRY.items():
        if hasattr(module, "execute"):
            metadata = SKILL_METADATA.get(name, {})
            orchestrator.register(
                name=name,
                handler=module.execute,
                metadata=metadata,
            )

    logger.info(f"已注册 {len(orchestrator.list_skills())} 个 Skill")
    logger.info("系统初始化完成，等待请求...")

    yield

    logger.info("系统正在关闭...")


app = FastAPI(
    title="中文期刊论文自动研究与写作系统",
    description="AI驱动的学术论文全流程自动化写作平台",
    version="1.0.0",
    lifespan=lifespan,
)

# ==================== CORS 配置 ====================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:8080",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== 挂载路由 ====================

app.include_router(wizard_router)
app.include_router(outline_router)
app.include_router(autopilot_router)
app.include_router(result_router)
app.include_router(project_router)
app.include_router(material_router)


# ==================== 健康检查 ====================

@app.get("/health")
async def health_check():
    """系统健康检查端点"""
    config = get_config()
    orchestrator = get_orchestrator()
    workflow = get_workflow_engine()

    return {
        "status": "healthy",
        "version": "1.0.0",
        "skills_registered": len(orchestrator.list_skills()),
        "projects_count": len(workflow.list_projects()),
        "mock_mode": config.llm.mock_mode,
    }


# ==================== 静态文件服务（导出文件下载） ====================

_EXPORT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "storage", "exports"
)
os.makedirs(_EXPORT_DIR, exist_ok=True)

app.mount("/exports", StaticFiles(directory=_EXPORT_DIR), name="exports")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)