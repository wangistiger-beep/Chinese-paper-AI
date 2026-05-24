"""
自定义异常体系（V1.1 工程加固）

为论文写作流程中可能出现的各类错误定义明确的异常类型,
便于上层统一捕获、记录和恢复。
"""


class AgentOutputValidationError(Exception):
    """Agent 输出校验失败 - 输出结构不符合 Pydantic schema"""
    pass


class EvidenceNotFoundError(Exception):
    """证据未找到 - 引用的 evidence_id 在证据库中不存在"""
    pass


class DataFabricationAttemptError(Exception):
    """伪造数据拦截 - 检测到 LLM 尝试编造不存在的数据"""
    pass


class CitationNotFoundError(Exception):
    """引用不存在 - 论文中引用的文献在参考文献列表中不存在"""
    pass


class StepRecoveryError(Exception):
    """步骤恢复失败 - 工作流步骤执行失败后重试仍失败"""
    pass


class MockPublishBlockedError(Exception):
    """mock 内容禁止导出 - 包含 mock/模拟数据的内容不允许发布"""
    pass


class QualityGateRejectedError(Exception):
    """质量门禁拒绝 - 质量评分未达到最低阈值"""
    pass


class WorkflowStateError(Exception):
    """工作流状态异常 - 非预期的状态转换或断点"""
    pass


class ArtifactNotFoundError(Exception):
    """产物未找到 - 指定的 artifact_id 不存在"""
    pass