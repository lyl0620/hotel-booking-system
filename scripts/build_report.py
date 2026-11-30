# -*- coding: utf-8 -*-
"""
把 docs/毕业综合实践报告.md 排版生成正式的 Word 报告。

排版约定（中文毕业设计/技术报告常规格式）：
  页面    A4，上下 2.54cm，左 3.0cm，右 2.6cm
  正文    宋体 / Times New Roman 小四(12pt)，1.5 倍行距，首行缩进 2 字符
  一级标题 黑体 三号(16pt) 居中
  二级标题 黑体 四号(14pt) 左对齐
  表格    五号(10.5pt) 三线表，表题居中置于表上
  图片    居中，图题五号居中置于图下
  页眉    报告题目 + 细线；页脚 右下角阿拉伯数字页码，从摘要页起连续编号
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "毕业综合实践报告.md"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "报告.docx"

SONG = "宋体"
HEI = "黑体"
KAI = "楷体"
MONO = "Consolas"
EN = "Times New Roman"


# ---------------------------------------------------------------- 基础工具
def set_run(run, cn=SONG, en=EN, size=12, bold=False, italic=False, color=None):
    run.font.name = en
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), cn)
    rfonts.set(qn("w:ascii"), en)
    rfonts.set(qn("w:hAnsi"), en)


def shade(element, fill):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    element.append(shd)


def para_border_bottom(paragraph, size=6, color="808080"):
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    pbdr.append(bottom)
    ppr.append(pbdr)


def add_field(paragraph, instr, placeholder=""):
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = instr
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr_el)
    run._r.append(fld_sep)
    if placeholder:
        t = OxmlElement("w:t")
        t.text = placeholder
        run._r.append(t)
    run._r.append(fld_end)
    return run


# ---------------------------------------------------------------- 文档初始化
def init_document():
    doc = Document()

    normal = doc.styles["Normal"]
    normal.font.name = EN
    normal.font.size = Pt(12)
    normal._element.get_or_add_rPr()
    rfonts = normal._element.rPr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        normal._element.rPr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), SONG)
    rfonts.set(qn("w:ascii"), EN)
    rfonts.set(qn("w:hAnsi"), EN)

    pf = normal.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.first_line_indent = Pt(24)

    heading_spec = {
        "Heading 1": (16, WD_ALIGN_PARAGRAPH.CENTER, 18, 12),
        "Heading 2": (14, WD_ALIGN_PARAGRAPH.LEFT, 14, 8),
        "Heading 3": (12, WD_ALIGN_PARAGRAPH.LEFT, 10, 6),
    }
    for name, (size, align, before, after) in heading_spec.items():
        st = doc.styles[name]
        st.font.name = EN
        st.font.size = Pt(size)
        st.font.bold = False
        st.font.color.rgb = RGBColor(0, 0, 0)
        st.font.italic = False
        rpr = st._element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.append(rf)
        rf.set(qn("w:eastAsia"), HEI)
        rf.set(qn("w:ascii"), EN)
        rf.set(qn("w:hAnsi"), EN)
        spf = st.paragraph_format
        spf.alignment = align
        spf.space_before = Pt(before)
        spf.space_after = Pt(after)
        spf.first_line_indent = Pt(0)
        spf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        spf.keep_with_next = True

    sec = doc.sections[0]
    sec.page_width = Cm(21)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(2.6)

    # 打开文档时提示更新域，目录与页码即刻生效
    settings = doc.settings.element
    upd = OxmlElement("w:updateFields")
    upd.set(qn("w:val"), "true")
    settings.append(upd)
    return doc


# ---------------------------------------------------------------- 内联格式
INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[\d+(?:[-,]\s*\d+)*\])")


def add_inline(paragraph, text, size=12, cn=SONG, cite=True):
    for piece in INLINE.split(text):
        if not piece:
            continue
        if piece.startswith("**") and piece.endswith("**") and len(piece) > 4:
            run = paragraph.add_run(piece[2:-2])
            set_run(run, cn=cn, size=size, bold=True)
        elif piece.startswith("`") and piece.endswith("`") and len(piece) > 2:
            run = paragraph.add_run(piece[1:-1])
            set_run(run, cn=cn, en=MONO, size=size - 1.5)
        elif cite and re.fullmatch(r"\[\d+(?:[-,]\s*\d+)*\]", piece):
            run = paragraph.add_run(piece)
            set_run(run, cn=cn, en=EN, size=size - 3)
            run.font.superscript = True
        else:
            run = paragraph.add_run(piece)
            set_run(run, cn=cn, size=size)


# ---------------------------------------------------------------- 各类块
def body_paragraph(doc, text, indent=True, size=12, cite=True):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(size * 2) if indent else Pt(0)
    add_inline(p, text, size=size, cite=cite)
    return p


def bullet_paragraph(doc, text, ordered=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Pt(24)
    pf.first_line_indent = Pt(0)
    add_inline(p, text, size=12)
    return p


def code_block(doc, lines):
    for i, line in enumerate(lines):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Pt(24)
        pf.right_indent = Pt(6)
        pf.first_line_indent = Pt(0)
        pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
        pf.space_before = Pt(9) if i == 0 else Pt(0)
        pf.space_after = Pt(9) if i == len(lines) - 1 else Pt(0)
        run = p.add_run(line if line.strip() else " ")
        set_run(run, cn=SONG, en=MONO, size=9)
        shade(p._p.get_or_add_pPr(), "F4F4F4")


def set_cell_borders(cell, top=None, bottom=None):
    tcpr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge, sz in (("top", top), ("bottom", bottom)):
        if sz is None:
            continue
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tcpr.append(borders)


def set_col_widths(table, widths_cm):
    table.autofit = False
    for row in table.rows:
        for idx, w in enumerate(widths_cm):
            if idx < len(row.cells):
                row.cells[idx].width = Cm(w)
    grid = table._tbl.tblGrid
    for i, gc in enumerate(grid.findall(qn("w:gridCol"))):
        if i < len(widths_cm):
            gc.set(qn("w:w"), str(int(widths_cm[i] * 567)))


def add_table(doc, rows, widths=None):
    header, body = rows[0], rows[1:]
    ncol = len(header)
    total = 15.3
    if widths is None:
        if ncol == 2:
            widths = [4.2, total - 4.2]
        elif ncol == 3:
            widths = [3.2, 2.4, total - 5.6]
        else:
            first = 3.2
            widths = [first] + [(total - first) / (ncol - 1)] * (ncol - 1)

    table = doc.add_table(rows=len(rows), cols=ncol)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_col_widths(table, widths)

    # 表头跨页重复，行内内容不跨页拆分
    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader")
    th.set(qn("w:val"), "true")
    tr_pr.append(th)
    for row in table.rows:
        cant = OxmlElement("w:cantSplit")
        row._tr.get_or_add_trPr().append(cant)

    for j, text in enumerate(header):
        cell = table.cell(0, j)
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        add_inline(p, text, size=10.5)
        for run in p.runs:
            run.bold = True
        set_cell_borders(cell, top=12, bottom=6)

    for i, row in enumerate(body, start=1):
        for j in range(ncol):
            text = row[j] if j < len(row) else ""
            cell = table.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            if "/" in text:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            add_inline(p, text, size=10.5)
            if i == len(body):
                set_cell_borders(cell, bottom=12)

    doc.add_paragraph().paragraph_format.space_after = Pt(6)
    return table


def add_figure(doc, path, caption, max_width_cm=14.2):
    if not path.exists():
        return
    with Image.open(path) as im:
        w, h = im.size
    width_cm = min(max_width_cm, w / 96 * 2.54)
    height_cm = width_cm * h / w
    if height_cm > 19:
        height_cm = 19
        width_cm = height_cm * w / h

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(6)
    p.add_run().add_picture(str(path), width=Cm(width_cm))

    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.first_line_indent = Pt(0)
    cap.paragraph_format.space_after = Pt(12)
    run = cap.add_run(caption)
    set_run(run, size=10.5)


# ---------------------------------------------------------------- Markdown 解析
TABLE_SEP = re.compile(r"^\|[\s:\-|]+\|$")
WIDTH_HINT = re.compile(r"^<!--\s*widths:\s*([\d.,\s]+?)\s*-->$")


def parse_table(lines, start):
    rows = []
    i = start
    while i < len(lines) and lines[i].strip().startswith("|"):
        line = lines[i].strip()
        if not TABLE_SEP.match(line):
            cells = [c.strip() for c in line.strip("|").split("|")]
            rows.append(cells)
        i += 1
    return rows, i


def render_markdown(doc, lines, first_chapter_seen):
    i = 0
    pending_widths = None
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped == "---":
            i += 1
            continue

        if stripped.startswith("```"):
            i += 1
            block = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i].rstrip())
                i += 1
            i += 1
            code_block(doc, block)
            continue

        mh = WIDTH_HINT.match(stripped)
        if mh:
            pending_widths = [float(x) for x in mh.group(1).split(",") if x.strip()]
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1].strip()):
            rows, i = parse_table(lines, i)
            if rows:
                add_table(doc, rows, pending_widths)
            pending_widths = None
            continue

        m = re.match(r"^!\[(.*?)\]\((.*?)\)$", stripped)
        if m:
            caption, rel = m.group(1), m.group(2)
            add_figure(doc, (ROOT / "docs" / rel).resolve(), caption)
            i += 1
            continue

        if stripped.startswith("### "):
            doc.add_heading(stripped[4:].strip(), level=2)
            i += 1
            continue
        if stripped.startswith("## "):
            title = stripped[3:].strip()
            doc.add_heading(title, level=1)
            i += 1
            continue
        if stripped.startswith("> "):
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.left_indent = Pt(18)
            add_inline(p, stripped[2:], size=10.5)
            for run in p.runs:
                run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
            i += 1
            continue
        if re.match(r"^[-*] ", stripped):
            bullet_paragraph(doc, stripped[2:])
            i += 1
            continue
        if re.match(r"^\d+\.\s", stripped):
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Pt(42)
            pf.first_line_indent = Pt(-18)
            add_inline(p, stripped, size=12)
            i += 1
            continue

        if stripped.startswith("**关键词**") or stripped.startswith("**Key words**"):
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.space_before = Pt(14)
            add_inline(p, stripped, size=12)
            i += 1
            continue

        if re.match(r"^\[\d+\]\s", stripped):
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Pt(24)
            pf.first_line_indent = Pt(-24)
            add_inline(p, stripped, size=12, cite=False)
            i += 1
            continue

        body_paragraph(doc, stripped)
        i += 1

# ---------------------------------------------------------------- 前置页
def build_cover(doc, title, info_rows):
    for _ in range(7):
        doc.add_paragraph()

    # 长标题按语义拆成两行，避免 Word 自动换行把「设计」与「与实现」拆开
    parts = [title]
    if "的设计与实现" in title and len(title) > 18:
        head = title.split("的设计与实现")[0]
        parts = [head, "的设计与实现"]

    for part in parts:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(part)
        set_run(run, cn=HEI, size=22)

    for _ in range(3):
        doc.add_paragraph()

    for k, v in info_rows:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        p.paragraph_format.space_after = Pt(0)
        r1 = p.add_run(k + "：")
        set_run(r1, cn=SONG, size=12)
        r2 = p.add_run(v)
        set_run(r2, cn=SONG, size=12)

    for _ in range(10):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run("2026 年 11 月")
    set_run(run, cn=HEI, size=14)


def set_page_numbering(section, fmt, start=1):
    """设置该节的页码格式（decimal / upperRoman），先清除继承来的 pgNumType。"""
    sectPr = section._sectPr
    for el in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(el)
    el = OxmlElement("w:pgNumType")
    el.set(qn("w:fmt"), fmt)
    el.set(qn("w:start"), str(start))
    sectPr.append(el)


def add_page_number(footer):
    """页脚右下角显示阿拉伯数字页码。"""
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    add_field(p, " PAGE ", "1")
    for run in p.runs:
        set_run(run, size=10.5)


def build_front_section(doc):
    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h.paragraph_format.first_line_indent = Pt(0)
    h.paragraph_format.space_after = Pt(18)
    run = h.add_run("摘　要")
    set_run(run, cn=HEI, size=16)


def configure_toc_styles(doc):
    """压缩目录条目行距，保证目录完整落在一页内。"""
    for name, size, indent in (("TOC 1", 12, 0), ("TOC 2", 10.5, 18)):
        try:
            st = doc.styles[name]
        except KeyError:
            st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        st.font.name = EN
        st.font.size = Pt(size)
        st.font.bold = False
        rpr = st._element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.append(rf)
        rf.set(qn("w:eastAsia"), SONG)
        rf.set(qn("w:ascii"), EN)
        rf.set(qn("w:hAnsi"), EN)
        pf = st.paragraph_format
        pf.left_indent = Pt(indent)
        pf.first_line_indent = Pt(0)
        pf.space_before = Pt(0)
        pf.space_after = Pt(2)
        pf.line_spacing = 1.0


def build_toc(doc):
    configure_toc_styles(doc)
    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h.paragraph_format.first_line_indent = Pt(0)
    h.paragraph_format.space_after = Pt(14)
    run = h.add_run("目　录")
    set_run(run, cn=HEI, size=16)

    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    add_field(p, ' TOC \\o "1-2" \\h \\z \\u ', "（打开文档时按提示更新域即可生成目录与页码）")


# ---------------------------------------------------------------- 主流程
def main():
    text = SRC.read_text(encoding="utf-8")
    lines = text.split("\n")

    title = lines[0].lstrip("# ").strip()

    # 切分：封面表 / 摘要 / Abstract / 目录 / 正文
    idx_summary = next(i for i, l in enumerate(lines) if l.strip() == "## 摘要")
    idx_abstract = next(i for i, l in enumerate(lines) if l.strip() == "## Abstract")
    idx_toc = next(i for i, l in enumerate(lines) if l.strip() == "## 目录")
    idx_body = next(i for i, l in enumerate(lines) if l.strip().startswith("## 一、选题背景"))

    cover_block = lines[1:idx_summary]
    summary_block = lines[idx_summary + 1:idx_abstract]
    abstract_block = lines[idx_abstract + 1:idx_toc]
    body_block = lines[idx_body:]

    info_rows = []
    for line in cover_block:
        s = line.strip()
        if s.startswith("|") and not TABLE_SEP.match(s) and "---" not in s:
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) == 2 and cells[0] and cells[0] != "项目" and "日期" not in cells[0]:
                info_rows.append((cells[0], cells[1]))

    doc = init_document()

    build_cover(doc, title, info_rows)

    # ---- 前置部分（摘要、Abstract、目录）：页码从 1 开始，位于页面右下角 ----
    front_section = doc.add_section(WD_SECTION.NEW_PAGE)
    set_page_numbering(front_section, "upperRoman")
    front_section.footer.is_linked_to_previous = False
    add_page_number(front_section.footer)

    build_front_section(doc)
    render_markdown(doc, summary_block, False)
    doc.add_page_break()

    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h.paragraph_format.first_line_indent = Pt(0)
    h.paragraph_format.space_after = Pt(18)
    run = h.add_run("Abstract")
    set_run(run, cn=HEI, size=16)
    render_markdown(doc, abstract_block, False)
    doc.add_page_break()

    build_toc(doc)

    # ---- 正文新节：页眉加报告题目，页脚沿用前置部分的页码，连续编号 ----
    body_section = doc.add_section(WD_SECTION.NEW_PAGE)
    set_page_numbering(body_section, "decimal")

    body_section.header.is_linked_to_previous = False
    hp = body_section.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hp.paragraph_format.first_line_indent = Pt(0)
    run = hp.add_run(title)
    set_run(run, size=9)
    para_border_bottom(hp, size=4, color="000000")

    body_section.footer.is_linked_to_previous = True

    render_markdown(doc, body_block, True)

    doc.save(OUT)
    print(f"已生成：{OUT}")
    print(f"段落数：{len(doc.paragraphs)}，表格数：{len(doc.tables)}")


if __name__ == "__main__":
    main()
