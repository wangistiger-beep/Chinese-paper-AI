"""
论文事实账本

管理所有证据（文献/数据/用户输入/AI论断）：
- 四类证据的增删查改
- 按章节/类型/来源检索证据
- 引用真实性校验
- 论断-证据链校验
- 格式化引用输出

V1.1.3 新增：
- 可选 JSON 持久化（通过 EvidenceRepository）
- 项目级别隔离
"""

import json
import logging
from collections import defaultdict
from typing import Optional, Union

from .models import (
    Evidence,
    EvidenceType,
    EvidenceSource,
    LiteratureEvidence,
    DataEvidence,
    UserInputEvidence,
    GeneratedClaimEvidence,
    RealLiteratureEvidence,
    UploadedReferenceEvidence,
    PlatformLogEvidence,
    CourseEvaluationEvidence,
    StudentFeedbackEvidence,
    InterviewTextEvidence,
    CourseMaterialEvidence,
    CaseMaterialEvidence,
)

logger = logging.getLogger(__name__)

AnyEvidence = Union[
    Evidence, LiteratureEvidence, DataEvidence, UserInputEvidence, GeneratedClaimEvidence,
    RealLiteratureEvidence, UploadedReferenceEvidence,
    PlatformLogEvidence, CourseEvaluationEvidence, StudentFeedbackEvidence,
    InterviewTextEvidence, CourseMaterialEvidence, CaseMaterialEvidence,
]


