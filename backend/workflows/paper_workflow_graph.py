"""
论文工作流图结构（V1.1 工程加固）

定义论文写作工作流的图结构（节点、边、回退路径），
替代纯线性 pipeline，支持条件分支和失败回退。

每个节点包含：
- 前置节点（依赖）
- 后置节点（下一跳）
- 可重试标记
- 超时配置
"""

from typing import Any


# ==================== 节点定义 ====================

NODE_DEFINITIONS: dict[str, dict[str, Any]] = {
    # ===== 向导阶段 =====
    "beginner_wizard": {
        "label": "新手向导",
        "description": "引导用户回答基础问题",
        "prerequisites": [],
        "next_on_success": "intent_parsing",
        "next_on_failure": None,
        "retryable": True,
        "max_retries": 3,
        "timeout_seconds": 600,
        "artifact_type": "wizard_answers",
    },
    "intent_parsing": {
        "label": "意图解析",
        "description": "将用户回答解析为结构化研究意图",
        "prerequisites": ["beginner_wizard"],
        "next_on_success": "feasibility_check",
        "next_on_failure": "beginner_wizard",
        "retryable": True,
        "max_retries": 2,
        "timeout_seconds": 120,
        "artifact_type": "research_intent",
    },

    # ===== 可行性决策 =====
    "feasibility_check": {
        "label": "可行性评估",
        "description": "评估研究可行性，确定论文类型范围",
        "prerequisites": ["intent_parsing"],
        "next_on_success": "paper_type_decision",
        "next_on_failure": "beginner_wizard",
        "retryable": True,
        "max_retries": 2,
        "timeout_seconds": 120,
        "artifact_type": "research_plan",
    },
    "paper_type_decision": {
        "label": "论文类型决策",
        "description": "根据可行性和意图确定论文类型",
        "prerequisites": ["feasibility_check"],
        "next_on_success": "outline_generation",
        "next_on_failure": "feasibility_check",
        "retryable": True,
        "max_retries": 2,
        "timeout_seconds": 120,
        "artifact_type": "paper_type_decision",
    },

    # ===== 大纲阶段 =====
    "outline_generation": {
        "label": "大纲生成",
        "description": "基于论文类型和期刊画像生成大纲",
        "prerequisites": ["paper_type_decision"],
        "next_on_success": "user_outline_review",
        "next_on_failure": "paper_type_decision",
        "retryable": True,
        "max_retries": 3,
        "timeout_seconds": 180,
        "artifact_type": "outline",
    },
    "user_outline_review": {
        "label": "大纲确认",
        "description": "用户审核并确认大纲",
        "prerequisites": ["outline_generation"],
        "next_on_success": "literature_search",
        "next_on_failure": "outline_generation",
        "retryable": True,
        "max_retries": 99,
        "timeout_seconds": 3600,
        "artifact_type": "outline",
    },

    # ===== 自动驾驶阶段 =====
    "literature_search": {
        "label": "文献检索",
        "description": "检索关联文献",
        "prerequisites": ["user_outline_review"],
        "next_on_success": "data_assessment",
        "next_on_failure": None,
        "retryable": True,
        "max_retries": 2,
        "timeout_seconds": 300,
        "artifact_type": "literature_search_result",
    },
    "data_assessment": {
        "label": "数据评估",
        "description": "评估可用数据，生成数据方案",
        "prerequisites": ["literature_search"],
        "next_on_success": "chart_planning",
        "next_on_failure": "literature_search",
        "retryable": True,
        "max_retries": 2,
        "timeout_seconds": 120,
        "artifact_type": "data_assessment",
    },
    "chart_planning": {
        "label": "图表规划",
        "description": "规划论文图表（数据图/理论模型图）",
        "prerequisites": ["data_assessment"],
        "next_on_success": "section_writing",
        "next_on_failure": "data_assessment",
        "retryable": True,
        "max_retries": 2,
        "timeout_seconds": 120,
        "artifact_type": "chart_plan",
    },
    "section_writing": {
        "label": "正文撰写",
        "description": "逐章节撰写论文正文",
        "prerequisites": ["chart_planning"],
        "next_on_success": "literature_review_writing",
        "next_on_failure": "chart_planning",
        "retryable": True,
        "max_retries": 3,
        "timeout_seconds": 600,
        "artifact_type": "section_draft",
    },
    "literature_review_writing": {
        "label": "文献综述撰写",
        "description": "撰写文献综述章节",
        "prerequisites": ["section_writing"],
        "next_on_success": "full_draft_assembly",
        "next_on_failure": "section_writing",
        "retryable": True,
        "max_retries": 2,
        "timeout_seconds": 300,
        "artifact_type": "literature_review",
    },
    "full_draft_assembly": {
        "label": "全文组装",
        "description": "组装各章节为完整论文初稿",
        "prerequisites": ["literature_review_writing"],
        "next_on_success": "polishing",
        "next_on_failure": "section_writing",
        "retryable": True,
        "max_retries": 3,
        "timeout_seconds": 180,
        "artifact_type": "full_draft",
    },

    # ===== 润色与校验 =====
    "polishing": {
        "label": "文字润色",
        "description": "学术语言润色与格式规范化",
        "prerequisites": ["full_draft_assembly"],
        "next_on_success": "citation_check",
        "next_on_failure": "full_draft_assembly",
        "retryable": True,
        "max_retries": 2,
        "timeout_seconds": 300,
        "artifact_type": "polished_draft",
    },
    "citation_check": {
        "label": "引用校验",
        "description": "校验引用格式与文献一致性",
        "prerequisites": ["polishing"],
        "next_on_success": "review",
        "next_on_failure": "polishing",
        "retryable": True,
        "max_retries": 3,
        "timeout_seconds": 180,
        "artifact_type": "citation_check",
    },

    # ===== 审查反馈 =====
    "review": {
        "label": "综合审查",
        "description": "模拟期刊审稿",
        "prerequisites": ["citation_check"],
        "next_on_success": "revision",
        "next_on_failure": "section_writing",
        "retryable": True,
        "max_retries": 2,
        "timeout_seconds": 300,
        "artifact_type": "review_report",
    },
    "revision": {
        "label": "修订完善",
        "description": "根据审查意见修订论文",
        "prerequisites": ["review"],
        "next_on_success": "quality_assessment",
        "next_on_failure": "review",
        "retryable": True,
        "max_retries": 3,
        "timeout_seconds": 600,
        "artifact_type": "revision_log",
    },

    # ===== 最终检查 =====
    "quality_assessment": {
        "label": "质量评估",
        "description": "最终质量综合评估",
        "prerequisites": ["revision"],
        "next_on_success": "export",
        "next_on_failure": "revision",
        "retryable": True,
        "max_retries": 2,
        "timeout_seconds": 180,
        "artifact_type": "quality_report",
    },
    "export": {
        "label": "导出",
        "description": "导出Word文档",
        "prerequisites": ["quality_assessment"],
        "next_on_success": None,
        "next_on_failure": "quality_assessment",
        "retryable": True,
        "max_retries": 3,
        "timeout_seconds": 120,
        "artifact_type": "final_paper",
    },
}

