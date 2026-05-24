"""
工作流模块（V1.1 工程加固）

提供论文写作流程的编排与持久化能力：
- CheckpointManager: 检查点保存与恢复
- PaperWorkflowGraph: 工作流图结构定义
"""

from .checkpoint import CheckpointManager
from .paper_workflow_graph import PaperWorkflowGraph, NODE_DEFINITIONS

__all__ = [
    "CheckpointManager",
    "PaperWorkflowGraph",
    "NODE_DEFINITIONS",
]