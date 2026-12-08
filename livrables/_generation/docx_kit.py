"""Charte de mise en page commune aux livrables TDRDOC-SCAN.

Police : Times New Roman. Format A4, marges 2,5 cm, texte justifié.
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT = "Times New Roman"
NAVY = "1F3864"
NAVY_RGB = RGBColor(0x1F, 0x38, 0x64)
GREY = RGBColor(0x59, 0x59, 0x59)
DARK = RGBColor(0x1A, 0x1A, 0x1A)
ACCENT = "B08D3F"          # or institutionnel
LIGHT = "F2F4F8"
WARN = "FDF4E7"
GREEN = "EAF2EA"
RED = "FBECEC"

A4_WIDTH_CM = 21.0
MARGIN_CM = 2.5
CONTENT_WIDTH_CM = A4_WIDTH_CM - 2 * MARGIN_CM


def typo(text):
    """Typographie française : espaces insécables avant la ponctuation double."""
    if not isinstance(text, str):
        return text
    for before in (":", ";", "?", "!", "%"):
        text = text.replace(f" {before}", f"\u00a0{before}")
    text = text.replace("« ", "«\u00a0").replace(" »", "\u00a0»")
    text = re.sub(r"(?<=\d) (?=\d{3}\b)", "\u00a0", text)
    return text


# ---------------------------------------------------------------------------
# Bas niveau
# ---------------------------------------------------------------------------
def _set_run_font(run, size=None, bold=None, italic=None, color=None, caps=None):
    run.font.name = FONT
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), FONT)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = RGBColor.from_string(color) if isinstance(color, str) else color
    if caps:
        run.font.small_caps = True


def _style_font(style, size, bold=False, italic=False, color=DARK, caps=False):
    style.font.name = FONT
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), FONT)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = italic
    style.font.color.rgb = RGBColor.from_string(color) if isinstance(color, str) else color
    if caps:
        style.font.small_caps = True


def _shade(cell, hex_color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def _cell_borders(cell, color="D0D5DD", size=4, left=None):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    sides = ("top", "left", "bottom", "right")
    for side in sides:
        element = OxmlElement(f"w:{side}")
        if side == "left" and left:
            element.set(qn("w:val"), "single")
            element.set(qn("w:sz"), str(left[0]))
            element.set(qn("w:color"), left[1])
        else:
            element.set(qn("w:val"), "single")
            element.set(qn("w:sz"), str(size))
            element.set(qn("w:color"), color)
        element.set(qn("w:space"), "0")
        borders.append(element)
    tc_pr.append(borders)


def _cell_margins(cell, top=60, bottom=60, left=100, right=100):
    tc_pr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for side, value in (("top", top), ("bottom", bottom), ("start", left), ("end", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tc_pr.append(mar)


def _repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    flag = OxmlElement("w:tblHeader")
    flag.set(qn("w:val"), "true")
    tr_pr.append(flag)


def _no_split(row):
    tr_pr = row._tr.get_or_add_trPr()
    flag = OxmlElement("w:cantSplit")
    flag.set(qn("w:val"), "true")
    tr_pr.append(flag)


def add_field(paragraph, instruction, placeholder="1"):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    run._r.append(begin)

    instr_run = paragraph.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    instr_run._r.append(instr)

    sep_run = paragraph.add_run()
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    sep_run._r.append(sep)

    text_run = paragraph.add_run(placeholder)
    _set_run_font(text_run, size=8.5, color=GREY)

    end_run = paragraph.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    end_run._r.append(end)
    return paragraph


def _bottom_border(paragraph, color="BFC6D2", size=6):
    ppr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    ppr.append(borders)


# ---------------------------------------------------------------------------
# Document
# ---------------------------------------------------------------------------
def new_document(short_title: str, doc_title: str) -> Document:
    doc = Document()

    section = doc.sections[0]
    section.different_first_page_header_footer = True
    section.page_height = Cm(29.7)
    section.page_width = Cm(A4_WIDTH_CM)
    section.left_margin = Cm(MARGIN_CM)
    section.right_margin = Cm(MARGIN_CM)
    section.top_margin = Cm(2.3)
    section.bottom_margin = Cm(2.1)
    section.header_distance = Cm(1.1)
    section.footer_distance = Cm(1.0)

    normal = doc.styles["Normal"]
    _style_font(normal, 11.5, color=DARK)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15

    specs = {
        "Heading 1": (15.5, True, NAVY_RGB, 0, 16, 8),
        "Heading 2": (13, True, NAVY_RGB, 0, 13, 5),
        "Heading 3": (11.5, True, DARK, 0, 10, 4),
        "Heading 4": (11.5, True, GREY, 1, 8, 3),
    }
    for name, (size, bold, color, italic, before, after) in specs.items():
        style = doc.styles[name]
        _style_font(style, size, bold=bold, italic=bool(italic), color=color)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        style.paragraph_format.line_spacing = 1.05

    italic_style = doc.styles["Heading 4"]
    _style_font(italic_style, 11.5, bold=True, italic=True, color=GREY)

    # Styles compacts utilisés par Word pour le sommaire automatique.
    for name, style_id, size, indent in (("toc 1", "TOC1", 10.0, 0.0),
                                          ("toc 2", "TOC2", 9.5, 0.7)):
        try:
            style = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        except ValueError:
            style = doc.styles[name]
        style.element.set(qn("w:styleId"), style_id)
        style.element.attrib.pop(qn("w:customStyle"), None)
        style.base_style = doc.styles["Normal"]
        style.font.name = FONT
        style.font.size = Pt(size)
        style.font.color.rgb = DARK
        style.paragraph_format.space_after = Pt(2)
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.line_spacing = 1.0
        style.paragraph_format.left_indent = Cm(indent)
        style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    # En-tête
    header = section.header
    hp = header.paragraphs[0]
    hp.text = ""
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = hp.add_run(f"{short_title}  ·  {doc_title}")
    _set_run_font(run, size=8.5, color=GREY)
    _bottom_border(hp)

    # Pied de page : « Page X sur Y »
    footer = section.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = fp.add_run("Page ")
    _set_run_font(run, size=8.5, color=GREY)
    add_field(fp, "PAGE")
    run = fp.add_run(" sur ")
    _set_run_font(run, size=8.5, color=GREY)
    add_field(fp, "NUMPAGES")

    # Mise à jour automatique des champs (sommaire, pagination) à l'ouverture.
    settings = doc.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)

    core = doc.core_properties
    core.title = doc_title
    core.subject = "Projet TDRDOC-SCAN — détection de doublons et de similarité"
    core.author = "Équipe projet TDRDOC-SCAN"
    core.language = "fr-FR"
    core.keywords = "TDR, plagiat, doublon, similarité, Django, FastAPI, PostgreSQL, RAG"

    return doc


def add_cover(doc, *, program, project, title, subtitle, version, date, classification, meta):
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(0)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(program.upper())
    _set_run_font(run, size=10, bold=True, color=ACCENT)
    run.font.small_caps = True

    p = doc.add_paragraph()
    run = p.add_run(project)
    _set_run_font(run, size=11, color=GREY)

    for _ in range(5):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(title)
    _set_run_font(run, size=27, bold=True, color=NAVY_RGB)

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(18)
    run = p.add_run(subtitle)
    _set_run_font(run, size=14, color=GREY)

    rule = doc.add_paragraph()
    _bottom_border(rule, color=ACCENT, size=12)
    rule.paragraph_format.space_after = Pt(22)

    table = doc.add_table(rows=0, cols=2)
    table.autofit = False
    for label, value in meta:
        row = table.add_row()
        row.cells[0].width = Cm(5.2)
        row.cells[1].width = Cm(10.8)
        for cell in row.cells:
            _cell_borders(cell, color="FFFFFF", size=2)
            _cell_margins(cell, top=30, bottom=30)
        p0 = row.cells[0].paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r0 = p0.add_run(label)
        _set_run_font(r0, size=9.5, bold=True, color=GREY)
        p1 = row.cells[1].paragraphs[0]
        r1 = p1.add_run(value)
        _set_run_font(r1, size=9.5, color=DARK)

    for _ in range(4):
        doc.add_paragraph()

    p = doc.add_paragraph()
    _bottom_border(p, color="BFC6D2", size=4)
    p.paragraph_format.space_after = Pt(8)

    p = doc.add_paragraph()
    run = p.add_run(f"Version {version} — {date}")
    _set_run_font(run, size=9.5, color=GREY)

    p = doc.add_paragraph()
    run = p.add_run(classification)
    _set_run_font(run, size=9, italic=True, color=GREY)

    doc.add_page_break()


def add_toc(doc, title="Sommaire"):
    h = doc.add_paragraph()
    h.paragraph_format.space_before = Pt(0)
    h.paragraph_format.space_after = Pt(14)
    run = h.add_run(title)
    _set_run_font(run, size=16, bold=True, color=NAVY_RGB)

    p = doc.add_paragraph()
    add_field(
        p,
        'TOC \\o "1-2" \\h \\z \\u',
        "Sommaire généré automatiquement : ouvrez le document dans Word pour l’actualiser.",
    )


def h1(doc, text, *, new_page=False):
    heading = doc.add_heading(text, level=1)
    if new_page:
        heading.paragraph_format.page_break_before = True
        heading.paragraph_format.space_before = Pt(0)
    return heading


def h2(doc, text):
    return doc.add_heading(text, level=2)


def h3(doc, text):
    return doc.add_heading(text, level=3)


def p(doc, text="", *, bold=False, italic=False, size=None, align=None, space_after=None, color=None):
    paragraph = doc.add_paragraph()
    run = paragraph.add_run(typo(text))
    _set_run_font(run, size=size, bold=bold, italic=italic, color=color)
    if align == "center":
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "right":
        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    elif align == "left":
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    if space_after is not None:
        paragraph.paragraph_format.space_after = Pt(space_after)
    return paragraph


def lead(doc, text, *, label=None):
    """Paragraphe d'introduction légèrement plus grand, en gris."""
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(10)
    if label:
        run = paragraph.add_run(label)
        _set_run_font(run, size=11.5, bold=True, color=NAVY_RGB)
    run = paragraph.add_run(typo(text))
    _set_run_font(run, size=11.5, color=GREY)
    return paragraph


