"""Render notes.json (+ transcript.md) into ONE Word file <短標題>.docx: 精華 first, full transcript as appendix.

Inline markup inside any text field of notes.json:
  **文字**  → 紅色粗體（關鍵詞）
  ==文字==  → 黃底粗體（必記）
"""
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_BREAK, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .links import time_url

FONT = "Microsoft JhengHei"   # 微軟正黑體: bundled with Word on Mac and Windows
LATIN = "Arial"
NAVY = RGBColor(0x1F, 0x3A, 0x5F)
RED = RGBColor(0xC0, 0x39, 0x2B)
GRAY = RGBColor(0x80, 0x80, 0x80)
LINK = RGBColor(0x2E, 0x6D, 0xB4)
GREEN = RGBColor(0x2E, 0x7D, 0x32)


# ---------- helpers ----------
def set_font(run, size=None, bold=None, color=None):
    run.font.name = FONT
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()  # keeps schema order (rFonts must come first)
    for k in ("w:ascii", "w:hAnsi", "w:cs"):
        rfonts.set(qn(k), LATIN)
    rfonts.set(qn("w:eastAsia"), FONT)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = color
    return run


def rich(par, text, size=11, color=None, bold=False):
    """Add text with **red bold** and ==yellow highlight== markup."""
    for part in re.split(r"(\*\*.+?\*\*|==.+?==)", text):
        if not part:
            continue
        if part.startswith("**"):
            set_font(par.add_run(part[2:-2]), size, True, RED)
        elif part.startswith("=="):
            r = set_font(par.add_run(part[2:-2]), size, True, RGBColor(0, 0, 0))
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
        else:
            set_font(par.add_run(part), size, bold, color)
    return par


AFTER_SHD = ("w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap", "w:overflowPunct",
             "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi", "w:adjustRightInd",
             "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents",
             "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment", "w:textboxTightWrap",
             "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange")


def shade(par, fill, border=None):
    """Background fill (+ optional thick left bar), inserted in schema order: pBdr, shd, ..., spacing, ind."""
    ppr = par._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.insert_element_before(shd, *AFTER_SHD)
    if border:
        bdr = OxmlElement("w:pBdr")
        for side, sz in (("w:top", "4"), ("w:left", "24"), ("w:bottom", "4"), ("w:right", "4")):
            e = OxmlElement(side)
            col = border if side == "w:left" else fill
            for k, v in {"w:val": "single", "w:sz": sz, "w:space": "6", "w:color": col}.items():
                e.set(qn(k), v)
            bdr.append(e)
        ppr.insert_element_before(bdr, "w:shd", *AFTER_SHD)


def cell_shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def hyperlink(par, url, text, size=9):
    rid = par.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), rid)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts")
    for k in ("w:ascii", "w:hAnsi"):
        fonts.set(qn(k), LATIN)
    fonts.set(qn("w:eastAsia"), FONT)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "2E6DB4")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(size * 2))
    for e in (fonts, color, sz):
        rpr.append(e)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    r.append(t)
    h.append(r)
    par._p.append(h)


def ts(sec):
    sec = int(sec or 0)
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def heading(doc, text, color=NAVY):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    set_font(p.add_run(text), 15, True, color)
    return p


def new_doc():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    st = doc.styles["Normal"]
    st.font.name = LATIN
    st.font.size = Pt(11)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    st.paragraph_format.space_after = Pt(4)
    st.paragraph_format.line_spacing = 1.05
    return doc


def title_block(doc, n, label):
    p = doc.add_paragraph()
    set_font(p.add_run(label), 10, True, RED)
    p.paragraph_format.space_after = Pt(0)
    p = doc.add_paragraph()
    set_font(p.add_run(n.get("short_title") or n["title"]), 20, True, NAVY)
    p.paragraph_format.space_after = Pt(2)
    meta = " · ".join(x for x in [n.get("author"), n.get("duration") and f"長度 {n['duration']}", n.get("source")] if x)
    p = doc.add_paragraph()
    set_font(p.add_run(meta), 9, False, GRAY)
    if n.get("url"):
        p = doc.add_paragraph()
        hyperlink(p, n["url"], n["url"])
    # thin rule
    p = doc.add_paragraph()
    ppr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    for k, v in {"w:val": "single", "w:sz": "6", "w:space": "1", "w:color": "BFBFBF"}.items():
        b.set(qn(k), v)
    bdr.append(b)
    ppr.insert_element_before(bdr, "w:shd", *AFTER_SHD)


