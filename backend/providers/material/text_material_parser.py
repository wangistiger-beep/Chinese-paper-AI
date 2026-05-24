"""
文本材料解析器

解析用户上传的 TXT/Markdown 文件：
- 课程材料 → CourseMaterialEvidence
- 案例材料 → CaseMaterialEvidence
- 访谈文本 → InterviewTextEvidence
- 学生反馈文本 → StudentFeedbackEvidence
"""
import logging
import os
from typing import Optional

from core.models import (
    CourseMaterialEvidence,
    CaseMaterialEvidence,
    InterviewTextEvidence,
    StudentFeedbackEvidence,
)

logger = logging.getLogger(__name__)

MATERIAL_TYPE_MAP = {
    "course_material": CourseMaterialEvidence,
    "case_material": CaseMaterialEvidence,
    "interview_text": InterviewTextEvidence,
    "student_feedback": StudentFeedbackEvidence,
}


class TextMaterialParser:
    """文本材料解析器"""

    def parse(
        self, content: bytes | str, filepath: str = "",
        material_type: str = "course_material",
        project_id: str = "",
    ) -> CourseMaterialEvidence | CaseMaterialEvidence | InterviewTextEvidence | StudentFeedbackEvidence:
        """
        解析文本材料

        Args:
            content: 文件内容（bytes 或 str）
            filepath: 原始文件路径（用于提取文件名）
            material_type: course_material | case_material | interview_text | student_feedback
            project_id: 项目ID

        Returns:
            对应类型的 Evidence
        """
        if isinstance(content, bytes):
            text = content.decode("utf-8")
        else:
            text = content

        filename = os.path.basename(filepath) if filepath else ""
        word_count = len(text)

        evidence_cls = MATERIAL_TYPE_MAP.get(material_type, CourseMaterialEvidence)

        kwargs = {
            "project_id": project_id,
            "source_file": filename,
            "text_content": text,
            "data_description": self._summarize(text, material_type),
            "data_type": material_type,
            "is_real": True,
            "is_mock": False,
            "verification_status": "uploaded",
            "parser_name": "text_material_parser",
            "metadata": {
                "word_count": word_count,
                "filename": filename,
                "material_type": material_type,
            },
            "usable_for_claim_types": self._infer_claim_types(material_type),
        }

        if material_type == "interview_text":
            participant_count = self._estimate_participants(text)
            kwargs["participant_count"] = participant_count
        elif material_type == "case_material":
            case_name = self._extract_case_name(text, filename)
            kwargs["case_name"] = case_name
        elif material_type == "course_material":
            kwargs["material_type"] = self._infer_course_material_type(text, filename)

        logger.info(f"文本材料解析完成: {material_type}, {word_count} 字, file={filename}")
        return evidence_cls(**kwargs)

    def _summarize(self, text: str, material_type: str) -> str:
        labels = {
            "course_material": "课程材料",
            "case_material": "案例材料",
            "interview_text": "访谈文本",
            "student_feedback": "学生反馈",
        }
        label = labels.get(material_type, "文本材料")
        preview = text[:100].replace("\n", " ").strip()
        return f"{label}: {preview}..."

    def _infer_claim_types(self, material_type: str) -> list[str]:
        claim_map = {
            "course_material": ["course_design", "teaching_method", "curriculum_structure"],
            "case_material": ["case_description", "platform_feature", "case_outcome"],
            "interview_text": ["qualitative_finding", "participant_perspective"],
            "student_feedback": ["satisfaction_feedback", "learning_experience"],
        }
        return claim_map.get(material_type, ["textual_description"])

    def _estimate_participants(self, text: str) -> int:
        lines = [l for l in text.split("\n") if l.strip()]
        markers = ["受访者", "访谈对象", "编号:", "Q:", "问:", "答:", "A:"]
        count = 0
        for line in lines:
            if any(m in line for m in markers):
                count += 1
        return max(1, count // 5)

    def _extract_case_name(self, text: str, filename: str) -> str:
        first_line = text.split("\n")[0].strip()
        if len(first_line) > 3 and len(first_line) < 60:
            return first_line
        return filename.replace(".md", "").replace(".txt", "").replace("_", " ")

    def _infer_course_material_type(self, text: str, filename: str) -> str:
        lower_text = text[:500].lower()
        if "教学大纲" in lower_text or "syllabus" in lower_text:
            return "syllabus"
        if "教案" in lower_text or "lesson_plan" in lower_text:
            return "lesson_plan"
        if "课件" in lower_text or "ppt" in lower_text:
            return "courseware"
        if "教学反思" in lower_text:
            return "teaching_reflection"
        return "course_material"