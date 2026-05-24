"""
论文正文写作 Agent V1.1.2 - 两阶段写作 + 防伪造清洗

V1.1.2 核心变更:
- WriterAgent 不再一次性生成最终正文
- 每章写作分为: 生成草稿 → 数据声明检测 → 证据绑定 → 不安全声明清洗 → QualityGate放行
- 接收 forbidden_claims、research_feasibility_report、evidence_store
- Mock模式下具体数字替换为占位符
"""
import asyncio
import json
import logging
from datetime import datetime
from typing import Optional

from core.model_router import get_router
from core.models import Section, Evidence, PaperOutline
from core.contracts import SectionWriteInput, SectionWriteOutput
from guards.data_claim_detector import DataClaimDetector, ClaimType
from core.claim_evidence_binder import ClaimEvidenceBinder, BindResult

logger = logging.getLogger(__name__)


class WriterAgent:
    """论文正文写作 Agent (V1.1.2 两阶段写作)"""

    MAX_RETRIES = 3

    def __init__(self, evidence_store=None, run_mode: str = "mock"):
        self._router = get_router()
        self._evidence_store = evidence_store
        self._run_mode = run_mode
        self._detector = DataClaimDetector()
        self._binder = ClaimEvidenceBinder(evidence_store=evidence_store, detector=self._detector)
        self._forbidden_claims: list[str] = []
        self._has_real_data: bool = False
        self._allowed_data_sources: list[str] = []

    def configure(
        self,
        forbidden_claims: Optional[list[str]] = None,
        has_real_data: bool = False,
        allowed_data_sources: Optional[list[str]] = None,
        run_mode: Optional[str] = None,
        evidence_store=None,
    ):
        """配置写作上下文——每篇论文前调用一次"""
        self._forbidden_claims = forbidden_claims or []
        self._has_real_data = has_real_data
        self._allowed_data_sources = allowed_data_sources or []
        if run_mode:
            self._run_mode = run_mode
        if evidence_store:
            self._evidence_store = evidence_store
            self._binder = ClaimEvidenceBinder(evidence_store=evidence_store, detector=self._detector)

    async def execute(self, input_data: SectionWriteInput) -> SectionWriteOutput:
        """[V1.1.2] 两阶段写作入口"""
        try:
            section_id = input_data.section_id
            section_title = input_data.section_title
            section_summary = input_data.section_summary
            estimated_words = input_data.estimated_words
            paper_title = input_data.paper_title
            references = input_data.references

            evidence_list = []
            for ref in references:
                ev = Evidence(
                    source_type=ref.get("source_type", "cnki"),
                    title=ref.get("title", ""),
                    authors=ref.get("authors", []),
                    year=ref.get("year", 2024),
                    content=ref.get("content", ref.get("citation", "")),
                    citation=ref.get("citation", ""),
                    doi=ref.get("doi"),
                    keywords=ref.get("keywords", []),
                )
                evidence_list.append(ev)

            evidence_ids_used = []
            all_risk_flags = []

            for attempt in range(self.MAX_RETRIES):
                try:
                    draft_content, evidence_ids_used, risk_flags = await self._do_write(
                        section_title=section_title,
                        section_summary=section_summary,
                        paper_title=paper_title,
                        evidence_list=evidence_list,
                        estimated_words=estimated_words,
                        context=input_data.context,
                        attempt=attempt,
                    )
                    all_risk_flags.extend(risk_flags)
                    break
                except Exception as e:
                    logger.warning(f"章节写作第{attempt + 1}次失败: {e}")
                    if attempt == self.MAX_RETRIES - 1:
                        draft_content = f"## {section_title}\n\n（本节写作遇到技术问题，已跳过。请检查后重试。）"
                        evidence_ids_used = []
                        all_risk_flags.append("写作失败，返回占位内容")

            # ============ V1.1.2: 阶段2 - 防伪造清洗流水线 ============
            safe_content = draft_content
            bind_result = None

            try:
                safe_content, bind_result = await self._sanitize_section(
                    draft_content=draft_content,
                    section_title=section_title,
                )
                all_risk_flags.extend(bind_result.risk_flags)
            except Exception as e:
                logger.error(f"章节清洗失败: {e}")
                all_risk_flags.append(f"清洗失败: {e}")

            if self._evidence_store:
                for eid in evidence_ids_used:
                    try:
                        self._evidence_store.validate_claim_chain(eid)
                    except Exception:
                        pass

            unverified_pass = True
            unverified_errors = []
            if bind_result and not bind_result.passed:
                from guards.academic_integrity_guard import AcademicIntegrityGuard
                guard = AcademicIntegrityGuard(evidence_store=self._evidence_store)
                unverified_pass, unverified_errors = guard.check_unverified_data_claims(
                    safe_content, section_title, self._has_real_data
                )
                if not unverified_pass:
                    all_risk_flags.extend(unverified_errors)

            output = SectionWriteOutput(
                agent_name="Writer",
                status="success" if (bind_result and bind_result.passed) else "partial",
                confidence=0.75,
                evidence_ids=evidence_ids_used,
                risk_flags=all_risk_flags,
                next_action="reviewer",
                result={
                    "content_length": len(safe_content),
                    "bind_summary": bind_result.summary() if bind_result else {},
                    "unverified_errors": unverified_errors,
                },
                section_id=section_id,
                content=safe_content,
                word_count=len(safe_content),
                citations_count=len(evidence_ids_used),
                section_title=section_title,
            )

            if not self.validate_output(output):
                output.status = "partial"
                output.warnings.append("输出字段不完整，已标记为partial")

            return output
        except Exception as e:
            logger.error(f"章节写作失败: {e}")
            return SectionWriteOutput(
                agent_name="Writer",
                status="failed",
                errors=[str(e)],
                next_action="retry",
                section_id=input_data.section_id,
                content="",
                section_title=input_data.section_title,
            )

    async def _sanitize_section(
        self,
        draft_content: str,
        section_title: str,
    ) -> tuple[str, BindResult]:
        """
        [V1.1.2] 防伪造清洗流水线

        流程: DataClaimDetector → ClaimEvidenceBinder → 返回安全正文
        """
        bind_result = self._binder.bind(
            section_text=draft_content,
            section_title=section_title,
            run_mode=self._run_mode,
            has_real_data=self._has_real_data,
            allowed_data_sources=self._allowed_data_sources,
            forbidden_claims=self._forbidden_claims,
            evidence_store=self._evidence_store,
        )

        if not bind_result.passed and self._run_mode == "mock":
            logger.info(
                f"[Mock清洗] {section_title}: "
                f"替换{len(bind_result.replaced_claims)}处, "
                f"降级{len(bind_result.downgraded_claims)}处"
            )
        elif not bind_result.passed:
            logger.warning(
                f"[正式模式阻断] {section_title}: "
                f"拦截{len(bind_result.blocked_claims)}处未验证数据声明"
            )

        return bind_result.cleaned_text, bind_result

    def validate_output(self, output: SectionWriteOutput) -> bool:
        if not output.content:
            return False
        if len(output.content) < 50:
            return False
        return True

    async def _do_write(
        self,
        section_title: str,
        section_summary: str,
        paper_title: str,
        evidence_list: list[Evidence],
        estimated_words: int,
        context: dict,
        attempt: int,
    ) -> tuple[str, list[str], list[str]]:
        evidence_text = "\n".join(
            f"[{i + 1}] {ev.authors[0] if ev.authors else '佚名'}等({ev.year}). "
            f"{ev.title}. {ev.citation}"
            for i, ev in enumerate(evidence_list[:10])
        )

        retry_hint = ""
        if attempt > 0:
            retry_hint = f"\n（这是第{attempt + 1}次重试，请改进上一版的内容质量和引用准确性）"

        forbidden_hint = ""
        if self._forbidden_claims:
            forbidden_hint = "\n\n【严禁出现的表述】（违反将被系统拦截并删除）:\n"
            for fc in self._forbidden_claims[:8]:
                forbidden_hint += f"- 禁止: {fc}\n"
            forbidden_hint += "\n不要在正文中出现具体数字（百分比、人数、均值等），可以用定性描述代替。"

        mock_hint = ""
        if self._run_mode == "mock":
            mock_hint = (
                "\n\n【Mock模式写作要求】\n"
                "1. 不要写具体数字（人数、百分比、均值、问卷数量、访谈人数、平台数据等）\n"
                "2. 不要编造数据声明（如\"280份问卷\"\"82%的学生认为\"\"M=4.2\"）\n"
                "3. 用定性描述代替定量声明\n"
                "4. 可写\"初步观察表明\"\"教师反馈显示\"等弱表达\n"
                "5. 如需引用数据，留白为\"【待补充xxx数据】\"\n"
            )

        prompt = f"""请撰写学术论文章节正文。

【论文标题】{paper_title}
【本节标题】{section_title}
【本节概要】{section_summary}
【预计字数】{estimated_words}字
【可用参考文献】（共{len(evidence_list)}条）
{evidence_text}
{retry_hint}{forbidden_hint}{mock_hint}

写作要求：
1. 学术语言严谨，符合中文核心期刊风格
2. 每个关键断言后，在正文中标注文献编号，如「研究表明（[3][7]）」
3. 避免简单罗列文献，要有综合归纳和批判性分析
4. 字数接近{estimated_words}字
5. 段落分明，逻辑递进
6. 严禁编造具体数字和虚假数据声明

请直接输出正文："""

        result = await self._router.generate(
            prompt=prompt,
            task_type="writing",
            system_prompt="你是中文核心期刊资深编辑。写作风格严谨、逻辑清晰、引注规范。严禁编造数据、问卷、访谈人数、百分比等未经核实的数字。如需引用数据，使用定性描述。",
            temperature=0.6,
            max_tokens=8192,
        )

        evidence_ids_used = [
            ev.evidence_id for ev in evidence_list
            if any(author in result for author in ev.authors[:1])
        ][:10]

        risk_flags = []
        if len(result) < estimated_words * 0.5:
            risk_flags.append(f"字数不足（目标{estimated_words}，实际{len(result)}）")

        return result, evidence_ids_used, risk_flags

    # ============ V1.1.2 兼容旧接口 ============

    async def write_sections(
        self,
        outline: PaperOutline,
        evidence_map: dict[str, list[Evidence]],
        min_words_per_section: int = 1000,
    ) -> list[dict]:
        sections: list[dict] = []
        for i, section in enumerate(outline.sections):
            logger.info(f"正在写作第{i + 1}/{len(outline.sections)}节: {section.title}")

            section_evidence = evidence_map.get(section.id, [])
            evidence_ids = [ev.evidence_id for ev in section_evidence]

            try:
                content = await self.write_section(
                    section=section,
                    paper_title=outline.title,
                    evidence=section_evidence,
                    word_count=section.estimated_words or min_words_per_section,
                )
            except Exception as e:
                logger.error(f"第{i + 1}节写作失败: {e}")
                content = f"（本节写作失败: {e}）"

            ps = {
                "section_id": section.id,
                "title": section.title,
                "level": section.level,
                "content": content,
                "evidence_ids": evidence_ids,
                "word_count": len(content),
                "status": "draft",
            }
            sections.append(ps)

            if i < len(outline.sections) - 1:
                await asyncio.sleep(0.5)

        return sections

    async def write_section(
        self,
        section: Section,
        paper_title: str,
        evidence: list[Evidence] | None = None,
        word_count: int = 1500,
    ) -> str:
        if evidence is None:
            evidence = []

        evidence_text = "\n".join(
            f"[{i + 1}] {ev.authors[0]}等({ev.year}). {ev.title}. {ev.citation}"
            for i, ev in enumerate(evidence[:10])
        )

        prompt = f"""请撰写学术论文以下章节的正文。

【论文标题】{paper_title}
【当前章节】{section.title}
【章节概要】{section.summary or '暂无概要'}
【目标字数】{word_count}字
【可用证据】（请在正文中用 [编号] 引注）
{evidence_text if evidence_text else '（暂无直接证据）'}

要求：
1. 使用高质量的学术中文，逻辑严密
2. 每个核心观点后必须引注文献编号
3. 适当使用术语但不过度专业化
4. 段落组织清晰
5. 字数控制在{word_count}字的±20%范围内

请直接输出完整正文："""

        try:
            content = await self._router.generate(
                prompt=prompt,
                task_type="writing",
                temperature=0.6,
                max_tokens=8192,
            )
            logger.info(f"章节'{section.title}'写作完成: {len(content)}字")
            return content
        except Exception as e:
            logger.error(f"章节写作失败: {e}")
            return f"## {section.title}\n\n（写作失败: {e}）"

    async def rewrite_section(
        self,
        original_content: str,
        reviewer_feedback: str,
        evidence: list[Evidence] | None = None,
    ) -> str:
        if evidence is None:
            evidence = []

        evidence_text = "\n".join(
            f"- {ev.authors[0]}等({ev.year}). {ev.title}" for ev in evidence[:5]
        ) if evidence else "无补充证据"

        prompt = f"""请根据以下审稿反馈，改写章节正文。

【审稿反馈】
{reviewer_feedback}

【原始正文】
{original_content[:3000]}

【可补充证据】
{evidence_text}

改写要求：
1. 严格遵照审稿反馈逐条修改
2. 保持学术风格和逻辑连贯性
3. 适当补充证据引用
4. 保持原文字数范围

请直接输出改写后正文："""

        try:
            content = await self._router.generate(
                prompt=prompt, task_type="writing", temperature=0.5, max_tokens=8192,
            )
            return content
        except Exception as e:
            logger.error(f"改写失败: {e}")
            return original_content

    async def write_revision_notes(
        self, original: str, revised: str, feedback: str
    ) -> str:
        prompt = f"""请根据以下审稿反馈和修改情况，生成修改说明（约500字）。

反馈: {feedback[:1000]}

请说明每一条反馈的修改情况。"""

        try:
            return await self._router.generate(
                prompt=prompt, task_type="writing", temperature=0.4, max_tokens=2048,
            )
        except Exception:
            return "（修改说明生成失败）"

    def collect_evidence_for_section(
        self, section_id: str, allowed_claim_types: list[str] | None = None
    ) -> list[str]:
        """
        [V1.1.4] 收集某章节可用证据的 evidence_id 列表

        Args:
            section_id: 章节ID
            allowed_claim_types: 允许的论断类型

        Returns:
            evidence_id 列表
        """
        if not self._evidence_store:
            return []

        evidence_ids = []
        lit = self._evidence_store.get_evidence_by_type("literature")
        for ev in lit:
            if not getattr(ev, "is_mock", False) and getattr(ev, "is_real", True):
                evidence_ids.append(getattr(ev, "evidence_id", ""))

        data_ev = self._evidence_store.get_evidence_by_type("data")
        for ev in data_ev:
            if getattr(ev, "is_real", False):
                evidence_ids.append(getattr(ev, "evidence_id", ""))

        return evidence_ids

    def get_evidence_context_for_writing(self) -> dict:
        """
        [V1.1.4] 获取写作上下文中的证据摘要

        Returns:
            {
                evidence_ids: [...],
                forbidden_claims: [...],
                allowed_claim_types: [...],
                has_real_literature: bool,
                has_real_data: bool,
            }
        """
        if not self._evidence_store:
            return {
                "evidence_ids": [],
                "forbidden_claims": self._forbidden_claims,
                "allowed_claim_types": [],
                "has_real_literature": False,
                "has_real_data": False,
            }

        from core.evidence_store import EvidenceType
        lit = self._evidence_store.get_evidence_by_type(EvidenceType.LITERATURE)
        data_ev = self._evidence_store.get_evidence_by_type(EvidenceType.DATA)

        evidence_ids = []
        for ev in lit:
            if not getattr(ev, "is_mock", False):
                evidence_ids.append(getattr(ev, "evidence_id", ""))
        for ev in data_ev:
            if getattr(ev, "is_real", False):
                evidence_ids.append(getattr(ev, "evidence_id", ""))

        return {
            "evidence_ids": evidence_ids,
            "forbidden_claims": self._forbidden_claims,
            "allowed_claim_types": self._allowed_data_sources,
            "has_real_literature": any(
                getattr(ev, "verification_status", "") in ("verified", "metadata_verified")
                for ev in lit
            ),
            "has_real_data": any(
                getattr(ev, "is_real", False) for ev in data_ev
            ),
        }