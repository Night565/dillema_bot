#!/usr/bin/env python3
"""Build the bilingual DOCX scenario script from scenario.json and translations."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from neuralink_bot.scenario import Node, Scenario, load_scenario  # noqa: E402

SCENARIO_PATH = ROOT / "scenario.json"
TRANSLATIONS_PATH = ROOT / "docs" / "scenario_translations.json"
OUTPUT_PATH = ROOT / "Neuralink_The_Unverified_Update_Bilingual_Scenario.docx"

# ---------------------------------------------------------------------------
# Design tokens
# ---------------------------------------------------------------------------

NAVY = RGBColor(0x0B, 0x25, 0x45)
BLUE = RGBColor(0x1F, 0x4E, 0x79)
ACCENT = RGBColor(0x2F, 0x6F, 0xC4)
TEXT = RGBColor(0x22, 0x28, 0x33)
MUTED = RGBColor(0x5A, 0x65, 0x77)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREEN = RGBColor(0x1E, 0x7B, 0x45)
RED = RGBColor(0xA3, 0x1D, 0x1D)
AMBER = RGBColor(0x9A, 0x5B, 0x00)

NAVY_HEX = "0B2545"
BLUE_HEX = "1F4E79"
PALE_HEX = "F5F8FC"
LIGHT_HEX = "DCE6F2"
BORDER_HEX = "C9D3E0"

CONTENT_WIDTH = 17.0
TOTAL_SCENES = 15
TOTAL_ENDINGS = 8

KIND_LABELS = {
    "decision": ("DECISION", "РЕШЕНИЕ"),
    "outcome": ("OUTCOME", "ИСХОД"),
    "ending": ("ENDING", "КОНЦОВКА"),
}

ASSESSMENT_EN = {
    "violated": "Violated",
    "respected": "Respected",
    "respected_in_response_to_incident": "Respected in response to incident",
    "respected_in_follow_up": "Respected in follow-up",
    "respected_in_remediation": "Respected in remediation",
    "partially_respected_pending_fixes": "Partially respected (pending fixes)",
    "respected_with_continuous_reassessment": "Respected with continuous reassessment",
    "respected_if_safeguards_are_effective": "Respected if safeguards are effective",
    "respected_if_controls_work": "Respected if controls work",
}


# ---------------------------------------------------------------------------
# Low-level DOCX helpers
# ---------------------------------------------------------------------------


def shade_cell(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_margins(cell, top: float = 0.12, bottom: float = 0.12) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side, value in (("top", top), ("bottom", bottom), ("left", 0.16), ("right", 0.16)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(int(value * 567)))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def set_table_borders(table, color: str = BORDER_HEX, size: int = 4) -> None:
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), str(size))
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)
        borders.append(element)
    tbl_pr.append(borders)


def set_table_layout(table) -> None:
    tbl_pr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl_pr.append(layout)


def set_col_widths(table, widths: list[float]) -> None:
    total_twips = int(sum(widths) * 567)
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(old)
    tbl_w = OxmlElement("w:tblW")
    tbl_w.set(qn("w:w"), str(total_twips))
    tbl_w.set(qn("w:type"), "dxa")
    tbl_pr.append(tbl_w)
    for row in table.rows:
        for index, width in enumerate(widths):
            row.cells[index].width = Cm(width)


def repeat_header(table) -> None:
    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def prevent_row_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    cant_split.set(qn("w:val"), "true")
    tr_pr.append(cant_split)


def add_bottom_border(paragraph, color: str = BORDER_HEX, size: int = 6) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def add_char_spacing(run, twentieths: int) -> None:
    r_pr = run._r.get_or_add_rPr()
    spacing = OxmlElement("w:spacing")
    spacing.set(qn("w:val"), str(twentieths))
    r_pr.append(spacing)


def add_page_field(paragraph, size: float = 8) -> None:
    run = paragraph.add_run()
    run.font.size = Pt(size)
    run.font.color.rgb = MUTED
    run.font.name = "Calibri"
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for element in (begin, instr, separate, text, end):
        run._r.append(element)


def add_hyperlink(paragraph, url: str, text: str) -> None:
    relationship_id = paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relationship_id)
    run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts")
    fonts.set(qn("w:ascii"), "Calibri")
    fonts.set(qn("w:hAnsi"), "Calibri")
    r_pr.append(fonts)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), BLUE_HEX)
    r_pr.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    r_pr.append(underline)
    size = OxmlElement("w:sz")
    size.set(qn("w:val"), "19")
    r_pr.append(size)
    run.append(r_pr)
    text_element = OxmlElement("w:t")
    text_element.text = text
    run.append(text_element)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def add_text(
    paragraph,
    text: str,
    *,
    size: float = 10,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = TEXT,
    font: str = "Calibri",
) -> None:
    run = paragraph.add_run(text)
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color


# ---------------------------------------------------------------------------
# Table and block helpers
# ---------------------------------------------------------------------------


def add_table(doc, headers: list[str], widths: list[float]):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_layout(table)
    set_table_borders(table)
    repeat_header(table)

    header_row = table.rows[0]
    for cell, label in zip(header_row.cells, headers, strict=False):
        shade_cell(cell, NAVY_HEX)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        paragraph = cell.paragraphs[0]
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        add_text(paragraph, label, size=8.5, bold=True, color=WHITE)
    set_col_widths(table, widths)
    return table


def cell_line(cell, text: str, **kwargs):
    if not cell.paragraphs[0].text and not cell.paragraphs[0].runs:
        paragraph = cell.paragraphs[0]
    else:
        paragraph = cell.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(1)
    paragraph.paragraph_format.line_spacing = 1.12
    add_text(paragraph, text, **kwargs)
    return paragraph


def fill_pair_cell(cell, text: str, *, size: float = 10) -> None:
    paragraph = cell_line(cell, text, size=size)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT


def add_pair_table(
    doc,
    rows: list[tuple[str, str]],
    *,
    widths: tuple[float, float] = (8.5, 8.5),
    header: tuple[str, str] = ("English", "Русский"),
):
    table = add_table(doc, list(header), list(widths))
    for index, (en, ru) in enumerate(rows):
        row = table.add_row()
        prevent_row_split(row)
        if index % 2:
            for cell in row.cells:
                shade_cell(cell, PALE_HEX)
        for cell in row.cells:
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        fill_pair_cell(row.cells[0], en)
        fill_pair_cell(row.cells[1], ru)
    set_col_widths(table, list(widths))
    add_spacer(doc, 4)
    return table


def add_spacer(doc, points: float = 4) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = Pt(points)


def add_note(doc, en: str, ru: str | None = None) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(2)
    add_text(paragraph, en, size=8.5, italic=True, color=MUTED)
    if ru:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(6)
        add_text(paragraph, ru, size=8.5, italic=True, color=MUTED)


def add_h1(doc, text: str, *, page_break: bool = True):
    paragraph = doc.add_paragraph(style="Heading 1")
    if page_break:
        paragraph.paragraph_format.page_break_before = True
    if " / " in text:
        english, russian = text.split(" / ", 1)
        add_text(paragraph, english, size=20, bold=True, color=NAVY, font="Georgia")
        add_text(paragraph, " / ", size=18, color=MUTED, font="Georgia")
        add_text(paragraph, russian, size=18, bold=True, color=BLUE, font="Georgia")
    else:
        add_text(paragraph, text, size=20, bold=True, color=NAVY, font="Georgia")
    return paragraph


def add_h2(doc, text: str):
    paragraph = doc.add_paragraph(style="Heading 2")
    if " / " in text:
        english, russian = text.split(" / ", 1)
        add_text(paragraph, english, size=13.5, bold=True, color=NAVY, font="Georgia")
        add_text(paragraph, " / ", size=12, color=MUTED, font="Georgia")
        add_text(paragraph, russian, size=12.5, bold=True, color=BLUE, font="Georgia")
    else:
        add_text(paragraph, text, size=13.5, bold=True, color=NAVY, font="Georgia")
    return paragraph


def add_meta(doc, node: Node) -> None:
    next_ids = [choice.next_id for choice in node.choices] + [
        outcome.next_id for outcome in node.outcomes
    ]
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(8)
    add_text(paragraph, "node ", size=7.5, bold=True, color=MUTED)
    add_text(paragraph, node.id, size=7.5, color=BLUE, font="Courier New")
    add_text(paragraph, "  ·  type ", size=7.5, bold=True, color=MUTED)
    add_text(paragraph, node.type, size=7.5, color=TEXT, font="Courier New")
    if next_ids:
        add_text(paragraph, "  ·  next ", size=7.5, bold=True, color=MUTED)
        add_text(paragraph, ", ".join(next_ids), size=7.5, color=BLUE, font="Courier New")
    else:
        add_text(paragraph, "  ·  terminal", size=7.5, bold=True, color=MUTED)


def add_path(doc, en_path: str, ru_path: str) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    add_text(paragraph, "Path / Путь: ", size=8, bold=True, color=MUTED)
    add_text(paragraph, en_path, size=8.5, color=TEXT)

    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(10)
    add_text(paragraph, ru_path, size=8.5, italic=True, color=MUTED)


def assessment_color(value: str) -> RGBColor:
    if value == "violated":
        return RED
    if value.startswith("partially_") or value.startswith("respected_if"):
        return AMBER
    return GREEN


def add_choices_table(doc, node: Node, tr: dict) -> None:
    table = add_table(
        doc,
        ["#", "Choice (English)", "Вариант (русский)", "Next / Далее"],
        [0.8, 5.8, 5.8, 4.6],
    )
    for index, choice in enumerate(node.choices, start=1):
        row = table.add_row()
        prevent_row_split(row)
        if index % 2 == 0:
            for cell in row.cells:
                shade_cell(cell, PALE_HEX)
        for cell in row.cells:
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP

        number = row.cells[0].paragraphs[0]
        number.alignment = WD_ALIGN_PARAGRAPH.CENTER
        number.paragraph_format.space_after = Pt(0)
        add_text(number, str(index), size=9, bold=True, color=ACCENT)

        cell_line(row.cells[1], choice.text, size=9.5)
        cell_line(
            row.cells[1],
            f"id: {choice.id}",
            size=7,
            color=MUTED,
            font="Courier New",
        )
        cell_line(row.cells[2], tr["choices_ru"][node.id][choice.id], size=9.5)
        cell_line(
            row.cells[3],
            choice.next_id,
            size=6.0,
            color=BLUE,
            font="Courier New",
        )
    set_col_widths(table, [0.8, 5.8, 5.8, 4.6])
    add_spacer(doc, 4)


def add_outcomes_table(doc, node: Node, tr: dict) -> None:
    table = add_table(
        doc,
        ["Condition (English)", "Условие (русский)", "Next / Далее"],
        [7.0, 7.0, 3.0],
    )
    for index, outcome in enumerate(node.outcomes):
        row = table.add_row()
        prevent_row_split(row)
        if index % 2 == 1:
            for cell in row.cells:
                shade_cell(cell, PALE_HEX)
        for cell in row.cells:
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        cell_line(row.cells[0], outcome.condition, size=9.5)
        cell_line(row.cells[1], tr["outcomes_ru"][node.id][index], size=9.5)
        cell_line(
            row.cells[2],
            outcome.next_id,
            size=7,
            color=BLUE,
            font="Courier New",
        )
    set_col_widths(table, [7.0, 7.0, 3.0])
    add_note(
        doc,
        "This fork is not a player choice: the scenario selects one branch, "
        "and no probability is specified.",
        "Эта развилка не является выбором игрока: сценарий выбирает одну ветку, "
        "вероятность не задана.",
    )


def add_analysis(doc, node: Node, scenario: Scenario, tr: dict) -> None:
    add_h2(doc, "ACM Code of Ethics analysis / Анализ Кодекса этики ACM")
    table = add_table(
        doc,
        ["Principle / Принцип", "Application (English)", "Применение (русский)"],
        [4.6, 6.2, 6.2],
    )
    for index, evaluation in enumerate(node.evaluations):
        principle = scenario.principle(evaluation.principle_id)
        translation = tr["principles"][evaluation.principle_id]
        row = table.add_row()
        prevent_row_split(row)
        if index % 2 == 1:
            for cell in row.cells:
                shade_cell(cell, PALE_HEX)
        for cell in row.cells:
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP

        cell_line(
            row.cells[0],
            f"{principle.id} · {principle.official_title.rstrip('.')}",
            size=9,
            bold=True,
            color=NAVY,
        )
        cell_line(row.cells[0], translation["title_ru"], size=8.5, color=BLUE)
        cell_line(
            row.cells[0],
            f"{ASSESSMENT_EN[evaluation.assessment]} / "
            f"{tr['assessments_ru'][evaluation.assessment]}",
            size=8,
            bold=True,
            color=assessment_color(evaluation.assessment),
        )
        cell_line(row.cells[0], principle.section, size=7.2, color=MUTED)
        cell_line(row.cells[0], translation["section_ru"], size=7.2, color=MUTED)

        cell_line(row.cells[1], evaluation.application, size=9.2)
        cell_line(
            row.cells[2],
            tr["evaluations_ru"][node.id][evaluation.principle_id],
            size=9.2,
        )
    set_col_widths(table, [4.6, 6.2, 6.2])


# ---------------------------------------------------------------------------
# Document sections
# ---------------------------------------------------------------------------


def setup_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    section.header_distance = Cm(1.0)
    section.footer_distance = Cm(1.0)
    section.different_first_page_header_footer = True

    styles = doc.styles
    for style_name in ("Header", "Footer"):
        style = styles[style_name]
        style.paragraph_format.tab_stops.clear_all()

    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = TEXT
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.12

    heading1 = styles["Heading 1"]
    heading1.font.name = "Georgia"
    heading1.font.size = Pt(20)
    heading1.font.bold = True
    heading1.font.color.rgb = NAVY
    heading1.paragraph_format.space_before = Pt(0)
    heading1.paragraph_format.space_after = Pt(4)
    heading1.paragraph_format.keep_with_next = True

    heading2 = styles["Heading 2"]
    heading2.font.name = "Georgia"
    heading2.font.size = Pt(13.5)
    heading2.font.bold = True
    heading2.font.color.rgb = BLUE
    heading2.paragraph_format.space_before = Pt(12)
    heading2.paragraph_format.space_after = Pt(5)
    heading2.paragraph_format.keep_with_next = True

    heading3 = styles["Heading 3"]
    heading3.font.name = "Calibri"
    heading3.font.size = Pt(11)
    heading3.font.bold = True
    heading3.font.color.rgb = NAVY
    heading3.paragraph_format.space_before = Pt(8)
    heading3.paragraph_format.space_after = Pt(3)
    heading3.paragraph_format.keep_with_next = True

    setup_header_footer(section)

    core = doc.core_properties
    core.title = "Neuralink: The Unverified Update — Bilingual Scenario"
    core.subject = "English original with Russian translation"
    core.author = "Fictional educational dilemma"
    core.keywords = "ACM Code of Ethics, scenario, dilemma, bilingual, English, Russian"
    core.comments = (
        "Fictional educational dilemma. It does not describe an actual Neuralink "
        "incident, real participant, or verified product defect."
    )


def setup_header_footer(section) -> None:
    header = section.header
    paragraph = header.paragraphs[0]
    paragraph.paragraph_format.tab_stops.clear_all()
    paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(CONTENT_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    paragraph.paragraph_format.space_after = Pt(2)
    add_text(paragraph, "Neuralink: The Unverified Update", size=8, color=MUTED)
    add_text(paragraph, "\t", size=8)
    add_text(
        paragraph,
        "Bilingual scenario · Двуязычный сценарий",
        size=8,
        color=MUTED,
    )
    add_bottom_border(paragraph, color="D6DEEA", size=4)

    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.paragraph_format.tab_stops.clear_all()
    paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(CONTENT_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    add_bottom_border(paragraph, color="D6DEEA", size=4)
    add_text(
        paragraph,
        "Fictional educational dilemma · Вымышленная образовательная дилемма",
        size=8,
        color=MUTED,
    )
    add_text(paragraph, "\t", size=8)
    add_text(paragraph, "Page / Стр. ", size=8, color=MUTED)
    add_page_field(paragraph, size=8)


def build_cover(doc: Document, scenario: Scenario, tr: dict) -> None:
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(0)

    kicker = doc.add_paragraph()
    kicker.paragraph_format.space_before = Pt(34)
    kicker.paragraph_format.space_after = Pt(20)
    run = kicker.add_run("FICTIONAL EDUCATIONAL DILEMMA  ·  ВЫМЫШЛЕННАЯ ОБРАЗОВАТЕЛЬНАЯ ДИЛЕММА")
    run.font.name = "Calibri"
    run.font.size = Pt(8.5)
    run.font.bold = True
    run.font.color.rgb = ACCENT
    add_char_spacing(run, 22)

    title = doc.add_paragraph()
    title.paragraph_format.space_before = Pt(0)
    title.paragraph_format.space_after = Pt(0)
    add_text(title, "Neuralink", size=44, bold=True, color=NAVY, font="Georgia")

    subtitle = doc.add_paragraph()
    subtitle.paragraph_format.space_before = Pt(0)
    subtitle.paragraph_format.space_after = Pt(0)
    add_text(
        subtitle,
        "The Unverified Update",
        size=25,
        bold=False,
        italic=True,
        color=BLUE,
        font="Georgia",
    )

    russian_title = doc.add_paragraph()
    russian_title.paragraph_format.space_before = Pt(0)
    russian_title.paragraph_format.space_after = Pt(16)
    add_text(
        russian_title,
        "Непроверенное обновление",
        size=18,
        italic=False,
        color=MUTED,
        font="Georgia",
    )

    rule = doc.add_paragraph()
    rule.paragraph_format.space_before = Pt(0)
    rule.paragraph_format.space_after = Pt(18)
    add_bottom_border(rule, color="2F6FC4", size=18)

    notice = doc.add_table(rows=1, cols=1)
    notice.alignment = WD_TABLE_ALIGNMENT.CENTER
    notice.autofit = False
    set_table_borders(notice, color="E1E8F2", size=4)
    cell = notice.rows[0].cells[0]
    shade_cell(cell, "EEF3FB")
    set_cell_margins(cell, top=0.32, bottom=0.32)
    set_col_widths(notice, [CONTENT_WIDTH])

    label = cell.paragraphs[0]
    label.paragraph_format.space_after = Pt(4)
    add_text(
        label,
        "FICTION NOTICE  ·  ВЫМЫШЛЕННЫЙ СЦЕНАРИЙ",
        size=8,
        bold=True,
        color=ACCENT,
    )
    cell_line(
        cell,
        scenario.fiction_notice,
        size=9.3,
        color=TEXT,
    )
    cell_line(
        cell,
        tr["meta"]["fiction_notice_ru"],
        size=9.3,
        color=TEXT,
    )
    add_spacer(doc, 14)

    edition = doc.add_paragraph()
    edition.paragraph_format.space_before = Pt(6)
    edition.paragraph_format.space_after = Pt(0)
    add_text(
        edition,
        "Bilingual scenario script  ·  Двуязычный сценарий",
        size=12,
        bold=True,
        color=NAVY,
    )

    stats = doc.add_paragraph()
    stats.paragraph_format.space_before = Pt(4)
    stats.paragraph_format.space_after = Pt(0)
    add_text(
        stats,
        "15 scenes  ·  8 endings  ·  9 ACM principles",
        size=9,
        color=MUTED,
    )

    stats_ru = doc.add_paragraph()
    stats_ru.paragraph_format.space_before = Pt(0)
    stats_ru.paragraph_format.space_after = Pt(24)
    add_text(
        stats_ru,
        "15 сцен  ·  8 концовок  ·  9 принципов ACM",
        size=9,
        color=MUTED,
    )

    note = doc.add_paragraph()
    note.paragraph_format.space_before = Pt(0)
    note.paragraph_format.space_after = Pt(0)
    add_text(
        note,
        tr["meta"]["translation_note_en"],
        size=8,
        italic=True,
        color=MUTED,
    )
    note_ru = doc.add_paragraph()
    note_ru.paragraph_format.space_before = Pt(0)
    note_ru.paragraph_format.space_after = Pt(0)
    add_text(
        note_ru,
        tr["meta"]["translation_note_ru"],
        size=8,
        italic=True,
        color=MUTED,
    )


def build_contents(doc: Document, scenario: Scenario, tr: dict) -> None:
    add_h1(doc, "Contents / Содержание")
    intro = doc.add_paragraph()
    intro.paragraph_format.space_after = Pt(8)
    add_text(
        intro,
        "Scene numbers are used for navigation. Each scene is presented in English and Russian.",
        size=9,
        italic=True,
        color=MUTED,
    )
    intro_ru = doc.add_paragraph()
    intro_ru.paragraph_format.space_before = Pt(0)
    intro_ru.paragraph_format.space_after = Pt(10)
    add_text(
        intro_ru,
        "Для навигации используются номера сцен. "
        "Каждая сцена представлена на английском и русском языках.",
        size=9,
        italic=True,
        color=MUTED,
    )

    table = add_table(doc, ["#", "English", "Русский"], [1.0, 8.0, 8.0])
    ending_seen = False
    for scene_number, node in enumerate(scenario.nodes.values(), start=1):
        if node.is_ending and not ending_seen:
            ending_seen = True
            row = table.add_row()
            merged = row.cells[0].merge(row.cells[2])
            shade_cell(merged, LIGHT_HEX)
            set_cell_margins(merged)
            paragraph = merged.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            add_text(paragraph, "Endings / Концовки", size=9, bold=True, color=NAVY)

        title = tr["scene_titles"][node.id]
        row = table.add_row()
        if scene_number % 2 == 0:
            for cell in row.cells:
                shade_cell(cell, PALE_HEX)
        for cell in row.cells:
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        number = row.cells[0].paragraphs[0]
        number.alignment = WD_ALIGN_PARAGRAPH.CENTER
        number.paragraph_format.space_after = Pt(0)
        add_text(number, str(scene_number), size=9, bold=True, color=ACCENT)
        cell_line(row.cells[1], title["en"], size=9.5)
        cell_line(row.cells[2], title["ru"], size=9.5)

    group = table.add_row()
    merged = group.cells[0].merge(group.cells[2])
    shade_cell(merged, LIGHT_HEX)
    set_cell_margins(merged)
    paragraph = merged.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(0)
    add_text(paragraph, "Appendices / Приложения", size=9, bold=True, color=NAVY)

    for label, en, ru in (
        ("A", "ACM principles", "Принципы ACM"),
        ("B", "Key terms", "Ключевые термины"),
    ):
        row = table.add_row()
        for cell in row.cells:
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        number = row.cells[0].paragraphs[0]
        number.alignment = WD_ALIGN_PARAGRAPH.CENTER
        number.paragraph_format.space_after = Pt(0)
        add_text(number, label, size=9, bold=True, color=ACCENT)
        cell_line(row.cells[1], en, size=9.5)
        cell_line(row.cells[2], ru, size=9.5)

    set_col_widths(table, [1.0, 8.0, 8.0])


def build_about(doc: Document, scenario: Scenario, tr: dict) -> None:
    add_h1(doc, "About the scenario / О сценарии")
    add_pair_table(
        doc,
        [
            (tr["overview"]["intro_en"], tr["overview"]["intro_ru"]),
        ],
    )
    add_note(doc, tr["meta"]["translation_note_en"], tr["meta"]["translation_note_ru"])

    add_h2(doc, "Setting / Обстановка")
    add_pair_table(
        doc,
        [(tr["overview"]["setting_en"], tr["overview"]["setting_ru"])],
    )

    add_h2(doc, "Characters / Персонажи")
    table = add_table(doc, ["English", "Русский"], [8.5, 8.5])
    for index, character in enumerate(tr["characters"]):
        row = table.add_row()
        prevent_row_split(row)
        if index % 2:
            for cell in row.cells:
                shade_cell(cell, PALE_HEX)
        for cell in row.cells:
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        cell_line(row.cells[0], character["role_en"], size=9.5, bold=True, color=NAVY)
        cell_line(row.cells[0], character["desc_en"], size=9.3)
        cell_line(row.cells[1], character["role_ru"], size=9.5, bold=True, color=BLUE)
        cell_line(row.cells[1], character["desc_ru"], size=9.3)
    set_col_widths(table, [8.5, 8.5])
    add_spacer(doc, 6)

    add_h2(doc, "How it works / Как это работает")
    add_pair_table(
        doc,
        [
            (tr["overview"]["mechanics_en"], tr["overview"]["mechanics_ru"]),
            (tr["overview"]["tables_en"], tr["overview"]["tables_ru"]),
        ],
    )
    add_note(doc, tr["overview"]["consent_en"], tr["overview"]["consent_ru"])
    add_note(doc, tr["overview"]["labels_en"], tr["overview"]["labels_ru"])

    endings_heading = add_h2(doc, "Endings at a glance / Обзор концовок")
    endings_heading.paragraph_format.page_break_before = True
    table = add_table(doc, ["Ending / Концовка", "Path / Путь"], [5.0, 12.0])
    endings = [node for node in scenario.nodes.values() if node.is_ending]
    for index, node in enumerate(endings):
        title = tr["scene_titles"][node.id]
        en_path, ru_path = build_paths(scenario, tr)[node.id]
        row = table.add_row()
        prevent_row_split(row)
        if index % 2:
            for cell in row.cells:
                shade_cell(cell, PALE_HEX)
        for cell in row.cells:
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        cell_line(
            row.cells[0],
            f"Ending {index + 1}",
            size=7.5,
            bold=True,
            color=ACCENT,
        )
        cell_line(row.cells[0], title["en"], size=9, bold=True, color=NAVY)
        cell_line(row.cells[0], title["ru"], size=8.8, italic=True, color=MUTED)
        cell_line(row.cells[1], en_path, size=8.2)
        cell_line(row.cells[1], ru_path, size=8.2, italic=True, color=MUTED)
    set_col_widths(table, [5.0, 12.0])


def build_paths(scenario: Scenario, tr: dict) -> dict[str, tuple[str, str]]:
    results: dict[str, tuple[str, str]] = {}

    def walk(node_id: str, en: list[str], ru: list[str]) -> None:
        node = scenario.node(node_id)
        if node.is_ending:
            results[node.id] = (" → ".join(en), " → ".join(ru))
            return
        if node.type == "decision":
            for choice in node.choices:
                walk(
                    choice.next_id,
                    en + [choice.text],
                    ru + [tr["choices_ru"][node.id][choice.id]],
                )
            return
        for outcome in node.outcomes:
            short = tr["outcome_short"][outcome.next_id]
            walk(
                outcome.next_id,
                en + [f"[{short['en']}]"],
                ru + [f"[{short['ru']}]"],
            )

    walk(scenario.entry_node, [], [])
    return results


def add_scene(
    doc: Document,
    node: Node,
    scene_number: int,
    ending_number: int | None,
    scenario: Scenario,
    tr: dict,
    paths: dict[str, tuple[str, str]],
) -> None:
    english_title = (
        node.title if node.is_ending and node.title else tr["scene_titles"][node.id]["en"]
    )
    russian_title = tr["scene_titles"][node.id]["ru"]

    kicker = doc.add_paragraph()
    kicker.paragraph_format.page_break_before = True
    kicker.paragraph_format.space_before = Pt(0)
    kicker.paragraph_format.space_after = Pt(3)
    kind_en, kind_ru = KIND_LABELS[node.type]
    if node.is_ending:
        kicker_text = (
            f"SCENE {scene_number} / {TOTAL_SCENES}  ·  ENDING {ending_number} / {TOTAL_ENDINGS}"
        )
    else:
        kicker_text = f"SCENE {scene_number} / {TOTAL_SCENES}  ·  {kind_en} / {kind_ru}"
    run = kicker.add_run(kicker_text)
    run.font.name = "Calibri"
    run.font.size = Pt(8)
    run.font.bold = True
    run.font.color.rgb = ACCENT
    add_char_spacing(run, 18)

    add_h1(
        doc,
        f"{scene_number}. {english_title} / {russian_title}",
        page_break=False,
    )
    add_meta(doc, node)

    add_pair_table(
        doc,
        [
            (
                node.text,
                tr["node_texts_ru"][node.id],
            )
        ],
    )

    if node.choices:
        add_choices_table(doc, node, tr)
    elif node.outcomes:
        add_outcomes_table(doc, node, tr)

    if node.is_ending:
        en_path, ru_path = paths[node.id]
        add_path(doc, en_path, ru_path)
        add_analysis(doc, node, scenario, tr)


def build_scenes(doc: Document, scenario: Scenario, tr: dict) -> None:
    paths = build_paths(scenario, tr)
    ending_number = 0
    for scene_number, node in enumerate(scenario.nodes.values(), start=1):
        if node.is_ending:
            ending_number += 1
        add_scene(
            doc,
            node,
            scene_number,
            ending_number if node.is_ending else None,
            scenario,
            tr,
            paths,
        )


def build_appendix_a(doc: Document, scenario: Scenario, tr: dict) -> None:
    add_h1(doc, "Appendix A · ACM principles / Приложение A · Принципы ACM")
    add_pair_table(
        doc,
        [
            (
                "The endings refer to principles of the ACM Code of Ethics. "
                "This appendix lists the principles used in the scenario "
                "and how each applies to the story.",
                "В концовках упоминаются принципы Кодекса этики ACM. "
                "В этом приложении перечислены принципы, использованные в сценарии, "
                "и их применение к истории.",
            )
        ],
    )

    table = add_table(
        doc,
        ["Principle / Принцип", "In this scenario (English)", "В этой истории (русский)"],
        [4.6, 6.2, 6.2],
    )
    for index, principle in enumerate(scenario.principles.values()):
        translation = tr["principles"][principle.id]
        row = table.add_row()
        prevent_row_split(row)
        if index % 2:
            for cell in row.cells:
                shade_cell(cell, PALE_HEX)
        for cell in row.cells:
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        cell_line(
            row.cells[0],
            f"{principle.id} · {principle.official_title.rstrip('.')}",
            size=9,
            bold=True,
            color=NAVY,
        )
        cell_line(row.cells[0], translation["title_ru"], size=8.8, color=BLUE)
        cell_line(row.cells[0], principle.section, size=7.2, color=MUTED)
        cell_line(row.cells[0], translation["section_ru"], size=7.2, color=MUTED)
        cell_line(row.cells[1], principle.application_to_story, size=9.2)
        cell_line(row.cells[2], translation["application_ru"], size=9.2)
    set_col_widths(table, [4.6, 6.2, 6.2])

    add_note(
        doc,
        "Full text of the Code: https://www.acm.org/code-of-ethics",
        "Полный текст Кодекса: https://www.acm.org/code-of-ethics",
    )
    add_h2(doc, "Sources / Источники")
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(2)
    add_hyperlink(
        paragraph,
        "https://www.acm.org/code-of-ethics",
        "ACM Code of Ethics",
    )
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(2)
    add_hyperlink(
        paragraph,
        "https://www.acm.org/binaries/content/assets/about/acm-code-of-ethics-booklet.pdf",
        "ACM Code of Ethics booklet (PDF)",
    )
    add_note(
        doc,
        "The assessment labels in the endings are educational interpretations "
        "for this fictional scenario. They are not a compliance score, a legal finding, "
        "or an official ACM judgement.",
        "Оценки в концовках — образовательные интерпретации для этого вымышленного сценария. "
        "Они не являются оценкой соответствия, юридическим заключением "
        "или официальным решением ACM.",
    )


def build_appendix_b(doc: Document, tr: dict) -> None:
    add_h1(doc, "Appendix B · Key terms / Приложение B · Ключевые термины")
    intro = doc.add_paragraph()
    intro.paragraph_format.space_after = Pt(8)
    add_text(
        intro,
        "A short glossary for the technical and ethical vocabulary used in the scenario.",
        size=9,
        italic=True,
        color=MUTED,
    )
    intro_ru = doc.add_paragraph()
    intro_ru.paragraph_format.space_before = Pt(0)
    intro_ru.paragraph_format.space_after = Pt(8)
    add_text(
        intro_ru,
        "Краткий глоссарий технических и этических терминов, использованных в сценарии.",
        size=9,
        italic=True,
        color=MUTED,
    )

    table = add_table(doc, ["English", "Русский"], [8.5, 8.5])
    for index, item in enumerate(tr["glossary"]):
        row = table.add_row()
        prevent_row_split(row)
        if index % 2:
            for cell in row.cells:
                shade_cell(cell, PALE_HEX)
        for cell in row.cells:
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        cell_line(row.cells[0], item["en"], size=9.5)
        cell_line(row.cells[1], item["ru"], size=9.5)
    set_col_widths(table, [8.5, 8.5])


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def validate(scenario: Scenario, tr: dict) -> None:
    problems: list[str] = []
    for node in scenario.nodes.values():
        if node.id not in tr["scene_titles"]:
            problems.append(f"missing title: {node.id}")
        if node.id not in tr["node_texts_ru"]:
            problems.append(f"missing text: {node.id}")
        for choice in node.choices:
            if choice.id not in tr["choices_ru"].get(node.id, {}):
                problems.append(f"missing choice: {node.id}/{choice.id}")
        if node.outcomes and len(tr["outcomes_ru"].get(node.id, [])) != len(node.outcomes):
            problems.append(f"missing outcomes: {node.id}")
        for evaluation in node.evaluations:
            if evaluation.principle_id not in tr["evaluations_ru"].get(node.id, {}):
                problems.append(f"missing evaluation: {node.id}/{evaluation.principle_id}")
            if evaluation.assessment not in tr["assessments_ru"]:
                problems.append(f"missing assessment: {evaluation.assessment}")
    for principle_id in scenario.principles:
        if principle_id not in tr["principles"]:
            problems.append(f"missing principle translation: {principle_id}")
    if problems:
        raise SystemExit("Translation gaps:\n" + "\n".join(problems))


def main() -> int:
    scenario = load_scenario(SCENARIO_PATH)
    tr = json.loads(TRANSLATIONS_PATH.read_text(encoding="utf-8"))
    validate(scenario, tr)

    doc = Document()
    setup_document(doc)
    build_cover(doc, scenario, tr)
    build_contents(doc, scenario, tr)
    build_about(doc, scenario, tr)
    build_scenes(doc, scenario, tr)
    build_appendix_a(doc, scenario, tr)
    build_appendix_b(doc, tr)

    doc.save(OUTPUT_PATH)
    print(f"Wrote {OUTPUT_PATH} ({OUTPUT_PATH.stat().st_size / 1024:.0f} KiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
