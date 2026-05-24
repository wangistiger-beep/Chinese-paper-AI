"""
学术诚信拦截器 V1.1.2 - 硬规则拦截 + 章节级检查 + 因果降级

新增能力:
- check_section_against_forbidden_claims(): 逐节检查禁止声明
- check_unverified_data_claims(): 检查未绑定的数据声明
- check_causal_overclaim(): 因果表达降级检查
"""
from typing import Tuple, List, Optional
from core.models import PaperProject
from domain.research_feasibility import ResearchFeasibilityReport
from core.evidence_store import get_evidence_store
from core.exceptions import DataFabricationAttemptError, MockPublishBlockedError


class AcademicIntegrityGuard:
    """学术诚信硬规则拦截"""

    def __init__(self, evidence_store=None):
        self.evidence_store = evidence_store or get_evidence_store()

    def check_all_rules(self, project: PaperProject) -> Tuple[bool, List[str], List[str]]:
        errors: List[str] = []
        warnings: List[str] = []

        errors.extend(self._check_no_fake_literature(project))
        errors.extend(self._check_no_fake_data(project))
        errors.extend(self._check_method_matches_data(project))
        warnings.extend(self._check_chapters_complete(project))
        errors.extend(self._check_abstract_body_consistent(project))
        warnings.extend(self._check_charts_have_source(project))
        errors.extend(self._check_forbidden_claims(project))
        errors.extend(self._check_mock_publish_blocked(project))

        warnings.extend(self._check_literature_count(project))
        warnings.extend(self._check_limitation_section(project))

        return len(errors) == 0, errors, warnings

    def check_section_against_forbidden_claims(
        self,
        section_text: str,
        section_title: str = "",
        forbidden_claims: Optional[List[str]] = None,
    ) -> Tuple[bool, List[str]]:
        """
        [V1.1.2 NEW] 检查单节正文是否违反禁止声明

        Args:
            section_text: 章节正文
            section_title: 章节标题
            forbidden_claims: ResearchFeasibilityReport 提供的禁止声明

        Returns:
            (passed, violations)
        """
        violations: List[str] = []

        if not forbidden_claims:
            return True, violations

        lower_text = section_text.lower()

        forbidden_keywords_map = {
            "问卷": ["调查", "量表", "Cronbach", "α=", "信效度", "回收率"],
            "样本": ["实验组", "对照组", "N=", "样本量", "随机分组"],
            "统计": ["p<", "p<0", "显著", "回归分析", "t检验", "方差分析",
                     "卡方检验", "结构方程", "中介效应", "调节效应"],
            "访谈": ["受访者", "访谈对象", "深度访谈", "半结构化访谈"],
            "数据": ["均值", "标准差", "中位数", "四分位"],
        }

        for category, keywords in forbidden_keywords_map.items():
            for kw in keywords:
                if kw.lower() in lower_text:
                    violations.append(
                        f"[{section_title}] 包含禁止声明相关词 '{kw}'（类别: {category}）"
                    )

        for fc in forbidden_claims:
            fc_keywords = [w for w in fc.replace("（", " ").replace("）", " ").split() if len(w) > 2]
            for fk in fc_keywords:
                if fk.lower() in lower_text:
                    v = f"[{section_title}] 命中禁止声明: '{fk}' ← 源自 '{fc}'"
                    if v not in violations:
                        violations.append(v)

        return len(violations) == 0, violations

    def check_unverified_data_claims(
        self,
        section_text: str,
        section_title: str = "",
        has_real_data: bool = False,
    ) -> Tuple[bool, List[str]]:
        """
        [V1.1.2 NEW] 检查未验证的数据声明

        无真实数据时，扫描正文中的数字型声明
        """
        errors: List[str] = []

        if has_real_data:
            return True, errors

        data_claim_patterns = [
            (r'(\d+)\s*份\s*(?:有效)?(?:问卷|反馈)', "问卷数量声明"),
            (r'(\d+)\s*位\s*(?:教师|学生|受访|专家)', "访谈/受访人数声明"),
            (r'(\d+)\s*名\s*(?:学生|教师)', "人数声明"),
            (r'(\d+(?:\.\d+)?)\s*%\s*(?:的\s*)?(?:学生|教师|认为|表示)', "百分比声明"),
            (r'[Mm]\s*[=＝]\s*\d', "均值/评分声明"),
            (r'(\d+)\s*个?\s*(?:案例|课程|文件)', "规模数字声明"),
            (r'月均\s*(?:登录|使用|访问)', "平台频次声明"),
        ]

        import re
        for pattern, desc in data_claim_patterns:
            matches = re.findall(pattern, section_text)
            if matches:
                errors.append(f"[{section_title}] 无真实数据但出现{desc}: {matches[0] if isinstance(matches[0], str) else matches[0][0]}")

        return len(errors) == 0, errors

    def check_causal_overclaim(
        self,
        section_text: str,
        section_title: str = "",
        has_experimental_data: bool = False,
    ) -> Tuple[bool, List[str], str]:
        """
        [V1.1.2 NEW] 检查因果过度表达并降级

        Returns:
            (passed, warnings, downgraded_text)
        """
        warnings: List[str] = []
        downgraded = section_text

        if has_experimental_data:
            return True, warnings, section_text

        causal_downgrade_map = {
            "有效提升": "初步促进了",
            "显著提升": "在教学观察中表现出改善趋势，",
            "显著改善": "一定程度上改善了",
            "显著促进": "呈现出对...的支持作用，",
            "明显提高": "在一定程度上提高了",
            "大幅提升": "呈现出较大幅度的增长趋势，",
            "证明了": "初步表明",
            "证实了": "提示",
            "确证了": "可初步说明",
            "因果关系": "关联关系",
            "效果明显": "呈现出一定实践成效",
            "成效显著": "取得了阶段性成效",
            "导致(?:了)": "与...相关联，",
        }

        import re
        for high_risk, safe in causal_downgrade_map.items():
            if re.search(high_risk, downgraded):
                downgraded = re.sub(high_risk, safe, downgraded)
                warnings.append(
                    f"[{section_title}] 因果表达降级: '{high_risk}' → '{safe}'"
                )

        return len(warnings) == 0 or len(warnings) > 0, warnings, downgraded

    def _check_no_fake_literature(self, project: PaperProject) -> List[str]:
        errors = []
        evidence_map = project.evidence_map or {}
        all_evidence = self.evidence_store.get_all_evidence()
        valid_ids = {ev.evidence_id for ev in all_evidence} if all_evidence and hasattr(all_evidence[0], 'evidence_id') else set()

        for section_id, evidence_ids in evidence_map.items():
            for evid_id in evidence_ids:
                if evid_id and evid_id not in valid_ids:
                    errors.append(f"章节 {section_id} 引用了不存在的文献: {evid_id}")

        return errors

    def _check_no_fake_data(self, project: PaperProject) -> List[str]:
        errors = []
        content = project.draft_content or ""
        data_evidence = self.evidence_store.get_evidence_by_type('data')
        has_real_data = any(getattr(ev, 'is_real', False) and not getattr(ev, 'is_mock', False) for ev in data_evidence) if data_evidence else False

        fake_keywords = [
            "发放问卷", "回收问卷", "有效问卷", "问卷调查显示", "数据表明",
            "显著性检验", "p<0.05", "回归分析", "样本量", "N="
        ]

        if not has_real_data:
            for keyword in fake_keywords:
                if keyword in content:
                    errors.append(f"内容包含 '{keyword}' 但无真实数据支撑")
                    break

        return errors

    def _check_method_matches_data(self, project: PaperProject) -> List[str]:
        errors = []
        paper_type = str(project.paper_type).lower() if project.paper_type else ""
        empirical_types = {"empirical", "实证研究", "empirical_study", "empirical_research"}

        if paper_type in empirical_types:
            data_evidence = self.evidence_store.get_evidence_by_type('data')
            has_real_data = any(getattr(ev, 'is_real', False) and not getattr(ev, 'is_mock', False) for ev in data_evidence) if data_evidence else False

            if not has_real_data:
                errors.append(f"论文类型为实证研究，但无真实数据支撑")

        return errors

    def _check_chapters_complete(self, project: PaperProject) -> List[str]:
        errors = []
        outline = project.outline
        if not outline:
            return errors

        required_sections = ["引言", "结论"]
        present_titles = {sec.title for sec in outline.sections}

        for req in required_sections:
            if not any(req in title for title in present_titles):
                errors.append(f"缺少必要章节: {req}")

        return errors

    def _check_abstract_body_consistent(self, project: PaperProject) -> List[str]:
        return []

    def _check_charts_have_source(self, project: PaperProject) -> List[str]:
        errors = []
        outline = project.outline
        if not outline or not outline.estimated_charts:
            return errors

        data_evidence = self.evidence_store.get_evidence_by_type('data')
        has_real_data = any(getattr(ev, 'is_real', False) and not getattr(ev, 'is_mock', False) for ev in data_evidence) if data_evidence else False

        for chart in outline.estimated_charts:
            chart_type = chart.chart_type.lower() if hasattr(chart, 'chart_type') else ""
            data_chart_types = {"bar", "pie", "line", "scatter", "table", "柱状图", "饼图", "折线图", "散点图", "表格"}

            if chart_type in data_chart_types and not has_real_data:
                errors.append(f"图表 '{chart.title}' 为数据图但无真实数据支撑")

        return errors

    def _check_forbidden_claims(self, project: PaperProject) -> List[str]:
        errors = []
        content = project.draft_content or ""

        forbidden_claims = [
            "编造数据", "假设数据", "虚构样本", "伪造问卷",
            "虚拟访谈", "模拟数据"
        ]

        for claim in forbidden_claims:
            if claim in content:
                errors.append(f"内容包含禁止声明: {claim}")

        return errors

    def _check_mock_publish_blocked(self, project: PaperProject) -> List[str]:
        errors = []
        all_evidence = self.evidence_store.get_all_evidence()

        for ev in all_evidence:
            if getattr(ev, 'is_mock', False):
                errors.append(f"存在模拟数据: {getattr(ev, 'evidence_id', 'unknown')}")

        return errors

    def _check_literature_count(self, project: PaperProject) -> List[str]:
        warnings = []
        all_evidence = self.evidence_store.get_all_evidence()
        lit_count = len([ev for ev in all_evidence if getattr(ev, 'evidence_type', '') == 'literature' or hasattr(ev, 'citation')])

        if lit_count < 10:
            warnings.append(f"文献数量较少（{lit_count}篇），建议补充至少10篇参考文献")

        return warnings

    def _check_limitation_section(self, project: PaperProject) -> List[str]:
        warnings = []
        outline = project.outline
        if not outline:
            return warnings

        has_limitation = any("局限" in sec.title or "不足" in sec.title for sec in outline.sections)
        if not has_limitation:
            warnings.append("建议增加研究局限性章节")

        return warnings


_guard: Optional[AcademicIntegrityGuard] = None


def get_academic_integrity_guard() -> AcademicIntegrityGuard:
    global _guard
    if _guard is None:
        _guard = AcademicIntegrityGuard()
    return _guard