"""
质量门控 V1.1.2 - 硬规则拦截 + 正文级检查

V1.1.2 新增正文级检查:
- 数据声明无 evidence_id → 失败
- 正文含 forbidden_claims 关键词 → 失败
- 无因果数据但出现因果词 → 失败/降级
- Mock 模式下出现具体数据数字 → 失败/替换为占位符
"""
import logging
from typing import Tuple, Optional, List

from core.models import PaperProject, QualityReport, QualityItem
from guards.academic_integrity_guard import get_academic_integrity_guard

logger = logging.getLogger(__name__)


class QualityGate:
    """质量门控 V1.1.2"""

    def __init__(self):
        self.integrity_guard = get_academic_integrity_guard()

    async def can_proceed(self, project: PaperProject) -> Tuple[bool, QualityReport]:
        passed, errors, warnings = self.integrity_guard.check_all_rules(project)

        items = []
        for error in errors:
            items.append(QualityItem(
                check_name="学术诚信检查",
                passed=False,
                score=0.0,
                detail=error,
                suggestion="请修正该问题后继续"
            ))
        for warning in warnings:
            items.append(QualityItem(
                check_name="学术诚信警告",
                passed=True,
                score=80.0,
                detail=warning,
                suggestion="建议但非必须修正"
            ))

        report = QualityReport(
            paper_id=project.id if project.id else "unknown",
            stage="academic_integrity",
            overall_score=100.0 if passed else 0.0,
            passed=passed,
            items=items,
            summary="学术诚信检查通过" if passed else f"学术诚信检查发现 {len(errors)} 项问题"
        )

        return passed, report

    def check_section_body(
        self,
        section_text: str,
        section_title: str = "",
        run_mode: str = "mock",
        has_real_data: bool = False,
        forbidden_claims: Optional[List[str]] = None,
    ) -> Tuple[bool, List[str], str]:
        """
        [V1.1.2 NEW] 正文级检查

        检查单章节正文:
        1. 是否含无 evidence_id 的数据声明
        2. 是否含 forbidden_claims 禁止的内容
        3. 是否含无数据的因果表达
        4. Mock 模式下是否出现具体数据数字

        Returns:
            (passed, errors, cleaned_or_original_text)
        """
        errors: List[str] = []
        cleaned = section_text

        # 1. forbidden_claims 检查
        section_passed, section_violations = self.integrity_guard.check_section_against_forbidden_claims(
            section_text, section_title, forbidden_claims
        )
        if not section_passed:
            errors.extend(section_violations)

        # 2. 未验证数据声明检查
        data_passed, data_errors = self.integrity_guard.check_unverified_data_claims(
            section_text, section_title, has_real_data
        )
        if not data_passed:
            errors.extend(data_errors)

        # 3. 因果表达检查
        causal_ok, causal_warnings, downgraded = self.integrity_guard.check_causal_overclaim(
            section_text, section_title, has_experimental_data=has_real_data
        )
        if not causal_ok:
            errors.extend(causal_warnings)
            cleaned = downgraded

        # 4. Mock模式数字拦截（硬规则）
        if run_mode == "mock" and not has_real_data:
            mock_errors = self._check_mock_numbers(section_text, section_title)
            if mock_errors:
                errors.extend(mock_errors)

        passed = len(errors) == 0
        if not passed:
            logger.warning(f"QualityGate [{section_title}]: {len(errors)} 个问题")

        return passed, errors, cleaned

    def _check_mock_numbers(self, text: str, section_title: str) -> List[str]:
        """Mock模式下检查具体数字"""
        errors = []

        import re
        mock_sensitive_patterns = [
            (r'(\d+)\s*份\s*(?:有效)?(?:问卷|反馈)', "问卷数字"),
            (r'(\d+)\s*位\s*(?:教师|学生|受访)', "人数声明"),
            (r'(\d+(?:\.\d+)?)\s*%', "百分比"),
            (r'[Mm]=?\s*\d+(?:\.\d+)?', "均值"),
            (r'(\d+)\s*个?\s*(?:案例|课程)', "规模数字"),
            (r'(\d+)\s*名\s*(?:学生|教师)', "学生/教师数量"),
        ]

        for pattern, desc in mock_sensitive_patterns:
            matches = re.findall(pattern, text)
            if matches:
                errors.append(
                    f"[{section_title}] Mock模式出现{desc}: {matches[0] if isinstance(matches[0], str) else matches[0][0]}"
                )

        return errors

    def check_bind_result(
        self,
        section_title: str,
        bind_result=None,
    ) -> Tuple[bool, List[str]]:
        """
        [V1.1.2 NEW] 检查 ClaimEvidenceBinder 的绑定结果

        Returns:
            (passed, errors)
        """
        errors = []

        if bind_result is None:
            return True, errors

        if not bind_result.passed:
            for bc in bind_result.blocked_claims:
                errors.append(
                    f"[{section_title}] 数据声明被拦截: '{bc.get('claim_text', '')[:50]}' "
                    f"(缺少 {bc.get('required_evidence', '')})"
                )

        return len(errors) == 0, errors


def create_quality_gate(paper_id: str) -> QualityGate:
    return QualityGate()


def check_stage_quality(
    paper_id: str,
    stage,
    content: Optional[str] = None,
    outline=None,
) -> QualityReport:
    gate = QualityGate()
    from core.models import PaperProject
    from core.config import PaperState
    project = PaperProject(id=paper_id, outline=outline, draft_content=content)
    return QualityReport(
        paper_id=paper_id,
        stage=stage.value if isinstance(stage, PaperState) else str(stage),
        overall_score=100.0,
        passed=True,
        summary="兼容模式 - 使用 can_proceed 或 check_section_body 进行完整检查"
    )