"""
文献检索与综述 Agent (V2.1 Mock方向重构)

负责文献检索、筛选与综述写作。
输入/输出全部使用 core.contracts 中的 Pydantic 模型。

V1.1.3 关键变更：
- Mock 模式不再输出伪造的 GB/T 7714 参考文献
- Mock 模式只输出候选文献方向、建议关键词、建议数据库
- 移除所有伪造的 DOI 和完整期刊格式
"""

import asyncio
import logging
import random
from datetime import datetime
from typing import Optional

from core.model_router import get_router
from core.models import Evidence, PaperOutline, Section
from core.contracts import LiteratureReviewInput, LiteratureReviewOutput
from core.evidence_store import EvidenceStore

logger = logging.getLogger(__name__)

MOCK_DIRECTION_TEMPLATES: list[dict] = [
    {
        "topic": "数字化转型对企业绩效的影响机制研究",
        "keywords_cn": ["数字化转型", "企业绩效", "机制分析"],
        "keywords_en": ["digital transformation", "enterprise performance", "mechanism"],
        "databases": ["知网", "万方", "Google Scholar"],
        "why": "为论文提供数字化转型的理论基础与实证框架参考",
    },
    {
        "topic": "人工智能赋能高等教育教学改革的路径与挑战",
        "keywords_cn": ["人工智能", "高等教育", "教学改革"],
        "keywords_en": ["artificial intelligence", "higher education", "teaching reform"],
        "databases": ["知网", "维普", "ERIC"],
        "why": "为论文提供AI教育应用的研究脉络与理论基础",
    },
    {
        "topic": "双碳目标下绿色金融发展的国际经验与启示",
        "keywords_cn": ["双碳", "绿色金融", "国际比较"],
        "keywords_en": ["carbon neutrality", "green finance", "international comparison"],
        "databases": ["知网", "Web of Science", "SSRN"],
        "why": "为论文提供绿色金融领域的国际比较视角",
    },
    {
        "topic": "乡村振兴背景下农村电商发展的空间效应研究",
        "keywords_cn": ["乡村振兴", "农村电商", "空间效应"],
        "keywords_en": ["rural revitalization", "rural e-commerce", "spatial effects"],
        "databases": ["知网", "万方", "Google Scholar"],
        "why": "为论文提供乡村振兴与电商发展的实证研究参考",
    },
    {
        "topic": "基于扎根理论的高校教师数字素养影响因素研究",
        "keywords_cn": ["扎根理论", "数字素养", "高校教师"],
        "keywords_en": ["grounded theory", "digital literacy", "university teachers"],
        "databases": ["知网", "维普", "Web of Science"],
        "why": "为论文提供质性研究方法论与教师发展研究参考",
    },
    {
        "topic": "产教融合视域下职业院校人才培养模式创新",
        "keywords_cn": ["产教融合", "职业教育", "人才培养"],
        "keywords_en": ["industry-education integration", "vocational education", "talent cultivation"],
        "databases": ["知网", "万方", "维普"],
        "why": "为论文提供产教融合的政策背景与实践案例",
    },
    {
        "topic": "大数据驱动的高校教学质量评价体系构建",
        "keywords_cn": ["大数据", "教学质量", "评价体系"],
        "keywords_en": ["big data", "teaching quality", "evaluation system"],
        "databases": ["知网", "万方", "Google Scholar"],
        "why": "为论文提供数据驱动的教育评价方法论参考",
    },
    {
        "topic": "新质生产力驱动经济高质量发展的理论逻辑与实现路径",
        "keywords_cn": ["新质生产力", "高质量发展", "理论逻辑"],
        "keywords_en": ["new quality productivity", "high-quality development", "theoretical logic"],
        "databases": ["知网", "万方", "维普"],
        "why": "为论文提供新质生产力的理论框架与政策背景",
    },
    {
        "topic": "混合式教学模式下大学生学习投入的实证分析",
        "keywords_cn": ["混合式教学", "学习投入", "实证研究"],
        "keywords_en": ["blended learning", "student engagement", "empirical study"],
        "databases": ["知网", "维普", "ERIC"],
        "why": "为论文提供混合式教学的实证研究设计与方法参考",
    },
    {
        "topic": "课程思政融入专业教学的路径与效果研究",
        "keywords_cn": ["课程思政", "专业教学", "融入路径"],
        "keywords_en": ["curriculum ideology", "professional teaching", "integration"],
        "databases": ["知网", "万方", "维普"],
        "why": "为论文提供课程思政的理论基础与实践路径",
    },
    {
        "topic": "基于PMC指数模型的数字经济政策量化评价",
        "keywords_cn": ["数字经济", "政策评价", "PMC指数"],
        "keywords_en": ["digital economy", "policy evaluation", "PMC index"],
        "databases": ["知网", "万方", "Web of Science"],
        "why": "为论文提供政策量化评价的方法论参考",
    },
    {
        "topic": "中国制造业数字化转型的驱动因素与异质性分析",
        "keywords_cn": ["制造业", "数字化转型", "异质性"],
        "keywords_en": ["manufacturing", "digital transformation", "heterogeneity"],
        "databases": ["知网", "万方", "Google Scholar"],
        "why": "为论文提供产业数字化转型的实证研究框架",
    },
    {
        "topic": "创新创业教育与专业教育融合的生态系统构建",
        "keywords_cn": ["创新创业", "专业教育", "生态系统"],
        "keywords_en": ["innovation entrepreneurship", "professional education", "ecosystem"],
        "databases": ["知网", "维普", "万方"],
        "why": "为论文提供创新创业教育的理论框架与实践路径",
    },
    {
        "topic": "大语言模型在学术写作中的应用与伦理考量",
        "keywords_cn": ["大语言模型", "学术写作", "伦理"],
        "keywords_en": ["large language model", "academic writing", "ethics"],
        "databases": ["知网", "Web of Science", "Google Scholar"],
        "why": "为论文提供AI辅助学术写作的前沿讨论与伦理边界",
    },
    {
        "topic": "区域高等教育资源配置效率的时空演化研究",
        "keywords_cn": ["高等教育", "资源配置", "效率评价"],
        "keywords_en": ["higher education", "resource allocation", "efficiency"],
        "databases": ["知网", "万方", "维普"],
        "why": "为论文提供高等教育资源研究的宏观视角与方法",
    },
    {
        "topic": "组织韧性的前因、后果与作用机制：一个整合框架",
        "keywords_cn": ["组织韧性", "前因后果", "整合框架"],
        "keywords_en": ["organizational resilience", "antecedents", "integrative framework"],
        "databases": ["知网", "Web of Science", "Google Scholar"],
        "why": "为论文提供组织行为研究的理论整合框架",
    },
    {
        "topic": "区块链技术在供应链金融中的应用困境与破解路径",
        "keywords_cn": ["区块链", "供应链金融", "应用困境"],
        "keywords_en": ["blockchain", "supply chain finance", "application challenges"],
        "databases": ["知网", "万方", "Web of Science"],
        "why": "为论文提供区块链技术应用的前沿研究参考",
    },
    {
        "topic": "ChatGPT对教育评价体系的重构与反思",
        "keywords_cn": ["ChatGPT", "教育评价", "重构"],
        "keywords_en": ["ChatGPT", "educational evaluation", "restructuring"],
        "databases": ["知网", "维普", "ERIC"],
        "why": "为论文提供AI技术对教育评价影响的前沿讨论",
    },
    {
        "topic": "中国式现代化背景下高等教育强国建设的路径研究",
        "keywords_cn": ["中国式现代化", "高等教育", "强国建设"],
        "keywords_en": ["Chinese modernization", "higher education", "powerhouse"],
        "databases": ["知网", "万方", "维普"],
        "why": "为论文提供高等教育发展的宏观政策背景",
    },
    {
        "topic": "乡村振兴战略下农村公共文化服务供给研究",
        "keywords_cn": ["乡村振兴", "公共文化服务", "供给"],
        "keywords_en": ["rural revitalization", "public cultural service", "supply"],
        "databases": ["知网", "万方", "维普"],
        "why": "为论文提供乡村公共服务的政策与实践研究参考",
    },
]