def bullets(doc, items, *, level=0):
    for item in items:
        paragraph = doc.add_paragraph(style="List Bullet")
        paragraph.paragraph_format.left_indent = Cm(0.65 + 0.6 * level)
        paragraph.paragraph_format.first_line_indent = Cm(-0.4)
        paragraph.paragraph_format.space_after = Pt(3)
        paragraph.paragraph_format.line_spacing = 1.1
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if isinstance(item, tuple):
            label, text = item
            r1 = paragraph.add_run(typo(label))
            _set_run_font(r1, size=11.5, bold=True)
            r2 = paragraph.add_run(typo(text))
            _set_run_font(r2, size=11.5)
        else:
            run = paragraph.add_run(typo(item))
            _set_run_font(run, size=11.5)


def numbered(doc, items):
    for index, item in enumerate(items, start=1):
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.left_indent = Cm(0.85)
        paragraph.paragraph_format.first_line_indent = Cm(-0.55)
        paragraph.paragraph_format.space_after = Pt(3)
        run = paragraph.add_run(f"{index}. ")
        _set_run_font(run, size=11.5, bold=True, color=NAVY_RGB)
        if isinstance(item, tuple):
            label, text = item
            r1 = paragraph.add_run(typo(label))
            _set_run_font(r1, size=11.5, bold=True)
            r2 = paragraph.add_run(typo(text))
            _set_run_font(r2, size=11.5)
        else:
            run = paragraph.add_run(typo(item))
            _set_run_font(run, size=11.5)