# ---------- 精華版 ----------
def build_highlights(n, doc):
    title_block(doc, n, "影片筆記")

    p = doc.add_paragraph()
    set_font(p.add_run("標示說明："), 9, True, GRAY)
    set_font(p.add_run("紅色粗體"), 9, True, RED)
    set_font(p.add_run(" = 關鍵詞　"), 9, False, GRAY)
    r = set_font(p.add_run("黃底粗體"), 9, True)
    r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    set_font(p.add_run(" = 一定要記住"), 9, False, GRAY)

    heading(doc, "一句話看懂")
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.2)
    rich(p, n["one_line"], 12, bold=False)
    shade(p, "FFF6D6", "E0A800")

    heading(doc, f"最重要的 {len(n['key_points'])} 件事")
    for i, k in enumerate(n["key_points"], 1):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        set_font(p.add_run(f"{i}  "), 13, True, RED)
        rich(p, k["point"], 12, bold=True)
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.65)
        rich(p, k.get("detail", ""), 10.5, color=RGBColor(0x40, 0x40, 0x40))
        if k.get("t") is not None:
            set_font(p.add_run("　"), 9)
            u = time_url(n.get("url"), k["t"])
            if u:
                hyperlink(p, u, f"▶ {ts(k['t'])}")
            else:
                set_font(p.add_run(f"⏱ {ts(k['t'])}"), 9, False, LINK)

    if n.get("sections"):
        heading(doc, "影片在講什麼（時間軸）")
        rows = n["sections"]
        tbl = doc.add_table(rows=1 + len(rows), cols=3)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.style = "Table Grid"
        tbl.autofit = False
        widths = [Cm(2.0), Cm(3.6), Cm(11.4)]
        tblpr = tbl._tbl.tblPr
        tw = tblpr.find(qn("w:tblW"))
        if tw is None:
            tw = OxmlElement("w:tblW")
            tblpr.append(tw)
        tw.set(qn("w:type"), "dxa")
        tw.set(qn("w:w"), str(sum(int(w.twips) for w in widths)))
        for gc, w in zip(tbl._tbl.tblGrid.findall(qn("w:gridCol")), widths):
            gc.set(qn("w:w"), str(int(w.twips)))
        for j, h in enumerate(["時間", "主題", "講了什麼"]):
            c = tbl.rows[0].cells[j]
            c.text = ""
            set_font(c.paragraphs[0].add_run(h), 10.5, True, RGBColor(0xFF, 0xFF, 0xFF))
            cell_shade(c, "1F3A5F")
        for i, s in enumerate(rows, 1):
            cells = tbl.rows[i].cells
            u = time_url(n.get("url"), s["t"])
            cells[0].text = ""
            if u:
                hyperlink(cells[0].paragraphs[0], u, ts(s["t"]), 10)
            else:
                set_font(cells[0].paragraphs[0].add_run(ts(s["t"])), 10, False, LINK)
            cells[1].text = ""
            rich(cells[1].paragraphs[0], s["topic"], 10.5, bold=True)
            cells[2].text = ""
            rich(cells[2].paragraphs[0], s["summary"], 10)
            if i % 2 == 0:
                for c in cells:
                    cell_shade(c, "F3F6FA")
        # header repeats on each page; rows never split; keep the whole table together when it fits
        trpr = tbl.rows[0]._tr.get_or_add_trPr()
        trpr.append(OxmlElement("w:tblHeader"))
        for ri, row in enumerate(tbl.rows):
            row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
            for j, c in enumerate(row.cells):
                c.width = widths[j]
                for p in c.paragraphs:
                    p.paragraph_format.space_after = Pt(2)
                    p.paragraph_format.keep_with_next = ri < len(tbl.rows) - 1

    if n.get("quote"):
        heading(doc, "金句")
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.2)
        rich(p, f"「{n['quote']['text']}」", 11.5, color=NAVY, bold=True)
        if n["quote"].get("t") is not None:
            set_font(p.add_run(f"　{ts(n['quote']['t'])}"), 9, False, GRAY)
        shade(p, "EEF3F9", "1F3A5F")

    if n.get("actions"):
        heading(doc, "我可以怎麼用", GREEN)
        for a in n["actions"]:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.first_line_indent = Cm(-0.6)
            set_font(p.add_run("✔  "), 11, True, GREEN)
            rich(p, a, 11)

    return doc


# ---------- 文字版 ----------
def build_transcript(n, out: Path, doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    p = doc.add_paragraph()
    set_font(p.add_run("附錄：完整文字版（逐字稿）"), 16, True, NAVY)
    p = doc.add_paragraph()
    set_font(p.add_run("想查某段細節時再看；時間可點擊跳到影片該處。"), 9, False, GRAY)
    lines = (out / "transcript.md").read_text(encoding="utf-8").splitlines()
    chapters = sorted(n.get("sections", []), key=lambda x: x["t"])
    ci = 0
    for line in lines:
        m = re.match(r"^\[(\d\d):(\d\d):(\d\d)\]\s*(.*)$", line)
        if not m:
            continue
        sec = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
        while ci < len(chapters) and chapters[ci]["t"] <= sec + 15:
            h = heading(doc, f"{ts(chapters[ci]['t'])}　{plain(chapters[ci]['topic'])}")
            h.runs[0].font.size = Pt(13)
            ci += 1
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(6)
        u = time_url(n.get("url"), sec)
        if u:
            hyperlink(p, u, f"[{ts(sec)}]", 9)
        else:
            set_font(p.add_run(f"[{ts(sec)}]"), 9, False, LINK)
        set_font(p.add_run("  " + fix_text(m[4], n.get("fixes", []))), 10.5)
    return doc


_cc = None


def fix_text(text, fixes):
    """Simplified → Taiwan Traditional, then per-video term fixes [[regex, replacement], ...]."""
    global _cc
    if _cc is None:
        from opencc import OpenCC
        _cc = OpenCC("s2twp")
    text = _cc.convert(text)
    for pat, rep in fixes:
        text = re.sub(pat, rep, text, flags=re.IGNORECASE)
    return text


def plain(s):
    return re.sub(r"\*\*|==", "", s)


def safe(s):
    return re.sub(r'[\\/:*?"<>|]+', " ", s).strip()[:40]


def render(out_dir):
    """Write the Word file for one notes folder and return its path."""
    out = Path(out_dir)
    notes = json.loads((out / "notes.json").read_text(encoding="utf-8"))
    doc = new_doc()
    build_highlights(notes, doc)
    build_transcript(notes, out, doc)
    path = out / f"{safe(notes.get('short_title') or notes['title'])}.docx"
    doc.save(path)
    return path
