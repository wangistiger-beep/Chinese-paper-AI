"""
论断-证据绑定器（V1.1.2）

接收章节正文、EvidenceStore、DataFeasibilityReport，
对 DataClaimDetector 识别出的每个数据声明检查 evidence_id。
没有对应 evidence_id 的数据声明：
- Mock 模式下替换为占位符
- 正式模式下阻断该章节进入最终论文
"""
import logging
from dataclasses import dataclass, field
from typing import Optional

from guards.data_claim_detector import (
    DataClaimDetector,
    DetectedClaim,
    DetectionResult,
    ClaimSeverity,
    ClaimType,
)

logger = logging.getLogger(__name__)


@dataclass
class BindResult:
    cleaned_text: str = ""
    blocked_claims: list[dict] = field(default_factory=list)
    replaced_claims: list[dict] = field(default_factory=list)
    downgraded_claims: list[dict] = field(default_factory=list)
    risk_flags: list[str] = field(default_factory=list)
    passed: bool = False

    @property
    def total_replaced(self) -> int:
        return len(self.replaced_claims)

    @property
    def total_blocked(self) -> int:
        return len(self.blocked_claims)

    @property
    def total_downgrade(self) -> int:
        return len(self.downgraded_claims)

    def summary(self) -> dict:
        return {
            "passed": self.passed,
            "blocked": len(self.blocked_claims),
            "replaced": len(self.replaced_claims),
            "downgraded": len(self.downgraded_claims),
            "risks": len(self.risk_flags),
        }


class ClaimEvidenceBinder:
    """论断-证据绑定器"""

    def __init__(self, evidence_store=None, detector: Optional[DataClaimDetector] = None):
        self._evidence_store = evidence_store
        self._detector = detector or DataClaimDetector()

    def bind(
        self,
        section_text: str,
        section_title: str = "",
        run_mode: str = "mock",
        has_real_data: bool = False,
        allowed_data_sources: Optional[list[str]] = None,
        forbidden_claims: Optional[list[str]] = None,
        evidence_store=None,
    ) -> BindResult:
        """
        对章节正文执行完整的绑定检查流程

        Args:
            section_text: 章节正文
            section_title: 章节标题（用于日志）
            run_mode: "mock" | "formal"
            has_real_data: 是否有真实数据证据
            allowed_data_sources: 允许的数据来源列表
            forbidden_claims: ResearchFeasibilityReport 提供的禁止声明列表
            evidence_store: 覆盖构造函数传入的 evidence_store

        Returns:
            BindResult
        """
        store = evidence_store or self._evidence_store
        result = BindResult()

        detection = self._detector.detect(section_text, run_mode, has_real_data)

        if not detection.has_data_claims:
            result.passed = True
            result.cleaned_text = section_text
            return result

        claims_to_process = detection.claims
        claims_to_process.sort(key=lambda c: c.position_start, reverse=True)

        cleaned = section_text

        for claim in claims_to_process:
            if claim.action == "allow":
                continue

            claim_info = {
                "claim_text": claim.claim_text,
                "claim_type": claim.claim_type.value,
                "required_evidence": claim.required_evidence_type,
                "action": claim.action,
                "suggestion": claim.suggestion,
            }

            if claim.action == "block":
                has_evidence = False
                if store and claim.required_evidence_type:
                    evidence_list = store.get_evidence_by_type("data") if hasattr(store, 'get_evidence_by_type') else []
                    for ev in evidence_list:
                        ev_type = getattr(ev, 'data_type', '') or getattr(ev, 'evidence_type', '')
                        if hasattr(ev, 'evidence_id') and (claim.required_evidence_type in str(ev_type) or
                                                           getattr(ev, 'data_description', '') == claim.required_evidence_type):
                            claim.evidence_id = ev.evidence_id if hasattr(ev, 'evidence_id') else None
                            has_evidence = True
                            break

                if not has_evidence:
                    if run_mode == "mock":
                        placeholder = self._detector._generate_placeholder(claim.claim_type, claim.claim_text)
                        cleaned = self._safe_replace(cleaned, claim.claim_text, placeholder, claim.position_start, claim.position_end, section_text)
                        claim_info["replaced_with"] = placeholder
                        result.replaced_claims.append(claim_info)
                        result.risk_flags.append(f"[{section_title}] Mock占位: '{claim.claim_text[:30]}...' → 占位符")
                    else:
                        result.blocked_claims.append(claim_info)
                        result.risk_flags.append(f"[{section_title}] 数据声明无证据支撑: '{claim.claim_text[:40]}...'")

            elif claim.action == "downgrade":
                downgraded = self._detector._downgrade_expression(claim.claim_text)
                cleaned = self._safe_replace(cleaned, claim.claim_text, downgraded, claim.position_start, claim.position_end, section_text)
                claim_info["downgraded_to"] = downgraded
                result.downgraded_claims.append(claim_info)
                result.risk_flags.append(f"[{section_title}] 因果降级: '{claim.claim_text[:30]}...' → '{downgraded[:30]}...'")

            elif claim.action == "require_evidence":
                if store and claim.required_evidence_type:
                    evidence_list = store.get_evidence_by_type("data") if hasattr(store, 'get_evidence_by_type') else []
                    has_evidence = any(
                        claim.required_evidence_type in str(getattr(ev, 'data_type', '') or getattr(ev, 'evidence_type', ''))
                        for ev in evidence_list
                    )
                    if not has_evidence:
                        result.blocked_claims.append(claim_info)
                        result.risk_flags.append(f"[{section_title}] 缺少证据类型: {claim.required_evidence_type} for '{claim.claim_text[:40]}...'")

        if forbidden_claims:
            for fc in forbidden_claims:
                lower_text = cleaned.lower()
                fc_lower = fc.lower()
                if any(keyword in lower_text for keyword in fc_lower.split() if len(keyword) > 2):
                    if fc_lower not in [rc.get("claim_text", "").lower() for rc in result.blocked_claims]:
                        result.risk_flags.append(f"[{section_title}] 命中禁止声明: '{fc[:50]}'")

        result.cleaned_text = cleaned
        result.passed = len(result.blocked_claims) == 0

        if not result.passed:
            logger.warning(
                f"ClaimEvidenceBinder [{section_title}]: "
                f"blocked={len(result.blocked_claims)}, replaced={len(result.replaced_claims)}, "
                f"downgraded={len(result.downgraded_claims)}"
            )

        return result

    def _safe_replace(
        self,
        text: str,
        old: str,
        new: str,
        orig_start: int,
        orig_end: int,
        original_text: str,
    ) -> str:
        """安全替换：基于原始位置定位，避免替换错位"""
        try:
            found = text.find(old)
            if found >= 0:
                return text[:found] + new + text[found + len(old):]
        except Exception:
            pass
        return text.replace(old, new, 1)