class EvidenceStore:
    """论文事实账本（V1.1.3: 可选持久化）"""

    def __init__(self, max_evidence: int = 500, project_id: str | None = None, evidence_repo=None):
        self._evidence_map: dict[str, AnyEvidence] = {}
        self._section_index: dict[str, list[str]] = defaultdict(list)
        self._source_index: dict[str, list[str]] = defaultdict(list)
        self._type_index: dict[EvidenceType, list[str]] = defaultdict(list)
        self._claim_support_index: dict[str, list[str]] = defaultdict(list)
        self._max_evidence = max_evidence
        self._citation_counter: dict[str, int] = defaultdict(int)
        self._project_id = project_id
        self._repo = evidence_repo

        if self._repo:
            loaded = self._repo.load()
            restored = 0
            for eid, data in loaded.items():
                ev = self._deserialize_evidence(data)
                if ev:
                    self._evidence_map[eid] = ev
                    self._rebuild_indices(eid, ev)
                    restored += 1
            if restored > 0:
                logger.info(f"证据已从磁盘恢复: project={project_id}, count={restored}")

    # ==================== 证据增删查改 ====================

    def add_evidence(self, evidence: AnyEvidence) -> bool:
        """
        添加一条证据，自动判断证据类型

        Args:
            evidence: 证据对象（支持所有类型）

        Returns:
            是否添加成功
        """
        if len(self._evidence_map) >= self._max_evidence:
            logger.warning(f"证据库已满，上限 {self._max_evidence} 条")
            return False

        self._evidence_map[evidence.evidence_id] = evidence

        etype = self._detect_evidence_type(evidence)
        self._type_index[etype].append(evidence.evidence_id)

        source = self._detect_source(evidence)
        self._source_index[source].append(evidence.evidence_id)

        for section_id in getattr(evidence, "section_refs", []):
            if evidence.evidence_id not in self._section_index[section_id]:
                self._section_index[section_id].append(evidence.evidence_id)

        if isinstance(evidence, GeneratedClaimEvidence):
            for sup_id in evidence.supporting_evidence_ids:
                if evidence.evidence_id not in self._claim_support_index[sup_id]:
                    self._claim_support_index[sup_id].append(evidence.evidence_id)

        logger.debug(f"证据已添加: {evidence.evidence_id} [{etype.value}]")
        self._persist_if_needed()
        return True

    def add_evidence_batch(self, evidence_list: list[AnyEvidence]) -> int:
        """批量添加证据，返回成功添加数量"""
        count = 0
        for ev in evidence_list:
            if self.add_evidence(ev):
                count += 1
        return count

    def get_evidence(self, evidence_id: str) -> Optional[AnyEvidence]:
        """根据ID获取证据"""
        return self._evidence_map.get(evidence_id)

    def remove_evidence(self, evidence_id: str) -> bool:
        """删除一条证据"""
        ev = self._evidence_map.pop(evidence_id, None)
        if ev is None:
            return False

        etype = self._detect_evidence_type(ev)
        self._type_index[etype] = [
            eid for eid in self._type_index.get(etype, [])
            if eid != evidence_id
        ]

        source = self._detect_source(ev)
        self._source_index[source] = [
            eid for eid in self._source_index.get(source, [])
            if eid != evidence_id
        ]

        for section_id in getattr(ev, "section_refs", []):
            self._section_index[section_id] = [
                eid for eid in self._section_index.get(section_id, [])
                if eid != evidence_id
            ]

        self._claim_support_index.pop(evidence_id, None)
        for sup_ids in self._claim_support_index.values():
            if evidence_id in sup_ids:
                sup_ids.remove(evidence_id)

        logger.debug(f"证据已删除: {evidence_id}")
        self._persist_if_needed()
        return True

    def update_evidence(self, evidence: AnyEvidence) -> bool:
        """更新一条证据"""
        if evidence.evidence_id not in self._evidence_map:
            return False
        self.remove_evidence(evidence.evidence_id)
        return self.add_evidence(evidence)

    # ==================== 检索查询 ====================

    def get_evidence_by_section(self, section_id: str) -> list[AnyEvidence]:
        """获取指定章节关联的所有证据"""
        ids = self._section_index.get(section_id, [])
        return [self._evidence_map[eid] for eid in ids if eid in self._evidence_map]

    def get_evidence_by_source(self, source_type: str) -> list[AnyEvidence]:
        """按来源类型获取证据"""
        ids = self._source_index.get(source_type, [])
        return [self._evidence_map[eid] for eid in ids if eid in self._evidence_map]

    def get_evidence_by_type(self, evidence_type: EvidenceType) -> list[AnyEvidence]:
        """按证据类型获取证据"""
        ids = self._type_index.get(evidence_type, [])
        return [self._evidence_map[eid] for eid in ids if eid in self._evidence_map]

    def get_evidence_by_keyword(self, keyword: str) -> list[AnyEvidence]:
        """按关键词搜索证据"""
        keyword_lower = keyword.lower()
        results = []
        for ev in self._evidence_map.values():
            title = getattr(ev, "title", "")
            kw_list = getattr(ev, "keywords", [])
            content = getattr(ev, "content", getattr(ev, "abstract", ""))
            if (
                keyword_lower in title.lower()
                or any(keyword_lower in kw.lower() for kw in kw_list)
                or keyword_lower in content.lower()
            ):
                results.append(ev)
        return results

    def get_all_evidence(self) -> list[AnyEvidence]:
        """获取所有证据"""
        return list(self._evidence_map.values())

    def link_to_section(self, evidence_id: str, section_id: str) -> bool:
        """将证据关联到指定章节"""
        ev = self._evidence_map.get(evidence_id)
        if ev is None:
            return False
        section_refs = getattr(ev, "section_refs", None)
        if section_refs is not None and section_id not in section_refs:
            section_refs.append(section_id)
        if evidence_id not in self._section_index[section_id]:
            self._section_index[section_id].append(evidence_id)
        return True

    def unlink_from_section(self, evidence_id: str, section_id: str) -> bool:
        """取消证据与章节的关联"""
        ev = self._evidence_map.get(evidence_id)
        if ev is None:
            return False
        section_refs = getattr(ev, "section_refs", None)
        if section_refs is not None and section_id in section_refs:
            section_refs.remove(section_id)
        self._section_index[section_id] = [
            eid for eid in self._section_index.get(section_id, [])
            if eid != evidence_id
        ]
        return True

    # ==================== 引用校验 ====================

    def validate_citations(self) -> dict:
        """
        校验所有引用是否真实存在

        Returns:
            {
                "total": 总证据数,
                "validated": 已验证数,
                "unvalidated": 未验证数,
                "issues": [{evidence_id, issue}, ...]
            }
        """
        total = len(self._evidence_map)
        validated = 0
        issues = []

        for ev in self._evidence_map.values():
            checks = []

            if isinstance(ev, Evidence):
                if ev.doi and not ev.doi.startswith("10."):
                    checks.append(f"DOI 格式异常: {ev.doi}")
                if not ev.title:
                    checks.append("缺少文献标题")
                if not ev.citation:
                    checks.append("缺少引用格式文本")
                if not ev.authors:
                    checks.append("缺少作者信息")
                if ev.year < 1900 or ev.year > 2026:
                    checks.append(f"年份异常: {ev.year}")
                if checks:
                    issues.append({
                        "evidence_id": ev.evidence_id,
                        "title": ev.title,
                        "issues": checks,
                    })
                else:
                    ev.is_validated = True
                    validated += 1

            elif isinstance(ev, LiteratureEvidence):
                if ev.doi and not ev.doi.startswith("10."):
                    checks.append(f"DOI 格式异常: {ev.doi}")
                if not ev.title:
                    checks.append("缺少文献标题")
                if not ev.citation_gb7714:
                    checks.append("缺少GB7714引用格式")
                if not ev.authors:
                    checks.append("缺少作者信息")
                if ev.year < 1900 or ev.year > 2026:
                    checks.append(f"年份异常: {ev.year}")
                if ev.is_mock and not ev.is_verified:
                    checks.append("mock文献未经过验证")
                if checks:
                    issues.append({
                        "evidence_id": ev.evidence_id,
                        "title": ev.title,
                        "issues": checks,
                    })
                else:
                    ev.is_verified = True
                    validated += 1

            elif isinstance(ev, DataEvidence):
                if ev.is_mock and not ev.is_real:
                    checks.append("mock数据未标记为真实数据")
                if not ev.data_description:
                    checks.append("缺少数据描述")
                if not ev.data_type:
                    checks.append("缺少数据类型")
                if checks:
                    issues.append({
                        "evidence_id": ev.evidence_id,
                        "title": ev.data_description[:50],
                        "issues": checks,
                    })
                else:
                    validated += 1

            elif isinstance(ev, GeneratedClaimEvidence):
                if ev.confidence < 0.3:
                    checks.append(f"论断置信度过低: {ev.confidence}")
                if not ev.supporting_evidence_ids:
                    checks.append("论断缺少支撑证据")
                if ev.needs_human_check:
                    checks.append("论断需要人工审核")
                if checks:
                    issues.append({
                        "evidence_id": ev.evidence_id,
                        "title": ev.claim[:50],
                        "issues": checks,
                    })
                else:
                    validated += 1

            elif isinstance(ev, UserInputEvidence):
                if not ev.standardized_answer:
                    checks.append("用户问答缺少标准化答案")
                if checks:
                    issues.append({
                        "evidence_id": ev.evidence_id,
                        "title": ev.question_text[:50],
                        "issues": checks,
                    })
                else:
                    validated += 1

        result = {
            "total": total,
            "validated": validated,
            "unvalidated": total - validated,
            "has_issues": len(issues) > 0,
            "issues": issues,
        }
        logger.info(
            f"引用校验完成: {result['validated']}/{result['total']} 通过, "
            f"{len(issues)} 条存在问题"
        )
        return result

    def generate_citation_list(self, style: str = "gb7714") -> list[str]:
        """生成格式化引用列表"""
        citations = []
        for ev in self._evidence_map.values():
            if isinstance(ev, Evidence):
                if ev.citation:
                    citations.append(ev.citation)
            elif isinstance(ev, LiteratureEvidence):
                if ev.citation_gb7714:
                    citations.append(ev.citation_gb7714)
        return citations

    def generate_section_citations(self, section_id: str, style: str = "gb7714") -> list[str]:
        """生成指定章节的引用列表"""
        evidence_list = self.get_evidence_by_section(section_id)
        citations = []
        for ev in evidence_list:
            if isinstance(ev, Evidence):
                if ev.citation:
                    citations.append(ev.citation)
            elif isinstance(ev, LiteratureEvidence):
                if ev.citation_gb7714:
                    citations.append(ev.citation_gb7714)
        return citations

    # ==================== V2 四类证据专用添加方法 ====================

    async def add_literature_evidence(self, lit: LiteratureEvidence) -> str:
        """
        添加文献证据

        硬规则:
        - is_verified 默认为 False，只有通过 DOI 验证或用户上传确认后才为 True
        - is_mock=True 的证据不标记为 is_publishable

        Returns:
            evidence_id
        """
        lit.evidence_type = EvidenceType.LITERATURE
        self.add_evidence(lit)
        logger.info(f"文献证据已添加: {lit.evidence_id} - {lit.title[:40]}")
        return lit.evidence_id

    async def add_data_evidence(self, data: DataEvidence) -> str:
        """
        添加数据证据

        硬规则:
        - is_mock=True 的证据必须标记 is_real=False

        Returns:
            evidence_id
        """
        if data.is_mock:
            data.is_real = False
        data.evidence_type = EvidenceType.DATA
        self.add_evidence(data)
        logger.info(f"数据证据已添加: {data.evidence_id} - {data.data_type}")
        return data.evidence_id

    async def add_user_input_evidence(self, ui: UserInputEvidence) -> str:
        """
        添加用户问答证据

        Returns:
            evidence_id
        """
        ui.evidence_type = EvidenceType.USER_INPUT
        self.add_evidence(ui)
        logger.info(f"用户问答证据已添加: {ui.evidence_id} - {ui.question_id}")
        return ui.evidence_id

    async def add_claim_evidence(self, claim: GeneratedClaimEvidence) -> str:
        """
        添加AI生成论断证据

        Returns:
            evidence_id
        """
        claim.evidence_type = EvidenceType.GENERATED_CLAIM
        self.add_evidence(claim)
        logger.info(
            f"论断证据已添加: {claim.evidence_id} - "
            f"confidence={claim.confidence}, "
            f"supports={len(claim.supporting_evidence_ids)}条"
        )
        return claim.evidence_id

    # ==================== V2 论断-证据链校验 ====================

    def get_claim_support(self, claim_id: str) -> list[AnyEvidence]:
        """获取某个论断的所有支撑证据"""
        claim = self._evidence_map.get(claim_id)
        if claim is None or not isinstance(claim, GeneratedClaimEvidence):
            logger.warning(f"claim_id={claim_id} 不是有效的论断证据")
            return []
        result = []
        for eid in claim.supporting_evidence_ids:
            ev = self._evidence_map.get(eid)
            if ev is not None:
                result.append(ev)
        return result

    def validate_claim_chain(self, section_id: str) -> dict:
        """
        校验某章节的所有论断是否有证据支撑

        Returns:
            {
                "section_id": str,
                "total_claims": int,
                "supported_claims": int,       # 有至少一条支撑证据的论断
                "orphan_claims": [...],         # 无证据支撑的论断
                "unverified_evidence": [...],   # 支撑证据中有未验证的
                "by_confidence": {"high": int, "medium": int, "low": int},
                "warnings": [...],
                "passed": bool,
            }
        """
        section_evidence = self.get_evidence_by_section(section_id)
        all_claims = [
            ev for ev in section_evidence
            if isinstance(ev, GeneratedClaimEvidence)
        ]

        supported = []
        orphan = []
        unverified_evidence = []
        high_conf = medium_conf = low_conf = 0
        warnings = []

        for claim in all_claims:
            if claim.confidence >= 0.7:
                high_conf += 1
            elif claim.confidence >= 0.4:
                medium_conf += 1
            else:
                low_conf += 1

            support = self.get_claim_support(claim.evidence_id)
            if not support:
                orphan.append({
                    "claim_id": claim.evidence_id,
                    "claim": claim.claim[:100],
                    "confidence": claim.confidence,
                })
                warnings.append(
                    f"论断 {claim.evidence_id} 无证据支撑: "
                    f"\"{claim.claim[:60]}...\""
                )
            else:
                supported.append(claim.evidence_id)
                for sev in support:
                    if isinstance(sev, LiteratureEvidence) and not sev.is_verified:
                        unverified_evidence.append({
                            "claim_id": claim.evidence_id,
                            "evidence_id": sev.evidence_id,
                            "title": sev.title,
                            "reason": "支撑文献未经DOI验证",
                        })
                    elif isinstance(sev, DataEvidence) and sev.is_mock:
                        unverified_evidence.append({
                            "claim_id": claim.evidence_id,
                            "evidence_id": sev.evidence_id,
                            "title": sev.data_description[:50],
                            "reason": "支撑数据为mock数据",
                        })

        if not all_claims:
            warnings.append(f"章节 {section_id} 中未找到任何AI论断，请确认是否需要添加论证")

        passed = len(orphan) == 0 and len(unverified_evidence) == 0

        result = {
            "section_id": section_id,
            "total_claims": len(all_claims),
            "supported_claims": len(supported),
            "orphan_claims": orphan,
            "unverified_evidence": unverified_evidence,
            "by_confidence": {
                "high": high_conf,
                "medium": medium_conf,
                "low": low_conf,
            },
            "warnings": warnings,
            "passed": passed,
        }
        logger.info(
            f"论断链校验 [{section_id}]: "
            f"{len(supported)}/{len(all_claims)} 有支撑, "
            f"{len(orphan)} 孤立, passed={passed}"
        )
        return result

    def get_orphan_claims(self) -> list[str]:
        """找出所有没有证据支撑的论断（全局）"""
        all_claims = self.get_evidence_by_type(EvidenceType.GENERATED_CLAIM)
        orphan = []
        for claim in all_claims:
            if isinstance(claim, GeneratedClaimEvidence):
                support = self.get_claim_support(claim.evidence_id)
                if not support:
                    orphan.append(claim.evidence_id)
        logger.info(f"全局孤立论断: {len(orphan)}/{len(all_claims)}")
        return orphan

    # ==================== V2 证据库概览与导出 ====================

    def get_evidence_summary(self) -> dict:
        """证据库概览"""
        total = len(self._evidence_map)
        by_type = {
            etype.value: len(ids) for etype, ids in self._type_index.items()
        }
        verified_count = 0
        mock_count = 0

        for ev in self._evidence_map.values():
            if isinstance(ev, LiteratureEvidence):
                if ev.is_verified:
                    verified_count += 1
                if ev.is_mock:
                    mock_count += 1
            elif isinstance(ev, DataEvidence):
                if ev.is_real:
                    verified_count += 1
                if ev.is_mock:
                    mock_count += 1
            elif isinstance(ev, Evidence):
                if ev.is_validated:
                    verified_count += 1
            elif isinstance(ev, GeneratedClaimEvidence):
                if ev.confidence >= 0.7:
                    verified_count += 1
            elif isinstance(ev, UserInputEvidence):
                verified_count += 1

        return {
            "total": total,
            "by_type": by_type,
            "verified_count": verified_count,
            "mock_count": mock_count,
        }

    def export_evidence_table(self) -> list[dict]:
        """导出文献证据表"""
        lit_evidence = self.get_evidence_by_type(EvidenceType.LITERATURE)
        rows = []
        for ev in lit_evidence:
            if isinstance(ev, LiteratureEvidence):
                rows.append({
                    "evidence_id": ev.evidence_id,
                    "title": ev.title,
                    "authors": ev.authors,
                    "year": ev.year,
                    "journal": ev.journal,
                    "doi": ev.doi,
                    "is_verified": ev.is_verified,
                    "is_mock": ev.is_mock,
                    "citation_gb7714": ev.citation_gb7714,
                })
            elif isinstance(ev, Evidence):
                rows.append({
                    "evidence_id": ev.evidence_id,
                    "title": ev.title,
                    "authors": ev.authors,
                    "year": ev.year,
                    "journal": "",
                    "doi": ev.doi or "",
                    "is_verified": ev.is_validated,
                    "is_mock": False,
                    "citation_gb7714": ev.citation,
                })
        return rows

    def block_unverified_content(self, content: str) -> bool:
        """
        检查内容是否包含未验证的引用

        规则: 扫描 content 中的所有 evidence_id 引用，
        如果引用的文献 is_verified=False 或 is_mock=True，
        则返回 True（需要拦截）。

        Returns:
            True = 含有未经证实的引用，应拦截
        """
        all_lit_ids = set()
        for eid, ev in self._evidence_map.items():
            if isinstance(ev, (LiteratureEvidence, Evidence)):
                all_lit_ids.add(eid)

        for eid in all_lit_ids:
            if eid in content:
                ev = self._evidence_map.get(eid)
                if ev is None:
                    continue
                if isinstance(ev, LiteratureEvidence):
                    if not ev.is_verified or ev.is_mock:
                        logger.warning(
                            f"block_unverified_content: 拦截到未验证引用 {eid} "
                            f"(is_verified={ev.is_verified}, is_mock={ev.is_mock})"
                        )
                        return True
                elif isinstance(ev, Evidence):
                    if not ev.is_validated:
                        logger.warning(
                            f"block_unverified_content: 拦截到未验证引用 {eid}"
                        )
                        return True
        return False

    # ==================== 统计信息 ====================

    @property
    def total_count(self) -> int:
        """证据总数"""
        return len(self._evidence_map)

    def get_statistics(self) -> dict:
        """获取证据库统计信息"""
        source_counts = {
            src: len(ids)
            for src, ids in self._source_index.items()
        }
        section_counts = {
            sec: len(ids)
            for sec, ids in self._section_index.items()
        }
        validated = sum(
            1 for ev in self._evidence_map.values()
            if (
                (isinstance(ev, Evidence) and ev.is_validated)
                or (isinstance(ev, LiteratureEvidence) and ev.is_verified)
                or (isinstance(ev, DataEvidence) and ev.is_real)
            )
        )
        return {
            "total": self.total_count,
            "validated": validated,
            "by_source": source_counts,
            "by_section": section_counts,
        }

    def clear(self) -> None:
        """清空证据库"""
        self._evidence_map.clear()
        self._section_index.clear()
        self._source_index.clear()
        self._type_index.clear()
        self._claim_support_index.clear()
        self._citation_counter.clear()
        logger.info("证据库已清空")

    # ==================== V1.1.3 持久化辅助 ====================

    def _persist_if_needed(self) -> None:
        """如果配置了仓库，自动持久化当前证据库"""
        if self._repo:
            try:
                self._repo.save(self._evidence_map)
            except Exception as e:
                logger.error(f"证据持久化失败: {e}")

    def _rebuild_indices(self, eid: str, ev: AnyEvidence) -> None:
        """从反序列化的证据重建索引"""
        etype = self._detect_evidence_type(ev)
        self._type_index[etype].append(eid)

        source = self._detect_source(ev)
        self._source_index[source].append(eid)

        for section_id in getattr(ev, "section_refs", []):
            if eid not in self._section_index[section_id]:
                self._section_index[section_id].append(eid)

        if isinstance(ev, GeneratedClaimEvidence):
            for sup_id in ev.supporting_evidence_ids:
                if eid not in self._claim_support_index[sup_id]:
                    self._claim_support_index[sup_id].append(eid)

    def _deserialize_evidence(self, data: dict) -> Optional[AnyEvidence]:
        """从字典反序列化为证据对象"""
        if not data:
            return None
        try:
            source_type = data.get("source_type", "")
            if source_type == "real_literature":
                return RealLiteratureEvidence.model_validate(data)
            elif source_type == "uploaded_reference":
                return UploadedReferenceEvidence.model_validate(data)
            elif source_type == "platform_log":
                return PlatformLogEvidence.model_validate(data)
            elif source_type == "course_evaluation":
                return CourseEvaluationEvidence.model_validate(data)
            elif source_type == "student_feedback":
                return StudentFeedbackEvidence.model_validate(data)
            elif source_type == "interview_text":
                return InterviewTextEvidence.model_validate(data)
            elif source_type == "course_material":
                return CourseMaterialEvidence.model_validate(data)
            elif source_type == "case_material":
                return CaseMaterialEvidence.model_validate(data)

            etype = data.get("evidence_type", "literature")
            if etype == "literature" or "citation_gb7714" in data:
                return LiteratureEvidence.model_validate(data)
            elif etype == "data":
                return DataEvidence.model_validate(data)
            elif etype == "user_input":
                return UserInputEvidence.model_validate(data)
            elif etype == "generated_claim":
                return GeneratedClaimEvidence.model_validate(data)
            else:
                return Evidence.model_validate(data)
        except Exception as e:
            logger.warning(f"证据反序列化失败: {e}")
            return None

    # ==================== 内部辅助方法 ====================

    @staticmethod
    def _detect_evidence_type(evidence: AnyEvidence) -> EvidenceType:
        """自动检测证据类型"""
        if isinstance(evidence, (LiteratureEvidence, RealLiteratureEvidence, UploadedReferenceEvidence)):
            return EvidenceType.LITERATURE
        if isinstance(evidence, (DataEvidence, PlatformLogEvidence, CourseEvaluationEvidence,
                                  StudentFeedbackEvidence, InterviewTextEvidence,
                                  CourseMaterialEvidence, CaseMaterialEvidence)):
            return EvidenceType.DATA
        if isinstance(evidence, UserInputEvidence):
            return EvidenceType.USER_INPUT
        if isinstance(evidence, GeneratedClaimEvidence):
            return EvidenceType.GENERATED_CLAIM
        if isinstance(evidence, Evidence):
            return EvidenceType.LITERATURE
        return EvidenceType.LITERATURE

    @staticmethod
    def _detect_source(evidence: AnyEvidence) -> str:
        """自动检测来源"""
        if hasattr(evidence, "source") and isinstance(evidence.source, EvidenceSource):
            return evidence.source.value
        if isinstance(evidence, Evidence):
            return evidence.source_type or "manual"
        return "unknown"


# 全局单例
_evidence_store: Optional[EvidenceStore] = None
_project_stores: dict[str, EvidenceStore] = {}


def get_evidence_store() -> EvidenceStore:
    """获取证据库单例"""
    global _evidence_store
    if _evidence_store is None:
        _evidence_store = EvidenceStore()
    return _evidence_store


def get_evidence_store_for_project(project_id: str) -> EvidenceStore:
    """获取项目级别的持久化证据库（V1.1.3新增）"""
    global _project_stores
    if project_id not in _project_stores:
        from repositories.evidence_repo import EvidenceRepository
        repo = EvidenceRepository(project_id)
        _project_stores[project_id] = EvidenceStore(
            project_id=project_id, evidence_repo=repo
        )
    return _project_stores[project_id]


def reset_evidence_store() -> None:
    """重置证据库（测试用）"""
    global _evidence_store, _project_stores
    _evidence_store = None
    _project_stores = {}