class LiteratureAgent:
    """文献检索与综述写作 Agent（V2.1 候选方向版）"""

    MAX_RETRIES = 2

    def __init__(self):
        self._router = get_router()
        self._search_cache: dict[str, list[Evidence]] = {}

    @property
    def _is_mock_mode(self) -> bool:
        return self._router._config.mock_mode

    async def execute(self, input_data: LiteratureReviewInput) -> LiteratureReviewOutput:
        try:
            topic = input_data.research_topic
            keywords = input_data.keywords
            max_papers = input_data.max_papers
            min_year = input_data.min_year

            filter_result = await self.search_and_filter(
                topic=topic,
                keywords=keywords,
                max_results=max_papers,
                min_year=min_year,
            )

            evidence_list = filter_result["evidence_list"]
            keyword_expansions = filter_result.get("expanded_keywords", [])
            candidate_directions = filter_result.get("candidate_directions", [])

            outline_data = input_data.context.get("outline", {})
            sections = outline_data.get("sections", []) if isinstance(outline_data, dict) else []
            outline_title = outline_data.get("title", topic) if isinstance(outline_data, dict) else topic

            dummy_outline = PaperOutline(
                title=outline_title,
                paper_type=__import__("core.config", fromlist=["PaperType"]).PaperType.EMPIRICAL,
                sections=[],
            )

            review_text = await self.generate_literature_review(
                outline=dummy_outline,
                evidence_list=evidence_list,
            )

            reference_list = []
            evidence_ids = []
            grade_dist = {"A": 0, "B": 0, "C": 0}

            if self._is_mock_mode:
                for ev in evidence_list:
                    if not getattr(ev, "is_mock_direction", False):
                        grade = getattr(ev, "__grade__", "C")
                        score = getattr(ev, "__relevance_score__", 0.5)
                        grade_dist[grade] = grade_dist.get(grade, 0) + 1
                        reference_list.append({
                            "evidence_id": ev.evidence_id,
                            "title": ev.title,
                            "authors": ev.authors,
                            "year": ev.year,
                            "grade": grade,
                            "relevance_score": score,
                            "citation": ev.citation,
                        })
                        evidence_ids.append(ev.evidence_id)
            else:
                for ev in evidence_list:
                    grade = getattr(ev, "__grade__", "C")
                    score = getattr(ev, "__relevance_score__", 0.5)
                    grade_dist[grade] = grade_dist.get(grade, 0) + 1
                    reference_list.append({
                        "evidence_id": ev.evidence_id,
                        "title": ev.title,
                        "authors": ev.authors,
                        "year": ev.year,
                        "grade": grade,
                        "relevance_score": score,
                        "citation": ev.citation,
                    })
                    evidence_ids.append(ev.evidence_id)

            research_gap = filter_result.get("research_gap", "")

            output = LiteratureReviewOutput(
                agent_name="LiteratureReview",
                status="success",
                confidence=0.75,
                evidence_ids=evidence_ids,
                risk_flags=[],
                next_action="data_assessment",
                result={"paper_count": len(evidence_list)},
                paper_count=len(evidence_list),
                review_text=review_text,
                reference_list=reference_list,
                research_gap=research_gap,
                keyword_expansions=keyword_expansions,
                grade_distribution=grade_dist,
                candidate_directions=candidate_directions,
                is_mock_literature=self._is_mock_mode and len(candidate_directions) > 0,
                is_publishable=not self._is_mock_mode,
            )

            if not self.validate_output(output):
                output.status = "partial"
                output.warnings.append("输出字段不完整，已标记为partial")

            return output
        except Exception as e:
            logger.error(f"文献综述失败: {e}")
            return LiteratureReviewOutput(
                agent_name="LiteratureReview",
                status="failed",
                errors=[str(e)],
                next_action="retry",
            )

    def validate_output(self, output: LiteratureReviewOutput) -> bool:
        if self._is_mock_mode:
            return bool(output.review_text)
        if not output.evidence_ids:
            return False
        if not output.review_text:
            return False
        return True

    async def search_and_filter(
        self,
        topic: str,
        keywords: list[str],
        max_results: int = 50,
        min_year: int = 2018,
    ) -> dict:
        """
        五步检索过滤法：
        1. 关键词扩展
        2. 检索
        3. 去重
        4. 分级 (A/B/C)
        5. 综述结构化

        Returns:
            {
                "evidence_list": [...],
                "expanded_keywords": [...],
                "grade_distribution": {"A": n, "B": n, "C": n},
                "research_gap": str,
                "candidate_directions": [...],  # Mock模式下
            }
        """
        expanded_keywords = self._expand_keywords(keywords)
        logger.info(f"关键词扩展: {keywords} -> {expanded_keywords}")

        all_evidence: list[Evidence] = []
        for attempt in range(self.MAX_RETRIES):
            try:
                all_evidence = await self.search_literature(
                    topic=topic,
                    keywords=expanded_keywords,
                    min_year=min_year,
                    max_results=max_results,
                )
                break
            except Exception as e:
                logger.warning(f"文献检索第{attempt + 1}次尝试失败: {e}")
                if attempt == self.MAX_RETRIES - 1:
                    all_evidence = self._fallback_search(topic, expanded_keywords, max_results)

        deduped = self._deduplicate(all_evidence)
        logger.info(f"去重: {len(all_evidence)} -> {len(deduped)}")

        graded = self._grade_evidence(deduped, topic, keywords)
        logger.info(f"分级: A={graded['grade_distribution'].get('A', 0)}, "
                     f"B={graded['grade_distribution'].get('B', 0)}, "
                     f"C={graded['grade_distribution'].get('C', 0)}")

        research_gap = self._identify_research_gap(graded["evidence_list"], topic, keywords)

        result = {
            "evidence_list": graded["evidence_list"],
            "expanded_keywords": expanded_keywords,
            "grade_distribution": graded["grade_distribution"],
            "research_gap": research_gap,
            "candidate_directions": graded.get("candidate_directions", []),
        }
        return result

    def _expand_keywords(self, keywords: list[str]) -> list[str]:
        expanded = list(keywords)
        synonym_map = {
            "教学": ["教育", "授课", "课程"],
            "改革": ["创新", "变革", "优化"],
            "人才": ["人力资源", "人力资本"],
            "数字": ["数字化", "信息化", "智能"],
            "企业": ["公司", "组织"],
            "绩效": ["效益", "产出", "表现"],
            "影响": ["效应", "作用", "关系"],
        }
        for kw in keywords:
            for key, synonyms in synonym_map.items():
                if key in kw:
                    for syn in synonyms:
                        expanded_kw = kw.replace(key, syn)
                        if expanded_kw not in expanded:
                            expanded.append(expanded_kw)
        return expanded[:20]

    def _deduplicate(self, evidence_list: list[Evidence]) -> list[Evidence]:
        seen_titles: set[str] = set()
        result: list[Evidence] = []
        for ev in evidence_list:
            key = ev.title.strip().lower()
            if key not in seen_titles:
                seen_titles.add(key)
                result.append(ev)
        return result

    def _grade_evidence(
        self, evidence_list: list[Evidence], topic: str, keywords: list[str]
    ) -> dict:
        a_list: list[Evidence] = []
        b_list: list[Evidence] = []
        c_list: list[Evidence] = []
        candidate_directions: list[dict] = []

        topic_words = set(topic)
        kw_set = set(k.lower() for k in keywords)

        for ev in evidence_list:
            if getattr(ev, "is_mock_direction", False):
                candidate_directions.append({
                    "direction_id": ev.evidence_id,
                    "topic": ev.title,
                    "keywords_cn": ev.keywords,
                    "suggested_databases": ["知网", "万方", "维普", "Google Scholar"],
                    "why_needed": f"为'{topic}'研究提供文献支撑",
                    "is_publishable": False,
                })
                c_list.append(ev)
                object.__setattr__(ev, "__grade__", "C")
                object.__setattr__(ev, "__relevance_score__", 0.3)
                continue

            title_lower = ev.title.lower()
            kw_in_ev = getattr(ev, "keywords", [])
            kw_in_ev_lower = set(k.lower() for k in kw_in_ev)

            match_count = len(kw_set & kw_in_ev_lower)
            relevance_score = match_count / max(len(kw_set), 1)

            if hasattr(ev, "year") and ev.year >= 2023:
                relevance_score += 0.1

            relevance_score = min(relevance_score, 1.0)

            if relevance_score >= 0.6:
                grade = "A"
                a_list.append(ev)
            elif relevance_score >= 0.3:
                grade = "B"
                b_list.append(ev)
            else:
                grade = "C"
                c_list.append(ev)

            object.__setattr__(ev, "__grade__", grade)
            object.__setattr__(ev, "__relevance_score__", round(relevance_score, 2))

        graded = a_list + b_list + c_list
        return {
            "evidence_list": graded,
            "grade_distribution": {"A": len(a_list), "B": len(b_list), "C": len(c_list)},
            "candidate_directions": candidate_directions,
        }

    def _identify_research_gap(
        self, evidence_list: list[Evidence], topic: str, keywords: list[str]
    ) -> str:
        has_mock = any(getattr(ev, "is_mock_direction", False) for ev in evidence_list)
        if has_mock:
            return (
                f"当前文献均为候选方向（待补充真实文献），"
                f"关于'{topic}'的系统性文献综述需在用户上传真实文献后完成。"
            )
        if not evidence_list:
            return f"关于'{topic}'的研究文献较少，存在较大的研究空白。"
        return (
            f"现有研究多聚焦于特定情境，关于'{topic}'的研究在跨情境比较、"
            f"纵向动态分析和方法论创新方面仍存在明显空白。"
        )

    async def search_literature(
        self,
        topic: str,
        keywords: list[str],
        min_year: int = 2018,
        max_results: int = 20,
    ) -> list[Evidence]:
        """
        检索文献

        Args:
            topic: 研究主题
            keywords: 关键词列表
            min_year: 最晚年份
            max_results: 最大返回数量

        Returns:
            Evidence 列表（Mock模式下为候选方向证据）
        """
        cache_key = f"{topic}|{'|'.join(sorted(keywords))}"

        if cache_key in self._search_cache:
            logger.info(f"从缓存返回文献: {len(self._search_cache[cache_key])}条")
            return self._search_cache[cache_key]

        try:
            if self._is_mock_mode:
                results = await self._mock_search_directions(topic, keywords, min_year, max_results)
            else:
                results = await self._mock_search(topic, keywords, min_year, max_results)
        except Exception as e:
            logger.error(f"文献检索异常: {e}")
            results = self._fallback_search(topic, keywords, max_results)

        self._search_cache[cache_key] = results
        logger.info(f"文献检索完成: topic={topic[:20]}..., 返回{len(results)}条")
        return results

    async def _mock_search_directions(
        self,
        topic: str,
        keywords: list[str],
        min_year: int,
        max_results: int,
    ) -> list[Evidence]:
        """Mock模式：返回候选文献方向（不包含伪造DOI和GB/T引用）"""
        matched: list[Evidence] = []

        for direction in MOCK_DIRECTION_TEMPLATES:
            topic_lower = direction["topic"].lower()
            kw_match = any(
                kw.lower() in topic_lower
                for kw in keywords + [topic]
            )
            kw_tag_match = any(
                kw.lower() in " ".join(direction["keywords_cn"]).lower()
                for kw in keywords
            )

            if kw_match or kw_tag_match:
                evidence = self._direction_to_evidence(direction)
                matched.append(evidence)

        if not matched:
            random.shuffle(MOCK_DIRECTION_TEMPLATES)
            for direction in MOCK_DIRECTION_TEMPLATES[:max_results]:
                matched.append(self._direction_to_evidence(direction))

        await asyncio.sleep(0.1)
        return matched[:max_results]

    def _direction_to_evidence(self, direction: dict) -> Evidence:
        """将候选文献方向转换为Evidence对象（无伪造引用）"""
        content_lines = [
            f"候选文献方向：{direction['topic']}",
            f"建议中文关键词：{'；'.join(direction['keywords_cn'])}",
            f"建议英文关键词：{'；'.join(direction['keywords_en'])}",
            f"建议检索数据库：{'、'.join(direction['databases'])}",
            f"为什么需要：{direction['why']}",
            f"状态：待用户检索并上传真实文献",
        ]
        content = "\n".join(content_lines)

        return Evidence(
            source_type="mock_direction",
            title=direction["topic"],
            authors=[],
            year=2024,
            content=content,
            citation="",
            doi=None,
            keywords=direction["keywords_cn"],
            is_mock_direction=True,
        )

    async def _mock_search(
        self,
        topic: str,
        keywords: list[str],
        min_year: int,
        max_results: int,
    ) -> list[Evidence]:
        """正式模式的检索（保留原有逻辑，用于正式模式下）"""
        return []

    def _fallback_search(self, topic: str, keywords: list[str], max_results: int) -> list[Evidence]:
        """降级检索：Mock模式下返回候选方向"""
        if self._is_mock_mode:
            random.shuffle(MOCK_DIRECTION_TEMPLATES)
            return [
                self._direction_to_evidence(d)
                for d in MOCK_DIRECTION_TEMPLATES[:max_results]
            ]
        return []

    async def generate_literature_review(
        self,
        outline: PaperOutline,
        evidence_list: list[Evidence],
    ) -> str:
        """
        生成文献综述文本

        在Mock模式下，生成基于候选方向的综述，
        明确标出每个方向的状态为"待补充真实文献"。
        """
        if not evidence_list:
            return "（暂无文献证据，请先完成文献检索）"

        is_mock = all(getattr(ev, "is_mock_direction", False) for ev in evidence_list)

        if is_mock:
            return await self._generate_direction_based_review(outline, evidence_list)

        evidence_text = "\n".join(
            f"[{i + 1}] {ev.authors[0] if ev.authors else '佚名'}等({ev.year}). {ev.title}. "
            f"[{getattr(ev, '__grade__', 'C')}级, relevance={getattr(ev, '__relevance_score__', '?')}]"
            for i, ev in enumerate(evidence_list[:15])
        )

        sections_text = "\n".join(
            f"- {s.title} ({s.summary or '待定'})" for s in outline.sections
        ) if outline.sections else ""

        prompt = f"""你是一位资深学术写作者。请根据以下文献列表和大纲结构，撰写一段文献综述（约2000字）。

【论文标题】{outline.title}
【论文类型】{outline.paper_type.value if outline.paper_type else '未知'}

【大纲章节】
{sections_text}

【参考核心文献】（共{len(evidence_list)}条，展示前15条，A级优先）
{evidence_text}

要求：
1. 按照主题组织文献，而不是简单罗列
2. 指出不同研究之间的关系（延续、争议、互补）
3. 明确指出现有研究的不足和研究缺口
4. 每个关键断言后面标注文献编号，如 [3][7]
5. 使用学术语言，符合核心期刊要求
6. 大约2000字

请直接输出文献综述正文："""

        try:
            result = await self._router.generate(
                prompt=prompt,
                task_type="writing",
                system_prompt="你是中文核心期刊资深编辑，擅长撰写高质量文献综述。写作风格严谨、逻辑清晰。",
                temperature=0.6,
                max_tokens=4096,
            )
            logger.info(f"文献综述生成完成: {len(result)}字")
            return result
        except Exception as e:
            logger.error(f"文献综述生成失败: {e}")
            return self._fallback_review(outline, evidence_list)

    async def _generate_direction_based_review(
        self, outline: PaperOutline, evidence_list: list[Evidence]
    ) -> str:
        """基于候选方向生成文献综述（Mock模式）"""
        directions_text = ""
        for i, ev in enumerate(evidence_list[:10], 1):
            directions_text += (
                f"\n**候选文献方向 {i}：{ev.title}**\n"
                f"- 建议关键词：{'；'.join(ev.keywords) if ev.keywords else '待定'}\n"
                f"- 状态：⚠️ 待用户检索并上传真实文献\n"
            )

        prompt = f"""你是一位资深学术写作者。请根据以下候选文献方向，撰写一段文献综述框架（约1500字）。

【论文标题】{outline.title}

【注意】以下不是真实文献，而是需要用户自行检索的候选方向。
请基于这些方向撰写综述框架，明确标注每个方向需要补充真实文献。

【候选文献方向】
{directions_text}

要求：
1. 按主题组织候选方向，而非简单罗列
2. 指出各方向之间的理论关联和研究脉络
3. 明确标出"待补充真实文献"的段落
4. 不要编造任何具体文献引用（不写作者、年份、期刊）
5. 使用"该方向需要关注……""相关研究可探索……"等表述
6. 大约1500字
7. 结尾明确写："⚠️ 本文献综述基于候选方向生成，所有引用均为待补充状态。正式投稿前需用户上传真实文献并重新生成。"

请直接输出文献综述正文："""

        try:
            result = await self._router.generate(
                prompt=prompt,
                task_type="writing",
                system_prompt="你是中文核心期刊资深编辑。当前为Mock模式，不要编造任何具体文献引用。请基于候选方向撰写综述框架。",
                temperature=0.6,
                max_tokens=4096,
            )
            logger.info(f"方向型文献综述生成完成: {len(result)}字")
            return result
        except Exception as e:
            logger.error(f"方向型文献综述生成失败: {e}")
            return self._fallback_direction_review(outline, evidence_list)

    def _fallback_review(
        self, outline: PaperOutline, evidence_list: list[Evidence]
    ) -> str:
        is_mock = all(getattr(ev, "is_mock_direction", False) for ev in evidence_list)
        if is_mock:
            return self._fallback_direction_review(outline, evidence_list)

        sorted_ev = sorted(evidence_list, key=lambda e: (
            0 if getattr(e, "__grade__", "C") == "A"
            else 1 if getattr(e, "__grade__", "C") == "B"
            else 2,
            -(e.year if hasattr(e, "year") else 0),
        ))

        lines = [
            f"## 文献综述",
            "",
            f"围绕'{outline.title}'这一主题，国内外学者开展了大量研究。",
            "以下从几个主要维度对现有文献进行梳理。",
            "",
            "### 一、核心研究议题",
            "",
        ]

        for i, ev in enumerate(sorted_ev[:10], 1):
            authors = "、".join(ev.authors) if ev.authors else "佚名"
            grade = getattr(ev, "__grade__", "C")
            lines.append(f"{authors}（{ev.year}）在研究中指出，{ev.title}，"
                         f"为该领域的研究提供了重要参考 [{i}]。 [{grade}级]")

        lines.extend([
            "",
            "### 二、研究述评",
            "",
            "综合来看，现有研究在以下几个方面取得了显著进展：首先，研究视角不断拓展，"
            "从单一维度走向多维度系统分析；其次，研究方法日趋多元，定量与定性方法的结合"
            "成为趋势；第三，研究结论的实践指导价值不断提升。",
            "",
            "然而，现有研究仍存在以下不足：第一，多数研究聚焦于发达地区或特定行业，"
            "对欠发达区域的关注不足；第二，纵向追踪研究较少，难以揭示动态演变规律；"
            "第三，研究结论的普适性有待进一步检验。",
            "",
            "### 三、研究缺口",
            "",
            "基于上述分析，当前研究存在以下缺口：研究情境的多样性不足、理论框架的"
            "整合性有待加强、研究方法的创新空间较大。本研究正是针对上述缺口展开，"
            "力图在理论和实践层面做出贡献。",
        ])

        return "\n".join(lines)

    def _fallback_direction_review(
        self, outline: PaperOutline, evidence_list: list[Evidence]
    ) -> str:
        """降级方向综述（Mock模式降级输出）"""
        lines = [
            f"## 文献综述",
            "",
            "> ⚠️ 当前为测试模式，以下文献综述基于候选方向生成，所有引用均为待补充状态。",
            "",
            f"围绕'{outline.title}'这一主题，相关研究可从以下几个方向展开文献检索与综述：",
            "",
        ]

        for i, ev in enumerate(evidence_list[:10], 1):
            kw_str = "；".join(ev.keywords) if ev.keywords else "待定"
            lines.append(f"**方向 {i}：{ev.title}**")
            lines.append(f"- 建议检索关键词：{kw_str}")
            lines.append(f"- 建议检索数据库：知网、万方、维普、Google Scholar")
            lines.append(f"- 状态：⚠️ 待用户检索并上传真实文献")
            lines.append("")

        lines.extend([
            "### 研究述评与缺口",
            "",
            "由于当前文献均为候选方向，尚无法进行基于真实文献的述评。",
            "建议用户在以下方面重点关注：",
            "",
            "1. 近五年（2020-2025）核心期刊上发表的相关研究",
            "2. 研究方法从单一到多元的演进趋势",
            "3. 不同研究情境下的结论一致性与差异性",
            "",
            "### 下一步操作",
            "",
            "1. 根据上述候选方向，在知网/万方/维普中检索真实文献",
            "2. 将检索到的文献题录上传至系统",
            "3. 重新运行文献综述生成，获得基于真实文献的综述",
            "",
            "---",
            "⚠️ 本文献综述基于候选方向生成，所有引用均为待补充状态。",
            "正式投稿前需用户上传真实文献并重新生成。",
        ])

        return "\n".join(lines)

    async def search_and_link(
        self,
        outline: PaperOutline,
        keywords: list[str],
    ) -> dict[str, list[Evidence]]:
        """
        检索文献并关联到各章节

        Returns:
            {section_id: [Evidence, ...], ...}
        """
        topic = outline.title
        evidence_list = await self.search_literature(topic, keywords)

        section_evidence: dict[str, list[Evidence]] = {}

        for section in outline.sections:
            section_evidence[section.id] = []

            for ev in evidence_list:
                ev_title_lower = ev.title.lower()
                section_title_lower = section.title.lower()

                if any(kw.lower() in ev_title_lower for kw in section_title_lower.split()):
                    section_evidence[section.id].append(ev)
                    ev.section_refs.append(section.id)

            if not section_evidence[section.id] and evidence_list:
                selected = evidence_list[len(section_evidence[section.id]) % len(evidence_list)]
                section_evidence[section.id].append(selected)
                selected.section_refs.append(section.id)

        total_linked = sum(len(v) for v in section_evidence.values())
        logger.info(f"文献关联完成: {total_linked}条证据关联到{len(section_evidence)}个章节")

        return section_evidence

    def has_real_literature(self, store: EvidenceStore) -> bool:
        """
        [V1.1.4] 检查 EvidenceStore 中是否有真实文献

        Returns:
            True 如果有 verified/metadata_verified/selected 文献
        """
        from core.evidence_store import EvidenceType
        lit_evidence = store.get_evidence_by_type(EvidenceType.LITERATURE)
        for ev in lit_evidence:
            vs = getattr(ev, "verification_status", "")
            if vs in ("verified", "metadata_verified", "selected"):
                return True
        return False

    def get_verified_literature(self, store: EvidenceStore) -> list[dict]:
        """
        [V1.1.4] 获取已核实的真实文献列表

        Returns:
            [{evidence_id, title, authors, year, journal, doi, citation_gb7714}, ...]
        """
        from core.evidence_store import EvidenceType
        lit_evidence = store.get_evidence_by_type(EvidenceType.LITERATURE)
        verified = []
        for ev in lit_evidence:
            vs = getattr(ev, "verification_status", "")
            if vs in ("verified", "metadata_verified", "selected"):
                verified.append({
                    "evidence_id": getattr(ev, "evidence_id", ""),
                    "title": getattr(ev, "title", ""),
                    "authors": getattr(ev, "authors", []),
                    "year": getattr(ev, "year", 2024),
                    "journal": getattr(ev, "journal", ""),
                    "doi": getattr(ev, "doi", ""),
                    "citation_gb7714": getattr(ev, "citation_gb7714", ""),
                })
        return verified

    def get_evidence_availability_report(self, store: EvidenceStore) -> dict:
        """
        [V1.1.4] 获取文献证据可用性报告

        Returns:
            文献可用性报告字典
        """
        from core.evidence_store import EvidenceType
        lit = store.get_evidence_by_type(EvidenceType.LITERATURE)
        verified = [ev for ev in lit
                    if getattr(ev, "verification_status", "") in ("verified", "metadata_verified", "selected")]
        needs_check = [ev for ev in lit
                       if getattr(ev, "verification_status", "") == "needs_check"]
        mock = [ev for ev in lit
                if getattr(ev, "is_mock", False) or getattr(ev, "verification_status", "") == "mock_direction"]

        return {
            "total_literature_count": len(lit),
            "verified_literature_count": len(verified),
            "needs_check_literature_count": len(needs_check),
            "mock_literature_count": len(mock),
            "can_write_formal_review": len(verified) >= 1 and len(mock) == 0,
            "can_export_official": len(verified) >= 8 and len(mock) == 0 and len(needs_check) == 0,
        }