"""
正文数据声明检测器（V1.1.2）

扫描章节正文，识别高风险数据声明：
- 问卷/访谈/样本量声明
- 百分比/均值/统计量声明
- 平台日志/规模数字声明
- 因果/显著等过度表达

每个命中 claim 输出结构化的 claim_info，供 ClaimEvidenceBinder 处理。
"""
import re
from enum import Enum
from dataclasses import dataclass, field
from typing import Optional


class ClaimSeverity(str, Enum):
    BLOCK = "block"
    REQUIRE_EVIDENCE = "require_evidence"
    DOWNGRADE = "downgrade"
    ALLOW = "allow"


class ClaimType(str, Enum):
    SURVEY_SAMPLE = "survey_sample"
    INTERVIEW_SAMPLE = "interview_sample"
    PERCENTAGE = "percentage"
    MEAN_SCORE = "mean_score"
    STATISTICAL_TEST = "statistical_test"
    PLATFORM_LOG = "platform_log"
    SCALE_NUMBER = "scale_number"
    FREQUENCY = "frequency"
    CAUSAL_OVERCLAIM = "causal_overclaim"


@dataclass
class DetectedClaim:
    claim_text: str
    claim_type: ClaimType
    required_evidence_type: str
    severity: ClaimSeverity
    evidence_id: Optional[str] = None
    position_start: int = 0
    position_end: int = 0
    suggestion: str = ""
    action: str = "block"


@dataclass
class DetectionResult:
    has_data_claims: bool = False
    claims: list[DetectedClaim] = field(default_factory=list)
    total_blocked: int = 0
    total_downgrade: int = 0
    total_require_evidence: int = 0
    total_safe: int = 0

    def summary(self) -> dict:
        return {
            "has_data_claims": self.has_data_claims,
            "total_claims": len(self.claims),
            "blocked": self.total_blocked,
            "downgrade": self.total_downgrade,
            "require_evidence": self.total_require_evidence,
            "safe": self.total_safe,
        }


