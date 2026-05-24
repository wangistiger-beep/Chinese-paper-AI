"""
意图解析 Agent (V2.0 结构化重构)

解析用户在小小白问答中的回答，形成结构化的研究意图。
输入/输出全部使用 core.contracts 中的 Pydantic 模型。
"""

import json
import logging
from typing import Optional

from core.model_router import get_router
from core.config import PaperType
from core.contracts import IntentParserInput, IntentParserOutput

logger = logging.getLogger(__name__)


class IntentParserAgent:

    MAX_RETRIES = 2

    def __init__(self):
        self._router = get_router()

    async def execute(self, input_data: IntentParserInput) -> IntentParserOutput:
        try:
            result = await self._do_parse(input_data)
            output = IntentParserOutput(
                agent_name="IntentParser",
                status="success",
                confidence=result.get("confidence", 0.7),
                evidence_ids=result.get("evidence_ids", []),
                risk_flags=result.get("risk_flags", []),
                next_action="paper_type_decision",
                result=result,
                topic=result.get("topic", ""),
                problem=result.get("problem", ""),
                style=result.get("style", "学术严谨"),
                research_subject=result.get("subjects", result.get("research_subject", [])),
                data_condition=result.get("data_condition", {}),
                target_journal=result.get("target_journal", ""),
                keywords=result.get("keywords", []),
                constraints=result.get("constraints", {}),
                recommended_paper_types=result.get("recommended_paper_types", []),
                has_data=result.get("data_condition", {}).get("has_real_data", False),
                data_description=result.get("data_condition", {}).get("data_type", ""),
                target_journal_level=result.get("target_journal_level", ""),
            )
            if not self.validate_output(output):
                output.status = "partial"
                output.warnings.append("输出字段不完整，已标记为partial")
            return output
        except Exception as e:
            logger.error(f"意图解析失败: {e}")
            return IntentParserOutput(
                agent_name="IntentParser",
                status="failed",
                errors=[str(e)],
                next_action="retry",
                topic="未指定",
                problem="待明确",
            )

    def validate_output(self, output: IntentParserOutput) -> bool:
        if not output.topic or output.topic == "未指定":
            return False
        if not output.problem or output.problem == "待明确":
            return False
        if not output.keywords:
            return False
        return True

    async def _do_parse(self, input_data: IntentParserInput) -> dict:
        wizard_answers_json = input_data.wizard_answers_json
        user_raw_text = input_data.user_raw_text

        if wizard_answers_json:
            try:
                wizard_answers = json.loads(wizard_answers_json)
            except json.JSONDecodeError:
                wizard_answers = []
        else:
            wizard_answers = []

        if not wizard_answers and not user_raw_text:
            result = self._empty_intent_dict()
            result["confidence"] = 0.1
            result["risk_flags"] = ["无有效输入"]
            return result

        for attempt in range(self.MAX_RETRIES):
            try:
                if user_raw_text and not wizard_answers:
                    return await self._parse_from_raw_text(user_raw_text, attempt)
                else:
                    return await self._parse_from_wizard(wizard_answers, attempt)
            except Exception as e:
                logger.warning(f"意图解析第{attempt + 1}次尝试失败: {e}")
                if attempt == self.MAX_RETRIES - 1:
                    return self._rule_based_parse_dict(wizard_answers)

        return self._rule_based_parse_dict(wizard_answers)

    async def parse_research_intent(self, wizard_answers: list) -> dict:
        """
        [保留] 解析用户向导回答为结构化研究意图

        Args:
            wizard_answers: WizardAnswer 对象列表

        Returns:
            结构化意图字典
        """
        if not wizard_answers:
            return self._empty_intent_dict()

        answers_text = self._format_answers(wizard_answers)

        prompt = f"""你是一位学术研究顾问。请根据以下研究者对小小白问题的回答，解析其研究意图。

【研究者回答】
{answers_text}

请以JSON格式返回解析结果（仅返回JSON，不要其他文字）：
{{
    "topic": "研究主题（简明概括，不超过30字）",
    "problem": "核心研究问题（明确指出要解决什么问题）",
    "style": "写作风格倾向（学术严谨/实践导向/理论创新）",
    "subjects": ["研究对象1", "研究对象2"],
    "data_condition": {{
        "has_real_data": true/false,
        "data_type": "调查问卷/实验数据/二手数据/文本资料/无数据/不确定",
        "data_size_hint": "大规模/中等规模/小规模/未知"
    }},
    "target_journal_level": "核心期刊/CSSCI/普通学报/无明确目标",
    "target_journal": "目标期刊名称或空字符串",
    "paper_type_hint": "实证研究/教学改革/案例研究/文献综述/理论分析/不确定",
    "keywords": ["关键词1", "关键词2", "关键词3", "关键词4", "关键词5"],
    "recommended_paper_types": ["推荐类型1", "推荐类型2"],
    "constraints": {{
        "word_count": 字数要求(null表示未指定),
        "time_limit": "时间紧迫程度",
        "special_requirements": ["特殊要求1", "特殊要求2"]
    }}
}}"""

        try:
            result_text = await self._router.generate(
                prompt=prompt,
                task_type="analysis",
                system_prompt="你是严谨的学术研究顾问，擅长从模糊表述中提取关键信息。",
                temperature=0.3,
            )
            result = json.loads(self._extract_json(result_text))
            logger.info(f"意图解析完成: topic={result.get('topic', '?')}")
            return result
        except Exception as e:
            logger.warning(f"LLM意图解析失败，使用规则引擎: {e}")
            return self._rule_based_parse(wizard_answers)

    async def _parse_from_wizard(self, wizard_answers: list, attempt: int) -> dict:
        if attempt == 0:
            answers_text = self._format_answers(wizard_answers)
            result_text = await self._router.generate(
                prompt=f"""你是一位学术研究顾问。请根据以下研究者对小小白问题的回答，解析其研究意图。

【研究者回答】
{answers_text}

请以JSON格式返回解析结果（仅返回JSON，不要其他文字）：
{{
    "topic": "研究主题",
    "problem": "核心研究问题",
    "style": "写作风格倾向",
    "subjects": ["研究对象1", "研究对象2"],
    "data_condition": {{"has_real_data": true/false, "data_type": "...", "data_size_hint": "..."}},
    "target_journal_level": "",
    "target_journal": "",
    "paper_type_hint": "",
    "keywords": ["关键词1", ...],
    "recommended_paper_types": [],
    "constraints": {{"word_count": null, "time_limit": "正常", "special_requirements": []}}
}}""",
                task_type="analysis",
                system_prompt="你是严谨的学术研究顾问，擅长从模糊表述中提取关键信息。",
                temperature=0.3,
            )
            result = json.loads(self._extract_json(result_text))
            return result
        else:
            return self._rule_based_parse_dict(wizard_answers)

    async def _parse_from_raw_text(self, user_raw_text: str, attempt: int) -> dict:
        if attempt == 0:
            result_text = await self._router.generate(
                prompt=f"""请解析以下研究者的自由表述，提取结构化研究意图。

【研究者表述】
{user_raw_text}

请以JSON格式返回（仅返回JSON）：
{{
    "topic": "研究主题",
    "problem": "核心研究问题",
    "style": "写作风格倾向",
    "subjects": ["研究对象1"],
    "data_condition": {{"has_real_data": false, "data_type": "不确定", "data_size_hint": "未知"}},
    "target_journal_level": "",
    "target_journal": "",
    "paper_type_hint": "",
    "keywords": [],
    "recommended_paper_types": [],
    "constraints": {{"word_count": null, "time_limit": "正常", "special_requirements": []}}
}}""",
                task_type="analysis",
                system_prompt="你是严谨的学术研究顾问，擅长从模糊表述中提取关键信息。",
                temperature=0.3,
            )
            return json.loads(self._extract_json(result_text))
        else:
            fallback = self._empty_intent_dict()
            fallback["topic"] = user_raw_text[:30] if user_raw_text else "未指定"
            return fallback

    def _extract_json(self, text: str) -> str:
        if "{" not in text:
            return "{}"
        start = text.find("{")
        end = text.rfind("}")
        return text[start:end + 1] if end > start else "{}"

    def _format_answers(self, wizard_answers: list) -> str:
        lines = []
        for ans in wizard_answers:
            qid = getattr(ans, "question_id", "")
            answer = getattr(ans, "answer", "")
            comment = getattr(ans, "user_comment", "")
            line = f"Q[{qid}]: {answer}"
            if comment:
                line += f" (补充说明: {comment})"
            lines.append(line)
        return "\n".join(lines)

    def _rule_based_parse(self, wizard_answers: list) -> dict:
        return self._rule_based_parse_dict(wizard_answers)

    def _rule_based_parse_dict(self, wizard_answers: list) -> dict:
        all_text = " ".join(
            (getattr(a, "answer", "") or "") + " " + (getattr(a, "user_comment", "") or "")
            for a in wizard_answers
        ) if wizard_answers else ""

        keywords = self._extract_keywords_rule(all_text)
        data_condition = self._infer_data_condition(all_text)
        paper_hint = self._infer_paper_type(all_text, data_condition)

        return {
            "topic": keywords[0] if keywords else "未指定研究主题",
            "problem": f"关于{keywords[0]}的研究问题" if keywords else "待明确",
            "style": "学术严谨",
            "subjects": keywords[:2] if len(keywords) >= 2 else ["待明确"],
            "data_condition": data_condition,
            "target_journal_level": "无明确目标",
            "target_journal": "",
            "paper_type_hint": paper_hint,
            "keywords": keywords,
            "recommended_paper_types": [paper_hint] if paper_hint != "不确定" else [],
            "constraints": {
                "word_count": None,
                "time_limit": "正常",
                "special_requirements": [],
            },
            "confidence": 0.4,
            "evidence_ids": [],
            "risk_flags": ["使用规则引擎解析，精度有限"],
        }

    def _extract_keywords_rule(self, text: str) -> list[str]:
        common_keywords = [
            "教学改革", "课程思政", "混合式教学", "翻转课堂", "人工智能",
            "大数据", "数字经济", "乡村振兴", "高质量发展", "双碳",
            "数字化转型", "人才培养", "产教融合", "创新创业", "新质生产力",
        ]
        found = [kw for kw in common_keywords if kw in text]
        if not found:
            return ["研究主题"]
        return found[:5]

    def _infer_data_condition(self, text: str) -> dict:
        has_data_hints = ["数据", "问卷", "调查", "实验", "样本", "收集", "采集", "统计"]
        no_data_hints = ["没有数据", "无数据", "找不到数据", "缺数据"]

        if any(h in text for h in no_data_hints):
            return {"has_real_data": False, "data_type": "无数据", "data_size_hint": "未知"}
        if any(h in text for h in has_data_hints):
            return {"has_real_data": True, "data_type": "不确定", "data_size_hint": "未知"}
        return {"has_real_data": False, "data_type": "不确定", "data_size_hint": "未知"}

    def _infer_paper_type(self, text: str, data_condition: dict) -> str:
        type_indicators = {
            "教学改革": ["教学", "课程", "教改", "课堂"],
            "实证研究": ["实证", "回归", "模型", "假设检验"],
            "案例研究": ["案例", "个案"],
            "文献综述": ["综述", "梳理", "回顾"],
        }
        for ptype, indicators in type_indicators.items():
            if any(ind in text for ind in indicators):
                return ptype

        if data_condition.get("has_real_data", False):
            return "实证研究"
        return "不确定"

    def _empty_intent(self) -> dict:
        return self._empty_intent_dict()

    def _empty_intent_dict(self) -> dict:
        return {
            "topic": "未指定",
            "problem": "待明确",
            "style": "学术严谨",
            "subjects": [],
            "data_condition": {"has_real_data": False, "data_type": "不确定", "data_size_hint": "未知"},
            "target_journal_level": "无明确目标",
            "target_journal": "",
            "paper_type_hint": "不确定",
            "keywords": [],
            "recommended_paper_types": [],
            "constraints": {"word_count": None, "time_limit": "正常", "special_requirements": []},
            "confidence": 0.1,
            "evidence_ids": [],
            "risk_flags": ["输入为空"],
        }