def table(doc, headers, rows, *, widths=None, font_size=9.5, header_bg=NAVY,
          zebra=True, align_center=None, caption=None, first_col_bold=False):
    if caption:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(4)
        paragraph.paragraph_format.space_after = Pt(4)
        paragraph.paragraph_format.keep_with_next = True
        run = paragraph.add_run(caption)
        _set_run_font(run, size=9, bold=True, color=GREY)

    table_obj = doc.add_table(rows=1, cols=len(headers))
    table_obj.style = "Table Grid"
    table_obj.alignment = WD_TABLE_ALIGNMENT.CENTER
    table_obj.autofit = False

    if widths:
        total = sum(widths)
        widths = [w / total * CONTENT_WIDTH_CM for w in widths]
    else:
        widths = [CONTENT_WIDTH_CM / len(headers)] * len(headers)

    header_row = table_obj.rows[0]
    _repeat_header(header_row)
    _no_split(header_row)
    for index, header in enumerate(headers):
        cell = header_row.cells[index]
        cell.width = Cm(widths[index])
        _shade(cell, header_bg)
        _cell_margins(cell)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = 1.0
        run = paragraph.add_run(str(header))
        _set_run_font(run, size=font_size, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))

    for row_index, row in enumerate(rows):
        cells = table_obj.add_row().cells
        _no_split(table_obj.rows[-1])
        for index, value in enumerate(row):
            cell = cells[index]
            cell.width = Cm(widths[index])
            _cell_margins(cell)
            if zebra and row_index % 2 == 1:
                _shade(cell, "F7F8FA")
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.0
            if align_center and index in align_center:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            text = "" if value is None else typo(str(value))
            lines = text.split("\n")
            for line_index, line in enumerate(lines):
                run = paragraph.add_run(line)
                bold = (first_col_bold and index == 0)
                _set_run_font(run, size=font_size, bold=bold)
                if line_index < len(lines) - 1:
                    run.add_break()

    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table_obj