class DataClaimDetector:
    """正文数据声明检测器"""

    SURVEY_PATTERNS = [
        (r'(\d+)\s*份\s*(?:有效)?\s*(?:学生|家长|教师)?\s*(?:反馈|调查)?\s*问卷', ClaimType.SURVEY_SAMPLE, "questionnaire_dataset"),
        (r'(?:发放|回收|有效)?\s*问卷[调查]?\s*(\d+)\s*份', ClaimType.SURVEY_SAMPLE, "questionnaire_dataset"),
        (r'回收率\s*[为达到约]?\s*[\d.]+%', ClaimType.SURVEY_SAMPLE, "questionnaire_dataset"),
        (r'问卷(?:调查)?(?:显示|发现|表明|反映|结果)', ClaimType.SURVEY_SAMPLE, "questionnaire_dataset"),
        (r'量表|Cronbach|α\s*[=＝]\s*0?\.\d+', ClaimType.SURVEY_SAMPLE, "psychometric_data"),
        (r'信效度', ClaimType.SURVEY_SAMPLE, "psychometric_data"),
    ]

    INTERVIEW_PATTERNS = [
        (r'(\d+)\s*位\s*(?:教师|学生|专家|受访|核心|管理)', ClaimType.INTERVIEW_SAMPLE, "interview_transcript"),
        (r'(\d+)\s*名\s*(?:教师|学生|受访)', ClaimType.INTERVIEW_SAMPLE, "interview_transcript"),
        (r'(?:深度|半结构|结构化)?访谈\s*(?:了)?\s*(\d+)', ClaimType.INTERVIEW_SAMPLE, "interview_transcript"),
        (r'(?:对|向)\s*(\d+)\s*位\s*(?:教师|学生|受访)', ClaimType.INTERVIEW_SAMPLE, "interview_transcript"),
        (r'访谈\s*(?:了)?\s*(\d+)\s*[人位名]', ClaimType.INTERVIEW_SAMPLE, "interview_transcript"),
        (r'(?:受访者|访谈对象|被访者)', ClaimType.INTERVIEW_SAMPLE, "interview_transcript"),
    ]

    PERCENTAGE_PATTERNS = [
        (r'(\d+(?:\.\d+)?)\s*%\s*(?:的\s*)?(?:学生|教师|受访|课程|案例|认为|表示|反馈|选择|占比|覆盖|使用)', ClaimType.PERCENTAGE, "survey_or_platform_data"),
        (r'(?:占比|覆盖|使用)\s*(?:率\s*)?(?:约|达到|为)?\s*(\d+(?:\.\d+)?)\s*%', ClaimType.PERCENTAGE, "survey_or_platform_data"),
        (r'(?:上升|下降|提升|增长|降低|达到|为|节省|了)\s*(?:了|约|大约)?\s*(\d+(?:\.\d+)?)\s*%', ClaimType.PERCENTAGE, "survey_or_platform_data"),
        (r'(\d+(?:\.\d+)?)\s*%\s*$', ClaimType.PERCENTAGE, "survey_or_platform_data"),
    ]

    MEAN_PATTERNS = [
        (r'[Mm]\s*[=＝]\s*(\d+(?:\.\d+)?)\s*[\/／]\s*(\d+(?:\.\d+)?)', ClaimType.MEAN_SCORE, "survey_or_platform_data"),
        (r'均值\s*[=＝为]?\s*(\d+(?:\.\d+)?)', ClaimType.MEAN_SCORE, "survey_or_platform_data"),
        (r'平均\s*(?:分|得分|值|评分)\s*[=＝为]?\s*(\d+(?:\.\d+)?)', ClaimType.MEAN_SCORE, "survey_or_platform_data"),
        (r'标准差|中位数|四分位', ClaimType.MEAN_SCORE, "survey_or_platform_data"),
    ]

    STAT_PATTERNS = [
        (r'p\s*[<＜]\s*0?\.(?:0?[15]|001)', ClaimType.STATISTICAL_TEST, "experimental_data"),
        (r'(?:显著|不显著)(?:性|差异|相关|水平|优于|高于|低于|不同)', ClaimType.STATISTICAL_TEST, "experimental_data"),
        (r't\s*检验|方差分析|卡方检验|秩和检验|回归分析|结构方程|中介效应|调节效应|配对检验|独立样本', ClaimType.STATISTICAL_TEST, "experimental_data"),
    ]

    PLATFORM_LOG_PATTERNS = [
        (r'(?:平台)?(?:日志|后台|系统)\s*(?:数据|记录)\s*(?:覆盖|显示|表明)', ClaimType.PLATFORM_LOG, "platform_log_file"),
        (r'月均\s*(?:登录|使用|访问|浏览|参与)', ClaimType.PLATFORM_LOG, "platform_log_file"),
        (r'(\d+(?:\.\d+)?)\s*[次个]\s*[\/／]\s*(?:月|周|学期)', ClaimType.PLATFORM_LOG, "platform_log_file"),
        (r'(\d+(?:\.\d+)?)\s*[次个](?:\s|，|。|$)', ClaimType.FREQUENCY, "platform_log_file"),
    ]

    SCALE_PATTERNS = [
        (r'(\d+)\s*余?\s*[个门项位名]\s*(?:案例|课程|教师|学生|文件|资料)', ClaimType.SCALE_NUMBER, "user_input_or_count"),
        (r'(?:案例|课程|教师|学生|文件|资料)\s*(\d+)\s*[余个门份]?', ClaimType.SCALE_NUMBER, "user_input_or_count"),
        (r'覆盖\s*(\d+)\s*(?:门|个)\s*课程', ClaimType.SCALE_NUMBER, "platform_log_file"),
        (r'(\d+)\s*余?\s*名\s*(?:学生|教师)', ClaimType.SCALE_NUMBER, "user_input_or_count"),
        (r'累计\s*(?:收录|建设|开发|投入)\s*(\d+)\s*余?\s*[个门项]?', ClaimType.SCALE_NUMBER, "user_input_or_count"),
        (r'(\d+)\s*门\s*课程', ClaimType.SCALE_NUMBER, "user_input_or_count"),
        (r'(\d+)\s*位\s*(?:教师|学生)', ClaimType.SCALE_NUMBER, "user_input_or_count"),
    ]

    CAUSAL_PATTERNS = [
        (r'有效提升|显著提升|显著改善|显著促进|明显提高|大幅提升', ClaimType.CAUSAL_OVERCLAIM, "experimental_data"),
        (r'证明了|证实了|确证了', ClaimType.CAUSAL_OVERCLAIM, "experimental_data"),
        (r'因果关系|导致|决定(?:了)?\s*(?:学生|教师|教学|学习)', ClaimType.CAUSAL_OVERCLAIM, "experimental_data"),
        (r'效果明显|成效显著', ClaimType.CAUSAL_OVERCLAIM, "experimental_data"),
    ]

    CAUSAL_DOWNGRADE_MAP = {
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
    }

    def detect(self, text: str, run_mode: str = "mock", has_real_data: bool = False) -> DetectionResult:
        """
        扫描正文，识别所有高风险数据声明

        Args:
            text: 章节正文
            run_mode: "mock" | "formal"
            has_real_data: 是否有真实数据证据

        Returns:
            DetectionResult
        """
        result = DetectionResult()

        patterns_groups = [
            (self.SURVEY_PATTERNS, "survey"),
            (self.INTERVIEW_PATTERNS, "interview"),
            (self.PERCENTAGE_PATTERNS, "percentage"),
            (self.MEAN_PATTERNS, "mean"),
            (self.STAT_PATTERNS, "statistical"),
            (self.PLATFORM_LOG_PATTERNS, "platform"),
            (self.SCALE_PATTERNS, "scale"),
            (self.CAUSAL_PATTERNS, "causal"),
        ]

        seen_positions = set()

        for patterns, group_name in patterns_groups:
            for pattern, claim_type, required_evidence in patterns:
                for match in re.finditer(pattern, text):
                    start, end = match.span()
                    if start in seen_positions:
                        continue
                    seen_positions.add(start)

                    claim_text = match.group(0)

                    if claim_type == ClaimType.CAUSAL_OVERCLAIM:
                        if has_real_data:
                            severity = ClaimSeverity.ALLOW
                            action = "allow"
                        else:
                            severity = ClaimSeverity.DOWNGRADE
                            action = "downgrade"
                    elif run_mode == "mock":
                        severity = ClaimSeverity.BLOCK
                        action = "block"
                    elif has_real_data:
                        severity = ClaimSeverity.REQUIRE_EVIDENCE
                        action = "require_evidence"
                    else:
                        severity = ClaimSeverity.BLOCK
                        action = "block"

                    suggestion = ""
                    if action == "downgrade":
                        downgraded = self._downgrade_expression(claim_text)
                        suggestion = f'→ "{downgraded}"'
                    elif action == "block" and run_mode == "mock":
                        suggestion = self._generate_placeholder(claim_type, claim_text)

                    claim = DetectedClaim(
                        claim_text=claim_text,
                        claim_type=claim_type,
                        required_evidence_type=required_evidence,
                        severity=severity,
                        evidence_id=None,
                        position_start=start,
                        position_end=end,
                        action=action,
                        suggestion=suggestion,
                    )
                    result.claims.append(claim)

        result.claims.sort(key=lambda c: c.position_start)
        result.has_data_claims = len(result.claims) > 0

        for claim in result.claims:
            if claim.action == "block":
                result.total_blocked += 1
            elif claim.action == "downgrade":
                result.total_downgrade += 1
            elif claim.action == "require_evidence":
                result.total_require_evidence += 1
            else:
                result.total_safe += 1

        return result

    def _downgrade_expression(self, text: str) -> str:
        """将高风险因果表达替换为安全表达"""
        for high_risk, safe in self.CAUSAL_DOWNGRADE_MAP.items():
            if high_risk in text:
                return text.replace(high_risk, safe)
        return text

    def _generate_placeholder(self, claim_type: ClaimType, claim_text: str) -> str:
        """为 Mock 模式生成占位符"""
        placeholders = {
            ClaimType.SURVEY_SAMPLE: "【待补充学生反馈问卷数据】",
            ClaimType.INTERVIEW_SAMPLE: "【待补充教师访谈材料】",
            ClaimType.PERCENTAGE: "【待补充调查或平台统计数据】",
            ClaimType.MEAN_SCORE: "【待补充量表或问卷评分数据】",
            ClaimType.STATISTICAL_TEST: "【统计检验需真实数据支撑，当前不可用】",
            ClaimType.PLATFORM_LOG: "【待补充平台日志数据】",
            ClaimType.SCALE_NUMBER: "【待补充用户输入或统计确认的规模数据】",
            ClaimType.FREQUENCY: "【待补充平台使用频次数据】",
            ClaimType.CAUSAL_OVERCLAIM: "【因果结论需实验设计支撑，此处仅做关联描述】",
        }
        return placeholders.get(claim_type, "【待补充数据】")

    def is_section_safe(self, text: str, run_mode: str = "mock", has_real_data: bool = False) -> tuple[bool, DetectionResult]:
        """检查章节是否可安全通过"""
        result = self.detect(text, run_mode, has_real_data)
        blocked = [c for c in result.claims if c.action == "block"]
        return len(blocked) == 0, result