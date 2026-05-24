"""
Word导出技能

将论文导出为 .docx 格式文件。
使用 python-docx 生成：标题、摘要、正文（含章节标题编号）、参考文献。

execute(context) -> {file_path: str, format: "docx"}
"""

import logging
import os
import re
from typing import Any

logger = logging.getLogger(__name__)


async def execute(context: dict) -> dict:
    """
    执行Word导出技能

    Args:
        context: {
            "mock_mode": bool,              # 是否启用模拟模式
            "full_text": str,               # 论文全文（Markdown格式）
            "outline": dict | None,          # 大纲（用于提取标题信息）
            "formatted_references": str,     # 格式化后的参考文献
            "output_path": str | None,      # 输出路径，默认 temp/{project_id}/paper.docx
            "project_id": str,              # 项目ID
        }

    Returns:
        {
            "file_path": str,               # 导出的文件绝对路径
            "format": "docx",               # 导出格式
            "file_size_kb": float,          # 文件大小(KB)
            "page_estimate": int,           # 预估页数
            "word_count": int,              # 正文字数
            "export_status": str,           # 导出状态
        }
    """
    mock_mode = context.get("mock_mode", False)
    full_text = context.get("full_text", "")
    outline_dict = context.get("outline", None)
    formatted_references = context.get("formatted_references", "")
    output_path = context.get("output_path", None)
    project_id = context.get("project_id", "unknown")

    if not full_text.strip():
        logger.warning("待导出文本为空")
        return {
            "file_path": "",
            "format": "docx",
            "file_size_kb": 0.0,
            "page_estimate": 0,
            "word_count": 0,
            "export_status": "skipped_empty_content",
        }

    if output_path is None:
        from core.config import get_config
        config = get_config()
        output_dir = os.path.join(config.temp_dir, project_id)
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, f"{project_id}_paper.docx")

    try:
        file_path = _export_docx(full_text, outline_dict, formatted_references, output_path)
        file_size_kb = round(os.path.getsize(file_path) / 1024, 2) if os.path.exists(file_path) else 0
    except Exception as e:
        logger.error(f"Word导出失败: {e}")
        return {
            "file_path": "",
            "format": "docx",
            "file_size_kb": 0.0,
            "page_estimate": 0,
            "word_count": 0,
            "export_status": f"export_failed: {str(e)[:100]}",
        }

    word_count = _count_markdown_words(full_text)
    page_estimate = max(1, word_count // 800)

    logger.info(f"Word导出完成: {file_path} ({file_size_kb}KB, ~{page_estimate}页, {word_count}字)")

    return {
        "file_path": file_path,
        "format": "docx",
        "file_size_kb": file_size_kb,
        "page_estimate": page_estimate,
        "word_count": word_count,
        "export_status": "exported",
    }


def _export_docx(
    full_text: str,
    outline_dict: dict | None,
    references: str,
    output_path: str,
) -> str:
    """执行实际的docx导出"""
    from docx import Document
    from docx.shared import Pt, Inches, Cm
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn

    doc = Document()

    style = doc.styles["Normal"]
    font = style.font
    font.name = "宋体"
    font.size = Pt(12)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(3.17)
    section.right_margin = Cm(3.17)

    title_text = outline_dict.get("title", "未命名论文") if outline_dict else "未命名论文"
    title_para = doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_para.add_run(title_text)
    title_run.font.size = Pt(16)
    title_run.font.bold = True
    title_run.font.name = "黑体"
    title_run.element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")

    lines = full_text.split("\n")
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        if stripped == "---":
            continue

        if stripped.startswith("# ") and stripped[2:].strip() == title_text:
            continue

        if stripped.startswith("**") and "**" in stripped[2:]:
            meta_para = doc.add_paragraph()
            meta_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            meta_run = meta_para.add_run(stripped.strip("*"))
            meta_run.font.size = Pt(10)
            continue

        if stripped.startswith("## ") or stripped.startswith("# "):
            heading_text = re.sub(r'^#+\s*', '', stripped)
            heading = doc.add_heading(heading_text, level=2)
            for run in heading.runs:
                run.font.name = "黑体"
                run.element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
                run.font.size = Pt(14)
            continue

        if stripped.startswith("### "):
            heading_text = re.sub(r'^###\s*', '', stripped)
            heading = doc.add_heading(heading_text, level=3)
            for run in heading.runs:
                run.font.name = "黑体"
                run.element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
                run.font.size = Pt(12)
            continue

        para = doc.add_paragraph()
        run = para.add_run(stripped)
        run.font.name = "宋体"
        run.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
        run.font.size = Pt(12)

        para.paragraph_format.first_line_indent = Pt(24)
        para.paragraph_format.line_spacing = 1.5

    if references.strip():
        doc.add_page_break()

        ref_heading = doc.add_heading("参考文献", level=1)
        for run in ref_heading.runs:
            run.font.name = "黑体"
            run.element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
            run.font.size = Pt(16)

        for ref_line in references.split("\n"):
            ref_line = ref_line.strip()
            if ref_line:
                ref_para = doc.add_paragraph()
                ref_run = ref_para.add_run(ref_line)
                ref_run.font.name = "宋体"
                ref_run.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
                ref_run.font.size = Pt(10.5)
                ref_para.paragraph_format.line_spacing = 1.25

    doc.save(output_path)
    return output_path


def _count_markdown_words(text: str) -> int:
    """统计Markdown文本的中文字数"""
    text = re.sub(r'#{1,6}\s*', '', text)
    text = re.sub(r'\*\*', '', text)
    text = re.sub(r'\[.*?\]\(.*?\)', '', text)
    text = re.sub(r'---', '', text)
    chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
    return len(chinese_chars)