def callout(doc, title, text, *, kind="info"):
    fills = {"info": LIGHT, "warn": WARN, "ok": GREEN, "danger": RED}
    accents = {"info": NAVY, "warn": "C07A1E", "ok": "3E6B3E", "danger": "9C2B2B"}
    table_obj = doc.add_table(rows=1, cols=1)
    table_obj.autofit = False
    cell = table_obj.rows[0].cells[0]
    cell.width = Cm(CONTENT_WIDTH_CM)
    _shade(cell, fills.get(kind, LIGHT))
    _cell_borders(cell, color=fills.get(kind, LIGHT), size=2, left=(24, accents.get(kind, NAVY)))
    _cell_margins(cell, top=140, bottom=140, left=200, right=200)

    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(3)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    if title:
        run = paragraph.add_run(typo(title))
        _set_run_font(run, size=10, bold=True, color=NAVY_RGB)
        paragraph.add_run().add_break()
    run = paragraph.add_run(typo(text))
    _set_run_font(run, size=10, color=DARK)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(doc, image_path, caption, *, width_cm=15.5, number=None):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(6)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run()
    run.add_picture(str(image_path), width=Cm(width_cm))

    caption_paragraph = doc.add_paragraph()
    caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption_paragraph.paragraph_format.space_after = Pt(12)
    label = f"Figure {number} — " if number else ""
    run = caption_paragraph.add_run(label + caption)
    _set_run_font(run, size=9, italic=True, color=GREY)


def page_break(doc):
    doc.add_page_break()


def src(doc, text):
    """Bloc de commandes ou de référence, aligné à gauche et non justifié."""
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(8)
    paragraph.paragraph_format.left_indent = Cm(0.4)
    paragraph.paragraph_format.line_spacing = 1.0
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    lines = str(text).split("\n")
    for index, line in enumerate(lines):
        run = paragraph.add_run(line)
        _set_run_font(run, size=9, italic=True, color=GREY)
        if index < len(lines) - 1:
            run.add_break()
    return paragraph


def save(doc, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    return path
