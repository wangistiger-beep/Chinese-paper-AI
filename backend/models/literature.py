"""
文献模型（V1.1.3 新增）

区分 Mock 候选方向 与 正式文献条目，
确保 Mock 模式不再输出伪造的 GB/T 7714 参考文献。
"""

import uuid
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class VerificationStatus(str, Enum):
    MOCK_DIRECTION = "mock_direction"
    USER_UPLOADED = "user_uploaded"
    VERIFIED = "verified"
    NEEDS_CHECK = "needs_check"
    INVALID = "invalid"


class LiteratureCandidateDirection(BaseModel):
    direction_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    topic: str = Field(default="", description="候选文献方向主题")
    keywords_cn: list[str] = Field(default_factory=list, description="中文关键词")
    keywords_en: list[str] = Field(default_factory=list, description="英文关键词")
    suggested_databases: list[str] = Field(default_factory=list, description="建议检索数据库")
    why_needed: str = Field(default="", description="为什么需要这个方向的文献")
    is_publishable: bool = Field(default=False)

    def format_as_markdown(self, index: int = 1) -> str:
        lines = [
            f"**候选文献方向 {index}：{self.topic}**",
            f"- 建议中文关键词：{'；'.join(self.keywords_cn)}" if self.keywords_cn else "",
            f"- 建议英文关键词：{'；'.join(self.keywords_en)}" if self.keywords_en else "",
            f"- 建议检索数据库：{'、'.join(self.suggested_databases)}",
            f"- 为什么需要：{self.why_needed}",
            f"- 状态：待用户检索并上传真实文献",
        ]
        return "\n".join(line for line in lines if line)


class LiteratureItem(BaseModel):
    title: str = ""
    authors: list[str] = Field(default_factory=list)
    year: Optional[int] = None
    source: Optional[str] = None
    doi: Optional[str] = None
    verification_status: VerificationStatus = VerificationStatus.MOCK_DIRECTION
    evidence_id: Optional[str] = None
    is_publishable: bool = False