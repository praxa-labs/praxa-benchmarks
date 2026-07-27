#!/usr/bin/env python3
"""Apply publication typography and metadata to Pandoc's DOCX output."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


NAVY = RGBColor(0x17, 0x32, 0x4D)
BLUE = RGBColor(0x2F, 0x6B, 0x8A)
TEAL = RGBColor(0x2A, 0x7F, 0x73)
GRAY = RGBColor(0x65, 0x71, 0x7C)


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = qn(f"w:{edge}")
        element = borders.find(tag)
        if element is None:
            element = OxmlElement(f"w:{edge}")
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:color"), "B7C0C8")


def mark_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    header = tr_pr.find(qn("w:tblHeader"))
    if header is None:
        header = OxmlElement("w:tblHeader")
        tr_pr.append(header)
    header.set(qn("w:val"), "true")


def normalize_table_headers(document: Document) -> None:
    for table in document.tables:
        if len(table.rows) >= 2:
            first = tuple(cell.text.strip() for cell in table.rows[0].cells)
            second = tuple(cell.text.strip() for cell in table.rows[1].cells)
            if any(first) and first == second:
                table._tbl.remove(table.rows[1]._tr)
        if table.rows:
            mark_repeat_table_header(table.rows[0])


def add_page_field(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instruction, end])


def ensure_style(document: Document, name: str, kind: WD_STYLE_TYPE):
    try:
        return document.styles[name]
    except KeyError:
        return document.styles.add_style(name, kind)


def configure_styles(document: Document) -> None:
    normal = document.styles["Normal"]
    normal.font.name = "Aptos"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = NAVY
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.08
    normal.paragraph_format.widow_control = True

    for style_name in ("Body Text", "First Paragraph"):
        style = ensure_style(document, style_name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = normal
        style.font.name = "Aptos"
        style.font.size = Pt(10.5)

    title = document.styles["Title"]
    title.font.name = "Aptos Display"
    title.font.size = Pt(22)
    title.font.bold = True
    title.font.color.rgb = NAVY
    title.paragraph_format.space_after = Pt(10)

    subtitle = document.styles["Subtitle"]
    subtitle.font.name = "Aptos"
    subtitle.font.size = Pt(12)
    subtitle.font.color.rgb = GRAY

    specs = {
        "Heading 1": (16, NAVY, 14, 6),
        "Heading 2": (13, TEAL, 11, 4),
        "Heading 3": (11.5, BLUE, 9, 3),
    }
    for name, (size, color, before, after) in specs.items():
        style = document.styles[name]
        style.font.name = "Aptos Display"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = color
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    caption = document.styles["Caption"]
    caption.font.name = "Aptos"
    caption.font.size = Pt(9)
    caption.font.italic = True
    caption.font.color.rgb = GRAY
    caption.paragraph_format.space_before = Pt(4)
    caption.paragraph_format.space_after = Pt(8)

    code = ensure_style(document, "Source Code", WD_STYLE_TYPE.PARAGRAPH)
    code.font.name = "Menlo"
    code.font.size = Pt(8.5)
    code.font.color.rgb = NAVY


def configure_sections(document: Document) -> None:
    for section in document.sections:
        section.top_margin = Inches(0.72)
        section.bottom_margin = Inches(0.68)
        section.left_margin = Inches(0.78)
        section.right_margin = Inches(0.78)
        section.header_distance = Inches(0.3)
        section.footer_distance = Inches(0.3)

        header = section.header
        hp = header.paragraphs[0]
        hp.text = "PRAXA LABS  •  PREPRINT  •  JULY 22, 2026  •  REVISED JULY 23, 2026"
        hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in hp.runs:
            run.font.name = "Aptos"
            run.font.size = Pt(8)
            run.font.bold = True
            run.font.color.rgb = GRAY

        footer = section.footer
        fp = footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        prefix = fp.add_run("From Proposal to Verified Effect  •  ")
        prefix.font.name = "Aptos"
        prefix.font.size = Pt(8)
        prefix.font.color.rgb = GRAY
        add_page_field(fp)


def configure_tables(document: Document) -> None:
    for table in document.tables:
        set_table_borders(table)
        table.autofit = True
        if table.rows:
            for cell in table.rows[0].cells:
                set_cell_shading(cell, "17324D")
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                        run.font.size = Pt(8.5)
        for row in table.rows:
            row.height_rule = WD_ROW_HEIGHT_RULE.AUTO
            tr_pr = row._tr.get_or_add_trPr()
            cant_split = OxmlElement("w:cantSplit")
            tr_pr.append(cant_split)
            for cell in row.cells:
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.space_after = Pt(2)
                    for run in paragraph.runs:
                        run.font.size = Pt(8.5)


def constrain_images(document: Document) -> None:
    max_width = Inches(6.85)
    for shape in document.inline_shapes:
        if shape.width > max_width:
            ratio = max_width / shape.width
            shape.width = max_width
            shape.height = int(shape.height * ratio)


def normalize_paragraphs(document: Document) -> None:
    for paragraph in document.paragraphs:
        paragraph.paragraph_format.widow_control = True
        text = paragraph.text.strip()
        if text.startswith("Keywords:"):
            paragraph.paragraph_format.space_before = Pt(8)
            paragraph.paragraph_format.space_after = Pt(10)
        if text in {"PASS", "HOLD", "NOT TESTED"}:
            paragraph.paragraph_format.keep_with_next = True


def finish(path: Path) -> None:
    document = Document(path)
    publication_timestamp = datetime(2026, 7, 23, 12, 0, 0, tzinfo=timezone.utc)
    document.core_properties.title = (
        "From Proposal to Verified Effect: Praxa, an Evidence-Bound Harness for Governed AI Agent Execution"
    )
    document.core_properties.author = "Stefan G. Creadore"
    document.core_properties.subject = "AI agent execution governance, engineering validation, and benchmark methodology"
    document.core_properties.keywords = (
        "AI agents, agent harness, authorization, external-effect verification, reconciliation, benchmark evaluation"
    )
    document.core_properties.comments = (
        "Independent Researcher preprint dated July 22, 2026; revised July 27, 2026"
    )
    document.core_properties.created = publication_timestamp
    document.core_properties.modified = publication_timestamp

    configure_styles(document)
    configure_sections(document)
    normalize_table_headers(document)
    configure_tables(document)
    constrain_images(document)
    normalize_paragraphs(document)
    document.save(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("docx", type=Path)
    args = parser.parse_args()
    finish(args.docx.resolve())


if __name__ == "__main__":
    main()