# 工作流结构版本
WORKFLOW_GRAPH_VERSION = "1.1"


class PaperWorkflowGraph:
    """论文工作流图结构"""

    def __init__(self):
        self.nodes = NODE_DEFINITIONS
        self.version = WORKFLOW_GRAPH_VERSION

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        """获取节点定义"""
        return self.nodes.get(node_id)

    def get_prerequisites(self, node_id: str) -> list[str]:
        """获取节点的前置依赖"""
        node = self.get_node(node_id)
        return node.get("prerequisites", []) if node else []

    def get_next_node(self, node_id: str, success: bool = True) -> str | None:
        """获取下一个节点"""
        node = self.get_node(node_id)
        if not node:
            return None
        key = "next_on_success" if success else "next_on_failure"
        return node.get(key)

    def is_retryable(self, node_id: str) -> bool:
        """节点是否可重试"""
        node = self.get_node(node_id)
        return node.get("retryable", True) if node else False

    def get_max_retries(self, node_id: str) -> int:
        """获取节点最大重试次数"""
        node = self.get_node(node_id)
        return node.get("max_retries", 3) if node else 3

    def get_timeout(self, node_id: str) -> int:
        """获取节点超时时间（秒）"""
        node = self.get_node(node_id)
        return node.get("timeout_seconds", 300) if node else 300

    def get_artifact_type(self, node_id: str) -> str:
        """获取节点产出的产物类型"""
        node = self.get_node(node_id)
        return node.get("artifact_type", "") if node else ""

    def get_ordered_node_ids(self) -> list[str]:
        """获取拓扑排序后的节点ID列表"""
        return list(self.nodes.keys())

    def build_forward_path(
        self,
        current_node_id: str,
        target_node_id: str,
    ) -> list[str]:
        """
        构建从当前节点到目标节点的前进路径

        Args:
            current_node_id: 当前节点ID
            target_node_id: 目标节点ID

        Returns:
            路径上的节点ID列表（含当前、不含目标）
        """
        path = []
        node_id = current_node_id

        visited: set[str] = set()
        while node_id and node_id != target_node_id:
            if node_id in visited:
                break
            visited.add(node_id)
            path.append(node_id)
            node_id = self.get_next_node(node_id, success=True)

        return path

    def get_node_count(self) -> int:
        """获取节点总数"""
        return len(self.nodes)

    def list_nodes(self) -> list[dict[str, Any]]:
        """列出所有节点的简要信息"""
        return [
            {
                "node_id": node_id,
                "label": info["label"],
                "description": info["description"],
                "prerequisites": info.get("prerequisites", []),
                "artifact_type": info.get("artifact_type", ""),
            }
            for node_id, info in self.nodes.items()
        ]