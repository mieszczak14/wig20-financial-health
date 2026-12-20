"""Executive DOCX reports (EN + PL): python-docx layout over the report text, facts, tables and charts.

``export()`` renders the charts, builds ``reports/Report_Premium_EN.docx`` and ``Raport_Premium_PL.docx``
and, on Windows with Word, updates the table of contents and saves a PDF next to each file.
"""

import json
import math
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Emu, Inches, Pt, RGBColor
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph

from wig20_analytics.config import REPO_ROOT
from wig20_analytics.exporters import report_charts, report_facts
from wig20_analytics.exporters.report_facts import DISPLAY, EW_SIGNALS, Fact, fmt
from wig20_analytics.exporters.report_text import PLACEHOLDER, TEXT_DIR, Block, read_text

T = dict[str, pd.DataFrame]
OUT_DIR = REPO_ROOT / "reports"
FILES = {"en": "Report_Premium_EN", "pl": "Raport_Premium_PL"}
FONT, FONT_SEMI = "Segoe UI", "Segoe UI Semibold"
INK, MUTED, INDIGO = RGBColor(0x1F, 0x29, 0x37), RGBColor(0x6B, 0x72, 0x80), RGBColor(0x4F, 0x46, 0xE5)
RED = RGBColor(0xDC, 0x26, 0x26)
PAPER, INDIGO_50, RULE = "F7F7F5", "EEF2FF", "E5E7EB"
MAX_FIG_IN = 6.3

# Labels the code owns (table headers, tiles); the narrative lives in report_text/<lang>.md.
L: dict[str, dict[str, str]] = {
    "en": {
        "company": "Company",
        "track": "Track",
        "weight": "Index weight",
        "ytd": "YTD",
        "r1y": "1Y",
        "corporate": "Corporate",
        "financial": "Financial",
        "roe": "ROE",
        "ebitda_m": "EBITDA margin",
        "nd_r": "ND/EBITDA rep.",
        "nd_la": "ND/EBITDA lease-adj.",
        "cover": "Interest cover",
        "cr": "Current ratio",
        "zone": "Altman Z'' zone",
        "median": "Median",
        "basis": "Lease basis",
        "rep": "rep.",
        "la": "lease-adj.",
        "roic": "ROIC",
        "tax_b": "Tax burden",
        "int_b": "Interest burden",
        "ebit_m": "EBIT margin",
        "turn": "Asset turnover",
        "mult": "Equity multiplier",
        "roe_dp": "ROE (DuPont)",
        "beta": "Beta",
        "ke": "Cost of equity",
        "kd": "Cost of debt (pre-tax)",
        "we": "Equity weight",
        "wacc": "WACC",
        "spread": "ROIC − WACC",
        "bank": "Bank",
        "nim": "NIM",
        "ci": "Cost / income",
        "cor": "Cost of risk",
        "ltd": "Loans / deposits",
        "tier1": "Tier 1",
        "type": "Type",
        "insurer": "Insurer",
        "debt_collector": "Debt collector",
        "combined": "Combined ratio",
        "solvency": "Solvency II",
        "nd_cash": "Net debt / cash EBITDA",
        "signals": "Signals",
        "parameter": "Parameter",
        "value": "Value",
        "note": "Source / note",
        "metric": "Metric",
        "formula": "Definition",
        "check": "Check",
        "severity": "Severity",
        "count": "Count",
        "meaning": "What it means",
        "takeaway": "Key takeaway",
        "safe": "safe",
        "grey": "grey",
        "distress": "distress",
        "n/a": "n/a",
        "k_roe": "Median ROE, corporates",
        "k_ebitda": "Median EBITDA margin",
        "k_nd": "Median net debt / EBITDA",
        "k_fin": "Median ROE, financials",
        "k_spread": "Corporates earning above WACC",
        "k_sub_prev": "{fy_prev}: {roe_med_prev}",
        "k_sub_la": "lease-adjusted: {ebitda_margin_med_la}",
        "k_sub_nd": "lease-adjusted: {net_debt_to_ebitda_med_la}",
        "k_sub_fin": "banks: {bank_roe_med}",
        "k_sub_spread": "median spread {roic_minus_wacc_med}",
        "fy": "FY",
        "s_distress": "Altman distress",
        "s_leverage": "ND/EBITDA > 3x",
        "s_cover": "Cover < 3x",
        "s_liquidity": "Current ratio < 1",
        "s_fcf": "FCF < 0",
        "s_loss": "ROE < 0 or n/m",
        "s_value": "ROIC < WACC",
        "src_market": "GPW Benchmark (index weights), Yahoo Finance (prices); data through {data_through}.",
        "src_macro": "NBP, Eurostat (10Y yield, HICP, GDP); data through {data_through}.",
    },
    "pl": {
        "company": "Spółka",
        "track": "Grupa",
        "weight": "Udział w indeksie",
        "ytd": "Od pocz. roku",
        "r1y": "12 mies.",
        "corporate": "Niefinansowa",
        "financial": "Finansowa",
        "roe": "ROE",
        "ebitda_m": "Marża EBITDA",
        "nd_r": "DN/EBITDA rap.",
        "nd_la": "DN/EBITDA bez MSSF 16",
        "cover": "Pokrycie odsetek",
        "cr": "Płynność bieżąca",
        "zone": "Strefa Altman Z''",
        "median": "Mediana",
        "basis": "Podstawa korekty",
        "rep": "rap.",
        "la": "bez MSSF 16",
        "roic": "ROIC",
        "tax_b": "Obciążenie podatkowe",
        "int_b": "Obciążenie odsetkowe",
        "ebit_m": "Marża EBIT",
        "turn": "Rotacja aktywów",
        "mult": "Mnożnik kapitałowy",
        "roe_dp": "ROE (DuPont)",
        "beta": "Beta",
        "ke": "Koszt kapitału własnego",
        "kd": "Koszt długu (przed podatkiem)",
        "we": "Udział kapitału własnego",
        "wacc": "WACC",
        "spread": "ROIC − WACC",
        "bank": "Bank",
        "nim": "NIM",
        "ci": "Koszty / dochody",
        "cor": "Koszt ryzyka",
        "ltd": "Kredyty / depozyty",
        "tier1": "Tier 1",
        "type": "Rodzaj",
        "insurer": "Ubezpieczyciel",
        "debt_collector": "Windykacja",
        "combined": "Wskaźnik mieszany",
        "solvency": "Solvency II",
        "nd_cash": "Dług netto / gotówkowa EBITDA",
        "signals": "Sygnały",
        "parameter": "Parametr",
        "value": "Wartość",
        "note": "Źródło / uwagi",
        "metric": "Wskaźnik",
        "formula": "Definicja",
        "check": "Test",
        "severity": "Waga",
        "count": "Liczba",
        "meaning": "Znaczenie",
        "takeaway": "Najważniejsze",
        "safe": "bezpieczna",
        "grey": "szara",
        "distress": "zagrożenia",
        "n/a": "b.d.",
        "k_roe": "Mediana ROE, spółki niefinansowe",
        "k_ebitda": "Mediana marży EBITDA",
        "k_nd": "Mediana dług netto / EBITDA",
        "k_fin": "Mediana ROE, instytucje finansowe",
        "k_spread": "Spółki z ROIC powyżej WACC",
        "k_sub_prev": "{fy_prev}: {roe_med_prev}",
        "k_sub_la": "bez MSSF 16: {ebitda_margin_med_la}",
        "k_sub_nd": "bez MSSF 16: {net_debt_to_ebitda_med_la}",
        "k_sub_fin": "banki: {bank_roe_med}",
        "k_sub_spread": "mediana różnicy {roic_minus_wacc_med}",
        "fy": "rok",
        "s_distress": "Altman: zagrożenie",
        "s_leverage": "DN/EBITDA > 3x",
        "s_cover": "Pokrycie < 3x",
        "s_liquidity": "Płynność < 1",
        "s_fcf": "FCF < 0",
        "s_loss": "ROE < 0 lub n/m",
        "s_value": "ROIC < WACC",
        "src_market": "GPW Benchmark (udziały w indeksie), Yahoo Finance (notowania); "
        "dane do {data_through}.",
        "src_macro": "NBP, Eurostat (rentowność 10-letnich obligacji, HICP, PKB); dane do {data_through}.",
    },
}

BASIS = {
    "en": {
        "reported": "–",
        "cf_lease_payments_proxy": "CF lease-payment proxy",
        "ias17_period": "IAS 17 period",
        "debt_includes_leases": "leases inside debt",
        "missing_lease_payments": "lease payments missing",
    },
    "pl": {
        "reported": "–",
        "cf_lease_payments_proxy": "przybliżenie spłatami (CF)",
        "ias17_period": "okres MSR 17",
        "debt_includes_leases": "leasing w długu",
        "missing_lease_payments": "brak spłat leasingu",
    },
}

FORMULAS = {
    "en": [
        ("EBITDA", "Operating profit + depreciation and amortisation"),
        ("Net debt", "Borrowings (plus lease liabilities in the Reported variant) − cash"),
        ("FCF", "Cash flow from operations − capex (− lease repayments in the Lease-adjusted variant)"),
        ("ROE", "Net income to owners / equity to owners (year end); n/m on thin equity or |ROE| > 100%"),
        ("ROIC", "EBIT × (1 − CIT rate) / (total equity + net debt)"),
        ("WACC", "Equity weight × (rf + beta × ERP) + debt weight × cost of debt × (1 − CIT rate)"),
        (
            "DuPont (5 factors)",
            "Tax burden × interest burden × EBIT margin × asset turnover × equity multiplier",
        ),
        ("Interest cover", "EBIT / finance costs"),
        ("Current ratio", "Current assets / current liabilities"),
        ("Altman Z''", "6.56·(CA − CL)/TA + 3.26·RE/TA + 6.72·EBIT/TA + 1.05·equity/liabilities"),
        ("NIM", "(Interest income − interest expense) / average total assets"),
        ("Cost / income", "Operating expenses / (net interest + net fee income)"),
        ("Cost of risk", "Credit impairment charges / average customer loans"),
    ],
    "pl": [
        ("EBITDA", "Zysk operacyjny + amortyzacja"),
        (
            "Dług netto",
            "Kredyty i obligacje (w wariancie raportowanym także zobowiązania leasingowe) − gotówka",
        ),
        ("FCF", "Przepływy operacyjne − nakłady inwestycyjne (− spłaty leasingu w wariancie bez MSSF 16)"),
        (
            "ROE",
            "Zysk netto akcjonariuszy jednostki dominującej / ich kapitał (koniec roku); "
            "n/m przy cienkim kapitale "
            "lub |ROE| > 100%",
        ),
        ("ROIC", "EBIT × (1 − stawka CIT) / (kapitał własny + dług netto)"),
        ("WACC", "Udział kapitału × (rf + beta × ERP) + udział długu × koszt długu × (1 − stawka CIT)"),
        (
            "DuPont (5 czynników)",
            "Obciążenie podatkowe × obciążenie odsetkowe × marża EBIT × rotacja aktywów × mnożnik kapitałowy",
        ),
        ("Pokrycie odsetek", "EBIT / koszty finansowe"),
        ("Płynność bieżąca", "Aktywa obrotowe / zobowiązania krótkoterminowe"),
        ("Altman Z''", "6,56·(AO − ZK)/A + 3,26·ZZ/A + 6,72·EBIT/A + 1,05·KW/Z"),
        ("NIM", "(Przychody odsetkowe − koszty odsetkowe) / średnie aktywa"),
        ("Koszty / dochody", "Koszty działania / (wynik odsetkowy + wynik prowizyjny)"),
        ("Koszt ryzyka", "Odpisy z tytułu ryzyka kredytowego / średnie kredyty dla klientów"),
    ],
}

DQ_MEANING = {
    "en": {
        "missing_fundamentals": "A company-year lacks items needed for a ratio; the ratio is left blank.",
        "ltm_incomplete": "The last-twelve-months view misses an interim item.",
        "tax_reconciliation": "Net income differs from pre-tax profit less tax "
        "(minorities, discontinued ops).",
        "source_mix": "A company's history combines ESEF tags with hand-typed PDF figures.",
    },
    "pl": {
        "missing_fundamentals": "W danym roku brakuje pozycji potrzebnych do wskaźnika; pole zostaje puste.",
        "ltm_incomplete": "W ujęciu ostatnich dwunastu miesięcy brakuje pozycji śródrocznej.",
        "tax_reconciliation": "Zysk netto różni się od zysku przed opodatkowaniem minus podatek (udziały "
        "niekontrolujące, działalność zaniechana).",
        "source_mix": "Historia spółki łączy znaczniki ESEF z danymi przepisanymi z PDF.",
    },
}


# --- low-level XML helpers --------------------------------------------------------------------------


def _set_font(rpr_owner: Any, name: str) -> None:
    """Pin all four font slots (python-docx sets only two; theme fonts would win otherwise)."""
    rpr = rpr_owner.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn(f"w:{attr}"), None)
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn(f"w:{attr}"), name)


def _shade(cell: _Cell, fill: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shd)


def _borders(target: Any, spec: dict[str, tuple[str, int]], tag: str = "w:tcBorders") -> None:
    """spec: edge -> (hex colour, size in eighths of a point); 'nil' colour removes the edge."""
    pr = target.get_or_add_tcPr() if tag == "w:tcBorders" else target
    el = OxmlElement(tag)
    for edge, (color, size) in spec.items():
        b = OxmlElement(f"w:{edge}")
        b.set(qn("w:val"), "nil" if color == "nil" else "single")
        if color != "nil":
            b.set(qn("w:sz"), str(size))
            b.set(qn("w:color"), color)
        el.append(b)
    pr.append(el)


def _para_border(p: Paragraph, edge: str, color: str, size: int, space: int = 4) -> None:
    ppr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    b = OxmlElement(f"w:{edge}")
    for k, v in (("val", "single"), ("sz", str(size)), ("space", str(space)), ("color", color)):
        b.set(qn(f"w:{k}"), v)
    bdr.append(b)
    ppr.append(bdr)


def _field(p: Paragraph, instr: str, placeholder: str = "") -> None:
    def fld(kind: str) -> None:
        r = p.add_run()._r
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), kind)
        r.append(el)

    fld("begin")
    instr_run = p.add_run()._r
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    instr_run.append(it)
    fld("separate")
    p.add_run(placeholder)
    fld("end")


def _page_break(doc: Any) -> None:
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def _cell_margins(table: Table, top: int = 40, bottom: int = 40, left: int = 80, right: int = 80) -> None:
    tblpr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for edge, v in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    tblpr.append(mar)


def _no_table_borders(table: Table) -> None:
    edges = ("top", "left", "bottom", "right", "insideH", "insideV")
    _borders(table._tbl.tblPr, {e: ("nil", 0) for e in edges}, "w:tblBorders")


# --- document scaffolding ---------------------------------------------------------------------------


class Report:
    def __init__(self, lang: str, meta: dict[str, str], values: dict[str, str]) -> None:
        self.lang, self.meta, self.values = lang, meta, values
        self.doc = Document()
        self.n_fig = self.n_tab = 0
        self.h = [0, 0, 0]
        self._styles()

    def fill(self, text: str) -> str:
        return PLACEHOLDER.sub(lambda m: self.values[m[1]], text)

    def _styles(self) -> None:
        st = self.doc.styles
        normal = st["Normal"]
        normal.font.size, normal.font.color.rgb = Pt(10), INK
        _set_font(normal.element, FONT)
        pf = normal.paragraph_format
        pf.space_after, pf.line_spacing = Pt(6), 1.2
        for name, size, before, after in (
            ("Heading 1", 20, 0, 14),
            ("Heading 2", 13.5, 16, 6),
            ("Heading 3", 11, 12, 4),
        ):
            s = st[name]
            s.font.size, s.font.bold, s.font.italic, s.font.color.rgb = Pt(size), False, False, INK
            _set_font(s.element, FONT_SEMI)
            s.paragraph_format.space_before, s.paragraph_format.space_after = Pt(before), Pt(after)
            s.paragraph_format.keep_with_next = True
        lb = st["List Bullet"]
        _set_font(lb.element, FONT)
        lb.paragraph_format.space_after = Pt(3)
        sec = self.doc.sections[0]
        sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
        sec.left_margin = sec.right_margin = Cm(2.2)
        sec.top_margin, sec.bottom_margin = Cm(2.3), Cm(2.0)
        sec.header_distance, sec.footer_distance = Cm(1.1), Cm(1.0)

    def para(
        self,
        text: str = "",
        size: float | None = None,
        color: RGBColor | None = None,
        bold: bool = False,
        align: Any = None,
        after: float | None = None,
        before: float | None = None,
        font: str | None = None,
        style: str | None = None,
    ) -> Paragraph:
        p = self.doc.add_paragraph(style=style)
        if text:
            self.runs(p, text, size=size, color=color, bold=bold, font=font)
        if align is not None:
            p.alignment = align
        if after is not None:
            p.paragraph_format.space_after = Pt(after)
        if before is not None:
            p.paragraph_format.space_before = Pt(before)
        return p

    def runs(
        self,
        p: Paragraph,
        text: str,
        size: float | None = None,
        color: RGBColor | None = None,
        bold: bool = False,
        font: str | None = None,
    ) -> None:
        """Add text with **bold** spans and filled placeholders."""
        for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", self.fill(text))):
            if not part:
                continue
            r = p.add_run(part)
            r.bold = bold or i % 2 == 1
            if size:
                r.font.size = Pt(size)
            if color is not None:
                r.font.color.rgb = color
            if font:
                _set_font(r._r, font)

    # --- cover, contents, running header/footer

    def cover(self) -> None:
        m = self.meta
        self.para(before=90)
        self.para(self.fill(m["eyebrow"]).upper(), size=9.5, color=INDIGO, font=FONT_SEMI, after=10)
        p = self.para(m["title"], size=34, font=FONT_SEMI, after=6)
        p.paragraph_format.line_spacing = 1.0
        p = self.para(m["subtitle"], size=13, color=MUTED, after=28)
        _para_border(p, "bottom", "4F46E5", 18, space=14)
        self.para(m["author"], size=11.5, font=FONT_SEMI, after=2, before=12)
        self.para(m["author_links"], size=9.5, color=MUTED, after=2)
        self.para(m["date_line"], size=9.5, color=MUTED, after=0)
        self.para(before=170)
        self.para(m["disclaimer_title"], size=8.5, font=FONT_SEMI, color=MUTED, after=2)
        self.para(m["disclaimer"], size=8, color=MUTED, after=0)
        _page_break(self.doc)
        self.para(m["toc"], size=20, font=FONT_SEMI, after=14)
        _field(self.para(), 'TOC \\o "1-2" \\h \\z \\u', "…")

    def header_footer(self) -> None:
        sec = self.doc.sections[0]
        sec.different_first_page_header_footer = True
        hp = sec.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        self.runs(hp, self.meta["header"], size=8, color=MUTED)
        _para_border(hp, "bottom", RULE, 6, space=4)
        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = fp.add_run(f"{self.meta['page']} ")
        r.font.size, r.font.color.rgb = Pt(8), MUTED
        before = len(fp.runs)
        _field(fp, "PAGE", "1")
        for r in fp.runs[before:]:
            r.font.size, r.font.color.rgb = Pt(8), MUTED

    # --- body blocks

    def heading(self, level: int, text: str) -> None:
        self.h[level - 1] += 1
        self.h[level:] = [0] * (3 - level)
        number = ".".join(str(n) for n in self.h[:level])
        p = self.doc.add_paragraph(style=f"Heading {level}")
        r = p.add_run(f"{number}  ")
        r.font.color.rgb = INDIGO
        self.runs(p, text)

    def callout(self, text: str) -> None:
        t = self.doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        _no_table_borders(t)
        _cell_margins(t, 120, 120, 200, 200)
        c = t.cell(0, 0)
        _shade(c, INDIGO_50)
        _borders(c._tc, {"left": ("4F46E5", 24)})
        p = c.paragraphs[0]
        self.runs(p, L[self.lang]["takeaway"].upper(), size=8, color=INDIGO, font=FONT_SEMI)
        p.paragraph_format.space_after = Pt(2)
        p2 = c.add_paragraph()
        self.runs(p2, text, size=10.5)
        p2.paragraph_format.space_after = Pt(0)
        self.para(after=2)

    def caption(self, kind: str, text: str) -> None:
        label = self.meta["figure" if kind == "figure" else "table"]
        n = self.n_fig if kind == "figure" else self.n_tab
        p = self.para(before=8, after=4)
        r = p.add_run(f"{label} {n}  ")
        r.bold, r.font.size, r.font.color.rgb = True, Pt(9), INDIGO
        self.runs(p, text, size=9, bold=True)
        p.paragraph_format.keep_with_next = True

    def source(self, text: str | None = None) -> None:
        p = self.para(after=10)
        self.runs(p, f"{self.meta['source']}: {text or self.meta['source_default']}", size=7.5, color=MUTED)

    def figure(self, path: Path, caption: str, source: str | None) -> None:
        self.n_fig += 1
        self.caption("figure", caption)
        from docx.image.image import Image

        img = Image.from_file(str(path))
        width = min(MAX_FIG_IN, img.px_width / report_charts.DPI)
        p = self.para(align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
        p.add_run().add_picture(str(path), width=Inches(width))
        p.paragraph_format.keep_with_next = True
        self.source(source)

    def table(self, spec: "TableSpec", caption: str) -> None:
        self.n_tab += 1
        self.caption("table", caption)
        header, rows, num_cols, bold_rows, widths = spec
        t = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        _no_table_borders(t)
        _cell_margins(t, 30, 30, 60, 60)
        total = Inches(MAX_FIG_IN + 0.2)
        col_w = [Emu(int(total * w / sum(widths))) for w in widths]
        for i, row in enumerate([header, *rows]):
            tr = t.rows[i]._tr
            trpr = tr.get_or_add_trPr()
            trpr.append(OxmlElement("w:cantSplit"))
            if i == 0:
                trpr.append(OxmlElement("w:tblHeader"))
            for j, value in enumerate(row):
                c = t.cell(i, j)
                c.width = col_w[j]
                p = c.paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.keep_with_next = i < len(
                    rows
                )  # keeps short tables whole, with their caption
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j in num_cols else WD_ALIGN_PARAGRAPH.LEFT
                signal = value == "●"
                r = p.add_run(value)
                r.font.size = Pt(8)
                if i == 0:
                    _shade(c, "4F46E5")
                    r.font.color.rgb, r.bold = RGBColor(0xFF, 0xFF, 0xFF), True
                    _set_font(r._r, FONT_SEMI)
                else:
                    if i % 2 == 0:
                        _shade(c, PAPER)
                    r.bold = (i - 1) in bold_rows
                    if signal:
                        r.font.color.rgb = RED
                    _borders(c._tc, {"bottom": (RULE, 4)})
        self.source()

    def kpis(self, values: dict[str, str]) -> None:
        lab = L[self.lang]
        tiles = [
            (values["roe_med"], lab["k_roe"], lab["k_sub_prev"]),
            (values["ebitda_margin_med"], lab["k_ebitda"], lab["k_sub_la"]),
            (values["net_debt_to_ebitda_med"], lab["k_nd"], lab["k_sub_nd"]),
            (values["fin_roe_med"], lab["k_fin"], lab["k_sub_fin"]),
            (
                f"{values['n_roic_above_wacc']} / {values['n_roic_spread']}",
                lab["k_spread"],
                lab["k_sub_spread"],
            ),
        ]
        t = self.doc.add_table(rows=1, cols=len(tiles))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        _no_table_borders(t)
        _cell_margins(t, 110, 110, 110, 110)
        for j, (value, label, sub) in enumerate(tiles):
            c = t.cell(0, j)
            c.width = Inches((MAX_FIG_IN + 0.2) / len(tiles))
            _shade(c, PAPER)
            _borders(c._tc, {"top": ("4F46E5", 18), "left": ("FFFFFF", 24), "right": ("FFFFFF", 24)})
            p = c.paragraphs[0]
            self.runs(p, value, size=18, color=INDIGO, font=FONT_SEMI)
            p.paragraph_format.space_after = Pt(2)
            p2 = c.add_paragraph()
            self.runs(p2, label, size=8, font=FONT_SEMI)
            p2.paragraph_format.space_after = Pt(2)
            p2.paragraph_format.line_spacing = 1.0
            p3 = c.add_paragraph()
            self.runs(p3, sub, size=7.5, color=MUTED)
            p3.paragraph_format.space_after = Pt(0)
        self.para(after=4)


# --- tables from data -------------------------------------------------------------------------------

TableSpec = tuple[list[str], list[list[str]], set[int], set[int], list[float]]


def _f(v: Any, kind: str, lang: str) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "–"
    return fmt(v, kind, lang)


def _corp(t: T, lang: str, variant: str = "reported") -> pd.DataFrame:
    return report_facts.corp_year(t, report_facts.last_fy(t), variant).dropna(subset=["ebitda"])


def market_table(t: T, lang: str) -> TableSpec:
    lab = L[lang]
    w = report_facts.index_weights(t)
    ms = t["market_summary"].assign(ticker=lambda d: d.symbol.str.removesuffix(".WA")).set_index("ticker")
    rows = [
        [
            DISPLAY[str(r.ticker)],
            lab[str(r.track)],
            _f(r.weight, "pct", lang),
            _f(ms.return_ytd.get(r.ticker), "pct", lang),
            _f(ms.return_1y.get(r.ticker), "pct", lang),
        ]
        for r in w.itertuples()
    ]
    return (
        [lab["company"], lab["track"], lab["weight"], lab["ytd"], lab["r1y"]],
        rows,
        {2, 3, 4},
        set(),
        [3, 2, 2, 1.6, 1.6],
    )


def _median_row(lang: str, cols: list[tuple[pd.Series, str]], lead: int = 1) -> list[str]:
    return [L[lang]["median"]] + [""] * (lead - 1) + [_f(report_facts.median(s), k, lang) for s, k in cols]


def corp_table(t: T, lang: str) -> TableSpec:
    lab = L[lang]
    c, la = (
        _corp(t, lang),
        report_facts.corp_year(t, report_facts.last_fy(t), "lease_adjusted").set_index("ticker"),
    )
    nm = t["corporate_metrics"].query("fiscal_year == @report_facts.last_fy(@t) and variant == 'reported'")
    nm_set = set(nm.loc[nm.roe_flag == "n/m", "ticker"])
    rows: list[list[str]] = []
    for r in c.itertuples():
        roe = "n/m" if r.ticker in nm_set else _f(r.roe, "pct", lang)
        rows.append(
            [
                str(r.name),
                roe,
                _f(r.ebitda_margin, "pct", lang),
                _f(r.net_debt_to_ebitda, "x", lang),
                _f(la.net_debt_to_ebitda.get(r.ticker), "x", lang),
                _f(r.interest_cover, "x", lang),
                _f(r.current_ratio, "x", lang),
                lab.get(str(r.altman_zone), "–"),
            ]
        )
    rows.append(
        [
            *_median_row(
                lang,
                [
                    (c.roe, "pct"),
                    (c.ebitda_margin, "pct"),
                    (c.net_debt_to_ebitda, "x"),
                    (la.net_debt_to_ebitda, "x"),
                    (c.interest_cover, "x"),
                    (c.current_ratio, "x"),
                ],
            ),
            "",
        ]
    )
    header = [
        lab["company"],
        lab["roe"],
        lab["ebitda_m"],
        lab["nd_r"],
        lab["nd_la"],
        lab["cover"],
        lab["cr"],
        lab["zone"],
    ]
    return header, rows, set(range(1, 7)), {len(rows) - 1}, [2.4, 1.3, 1.5, 1.5, 1.7, 1.4, 1.4, 1.4]


def ifrs16_table(t: T, lang: str) -> TableSpec:
    lab = L[lang]
    c, la = (
        _corp(t, lang),
        report_facts.corp_year(t, report_facts.last_fy(t), "lease_adjusted").set_index("ticker"),
    )
    rows: list[list[str]] = []
    for r in c.itertuples():
        x = la.loc[str(r.ticker)]
        rows.append(
            [
                str(r.name),
                BASIS[lang].get(str(x.lease_basis), str(x.lease_basis)),
                _f(r.ebitda_margin, "pct", lang),
                _f(x.ebitda_margin, "pct", lang),
                _f(r.net_debt_to_ebitda, "x", lang),
                _f(x.net_debt_to_ebitda, "x", lang),
                _f(r.roic, "pct", lang),
                _f(x.roic, "pct", lang),
            ]
        )
    rep, adj = lab["rep"], lab["la"]
    header = [
        lab["company"],
        lab["basis"],
        f"{lab['ebitda_m']} {rep}",
        f"{lab['ebitda_m']} {adj}",
        f"ND/EBITDA {rep}" if lang == "en" else f"DN/EBITDA {rep}",
        f"ND/EBITDA {adj}" if lang == "en" else f"DN/EBITDA {adj}",
        f"ROIC {rep}",
        f"ROIC {adj}",
    ]
    return header, rows, set(range(2, 8)), set(), [2.1, 2.4, 1.4, 1.4, 1.4, 1.4, 1.2, 1.2]


def dupont_table(t: T, lang: str) -> TableSpec:
    lab = L[lang]
    c = _corp(t, lang)
    c.loc[c.roe_flag == "n/m", "dupont_roe"] = (
        math.nan
    )  # same n/m rule as ROE: shown as n/m, out of the median
    cols = [
        ("dupont_tax_burden", "num"),
        ("dupont_interest_burden", "num"),
        ("dupont_ebit_margin", "pct"),
        ("dupont_asset_turnover", "x"),
        ("dupont_equity_multiplier", "x"),
        ("dupont_roe", "pct"),
    ]
    rows = [[str(r["name"])] + [_f(r[k], kind, lang) for k, kind in cols] for _, r in c.iterrows()]
    for row, flag in zip(rows, c.roe_flag, strict=True):
        if flag == "n/m":
            row[-1] = "n/m"
    rows.append(_median_row(lang, [(c[k], kind) for k, kind in cols]))
    header = [
        lab["company"],
        lab["tax_b"],
        lab["int_b"],
        lab["ebit_m"],
        lab["turn"],
        lab["mult"],
        lab["roe_dp"],
    ]
    return header, rows, set(range(1, 7)), {len(rows) - 1}, [2.4, 1.5, 1.5, 1.4, 1.4, 1.5, 1.4]


def wacc_table(t: T, lang: str) -> TableSpec:
    lab = L[lang]
    c = _corp(t, lang)
    cols = [
        ("beta", "num"),
        ("cost_of_equity", "pct"),
        ("cost_of_debt_pre_tax", "pct"),
        ("weight_equity", "pct"),
        ("wacc", "pct"),
        ("roic", "pct"),
        ("roic_minus_wacc", "pp"),
    ]
    w = (
        t["wacc"]
        .query("fiscal_year == @report_facts.last_fy(@t) and variant == 'reported'")
        .set_index("ticker")
    )
    c = c.join(w[["beta", "cost_of_equity", "cost_of_debt_pre_tax", "weight_equity"]], on="ticker")
    rows = [[str(r["name"])] + [_f(r[k], kind, lang) for k, kind in cols] for _, r in c.iterrows()]
    rows.append(_median_row(lang, [(c[k], kind) for k, kind in cols]))
    header = [
        lab["company"],
        lab["beta"],
        lab["ke"],
        lab["kd"],
        lab["we"],
        lab["wacc"],
        lab["roic"],
        lab["spread"],
    ]
    return header, rows, set(range(1, 8)), {len(rows) - 1}, [2.2, 1.0, 1.5, 1.6, 1.5, 1.2, 1.2, 1.5]


def bank_table(t: T, lang: str) -> TableSpec:
    lab = L[lang]
    b = report_facts.fin_year(t, report_facts.last_fy(t)).query("subtrack == 'bank'")
    cols = [
        ("roe", "pct"),
        ("nim", "pct"),
        ("cost_income", "pct"),
        ("cost_of_risk", "pct2"),
        ("loans_to_deposits", "pct"),
        ("tier1_ratio", "pct"),
    ]
    rows = [[str(r["name"])] + [_f(r[k], kind, lang) for k, kind in cols] for _, r in b.iterrows()]
    rows.append(_median_row(lang, [(b[k], kind) for k, kind in cols]))
    header = [lab["bank"], lab["roe"], lab["nim"], lab["ci"], lab["cor"], lab["ltd"], lab["tier1"]]
    return header, rows, set(range(1, 7)), {len(rows) - 1}, [2.4, 1.2, 1.2, 1.4, 1.4, 1.5, 1.2]


def nonbank_table(t: T, lang: str) -> TableSpec:
    lab = L[lang]
    f = report_facts.fin_year(t, report_facts.last_fy(t)).query("subtrack != 'bank'")
    rows = [
        [
            r["name"],
            lab[str(r["subtrack"])],
            _f(r["roe"], "pct", lang),
            _f(r["combined_ratio"], "pct", lang),
            _f(r["solvency2_ratio"], "pct", lang),
            _f(r["net_debt_to_cash_ebitda"], "x", lang),
        ]
        for _, r in f.iterrows()
    ]
    header = [lab["company"], lab["type"], lab["roe"], lab["combined"], lab["solvency"], lab["nd_cash"]]
    return header, rows, {2, 3, 4, 5}, set(), [1.6, 1.6, 1.1, 1.6, 1.4, 2.0]


def ew_table(t: T, lang: str) -> TableSpec:
    lab = L[lang]
    ew = report_facts.early_warning(t, report_facts.last_fy(t)).sort_values(
        ["signals", "name"], ascending=[False, True]
    )
    rows = [
        [str(r["name"])] + ["●" if r[s] else "" for s in EW_SIGNALS] + [str(int(r["signals"]))]
        for _, r in ew.iterrows()
    ]
    header = [lab["company"]] + [lab[f"s_{s}"] for s in EW_SIGNALS] + [lab["signals"]]
    return header, rows, set(range(1, 9)), set(), [2.0, 1.2, 1.2, 1.1, 1.2, 0.9, 1.2, 1.2, 0.9]


def assumptions_table(t: T, lang: str, a: dict[str, float], v: dict[str, str]) -> TableSpec:
    lab = L[lang]
    en = lang == "en"
    tax = _f(a["tax_rate_pl"], "pct", lang)
    spread = f"{int(a['credit_spread_bps'])} {'bp' if en else 'pb'}"
    rows = [
        [
            "rf",
            v["rf"],
            "Poland 10Y bond yield, annual average (Eurostat)"
            if en
            else "Rentowność 10-letnich obligacji, średnia roczna (Eurostat)",
        ],
        [
            "ERP",
            v["erp"],
            "Damodaran, Poland (seed table, updated yearly)"
            if en
            else "Damodaran, Polska (tabela seed, aktualizacja raz w roku)",
        ],
        [
            "Beta",
            f"{v['beta_min']} – {v['beta_max']}",
            "5-year weekly vs Beta ETF WIG20TR, one value per company"
            if en
            else "5 lat, dane tygodniowe vs Beta ETF WIG20TR, jedna wartość na spółkę",
        ],
        [
            "Kd" if en else "Koszt długu",
            v["cost_of_debt"],
            f"NBP reference rate, annual average + {spread}"
            if en
            else f"Stopa referencyjna NBP, średnia roczna + {spread}",
        ],
        [
            "CIT",
            tax,
            "Statutory Polish rate (NOPAT, tax shield)"
            if en
            else "Stawka ustawowa (NOPAT, tarcza podatkowa)",
        ],
        [
            "Weights" if en else "Wagi",
            "–",
            "Book equity vs positive net debt" if en else "Księgowy kapitał własny vs dodatni dług netto",
        ],
    ]
    return [lab["parameter"], lab["value"], lab["note"]], rows, {1}, set(), [1.6, 1.4, 5.0]


def formulas_table(lang: str) -> TableSpec:
    lab = L[lang]
    rows = [[m, d] for m, d in FORMULAS[lang]]
    return [lab["metric"], lab["formula"]], rows, set(), set(), [1.8, 6.2]


def dq_table(t: T, lang: str) -> TableSpec:
    lab = L[lang]
    dq = t["data_quality"].groupby(["check", "severity"]).size().rename("n").reset_index()
    order = {"error": 0, "warning": 1, "info": 2}
    dq = dq.sort_values(["severity", "check"], key=lambda s: s.map(order) if s.name == "severity" else s)
    sev = {
        "en": {"error": "error", "warning": "warning", "info": "info"},
        "pl": {"error": "błąd", "warning": "ostrzeżenie", "info": "informacja"},
    }[lang]
    rows = [
        [str(r.check), sev[str(r.severity)], str(r.n), DQ_MEANING[lang].get(str(r.check), "")]
        for r in dq.itertuples()
    ]
    return (
        [lab["check"], lab["severity"], lab["count"], lab["meaning"]],
        rows,
        {2},
        set(),
        [2.0, 1.3, 0.8, 4.6],
    )


def appendix_la_table(t: T, lang: str) -> TableSpec:
    lab = L[lang]
    fy = report_facts.last_fy(t)
    # same companies as the reported tables, with blanks where the adjustment fails
    c = report_facts.corp_year(t, fy, "lease_adjusted")
    c = c[c.ticker.isin(_corp(t, lang).ticker)]
    cols = [
        ("roe", "pct"),
        ("ebitda_margin", "pct"),
        ("net_debt_to_ebitda", "x"),
        ("interest_cover", "x"),
        ("roic", "pct"),
        ("wacc", "pct"),
        ("roic_minus_wacc", "pp"),
        ("altman_z2", "num"),
    ]
    rows = [[str(r["name"])] + [_f(r[k], kind, lang) for k, kind in cols] for _, r in c.iterrows()]
    rows.append(_median_row(lang, [(c[k], kind) for k, kind in cols]))
    header = [
        lab["company"],
        lab["roe"],
        lab["ebitda_m"],
        "ND/EBITDA" if lang == "en" else "DN/EBITDA",
        lab["cover"],
        lab["roic"],
        lab["wacc"],
        lab["spread"],
        "Altman Z''",
    ]
    return header, rows, set(range(1, 9)), {len(rows) - 1}, [2.1, 1.1, 1.3, 1.3, 1.3, 1.1, 1.1, 1.4, 1.2]


def excel_assumptions(path: Path = report_facts.EXCEL_MASTER) -> dict[str, float]:
    import openpyxl

    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = {
        str(r[0]): float(r[1])
        for r in wb["Assumptions"].iter_rows(min_row=2, max_col=2, values_only=True)
        if r[0] and isinstance(r[1], (int, float))
    }
    wb.close()
    return out


def table_builders(
    t: T, a: dict[str, float], values: dict[str, str], lang: str
) -> dict[str, Callable[[], TableSpec]]:
    return {
        "market_table": lambda: market_table(t, lang),
        "corp_table": lambda: corp_table(t, lang),
        "ifrs16_table": lambda: ifrs16_table(t, lang),
        "dupont_table": lambda: dupont_table(t, lang),
        "wacc_table": lambda: wacc_table(t, lang),
        "bank_table": lambda: bank_table(t, lang),
        "nonbank_table": lambda: nonbank_table(t, lang),
        "ew_table": lambda: ew_table(t, lang),
        "assumptions_table": lambda: assumptions_table(t, lang, a, values),
        "formulas_table": lambda: formulas_table(lang),
        "dq_table": lambda: dq_table(t, lang),
        "appendix_la_table": lambda: appendix_la_table(t, lang),
    }


FIG_SOURCE = {
    "market_weights": "src_market",
    "market_ytd": "src_market",
    "market_cagr": "src_market",
    "macro_rates": "src_macro",
    "macro_gdp": "src_macro",
}


# --- assembly ---------------------------------------------------------------------------------------


def build(
    lang: str,
    t: T,
    facts: dict[str, Fact],
    charts: dict[str, Path],
    a: dict[str, float],
    out: Path,
    text_dir: Path = TEXT_DIR,
) -> Path:
    values = report_facts.formatted(facts, lang)
    meta, blocks = read_text(lang, text_dir)
    rep = Report(lang, meta, values)
    rep.cover()
    rep.header_footer()
    tables = table_builders(t, a, values, lang)
    _page_break(rep.doc)
    for b in blocks:
        _block(rep, b, tables, charts, values)
    rep.doc.core_properties.title = rep.fill(meta["title"])
    props = rep.doc.core_properties
    props.author = props.last_modified_by = meta["author"].split(" · ")[0]
    props.subject = rep.fill(meta["subtitle"])
    props.comments = rep.fill(meta["date_line"])  # replaces python-docx's template description
    props.created = props.modified = datetime.now()
    rep.doc.core_properties.language = "en-GB" if lang == "en" else "pl-PL"
    _language(rep, "en-GB" if lang == "en" else "pl-PL")
    rep.doc.save(str(out))
    return out


def _block(
    rep: Report,
    b: Block,
    tables: dict[str, Callable[[], TableSpec]],
    charts: dict[str, Path],
    values: dict[str, str],
) -> None:
    if b.kind in ("h1", "h2", "h3"):
        rep.heading(int(b.kind[1]), b.text)
    elif b.kind == "p":
        rep.para(b.text)
    elif b.kind == "bullet":
        rep.para(b.text, style="List Bullet")
    elif b.kind == "callout":
        rep.callout(b.text)
    elif b.kind == "note":
        p = rep.para(after=8)
        rep.runs(p, b.text, size=8, color=MUTED)
    elif b.kind == "figure":
        key = FIG_SOURCE.get(b.ref)
        rep.figure(charts[b.ref], b.text, rep.fill(L[rep.lang][key]) if key else None)
    elif b.kind == "table":
        rep.table(tables[b.ref](), b.text)
    elif b.kind == "kpis":
        rep.kpis(values)
    elif b.kind == "pagebreak":
        _page_break(rep.doc)


def _language(rep: Report, tag: str) -> None:
    """Proofing language on the default run style, so Word spell-checks in the right language."""
    rpr = rep.doc.styles["Normal"].element.get_or_add_rPr()
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), tag)
    rpr.append(lang)


def word_finish(docx_path: Path) -> Path:
    """Update the table of contents and page fields in Word, save, and export a PDF (Windows only)."""
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible, word.DisplayAlerts = False, 0
    pdf = docx_path.with_suffix(".pdf")
    try:
        doc = word.Documents.Open(str(docx_path.resolve()))
        try:
            doc.Fields.Update()
            for toc in doc.TablesOfContents:
                toc.Update()
            doc.Save()
            doc.ExportAsFixedFormat(str(pdf.resolve()), 17, IncludeDocProps=True)  # 17 = wdExportFormatPDF
        finally:
            doc.Close(False)
    finally:
        word.Quit()
        pythoncom.CoUninitialize()
    return pdf


def export(langs: tuple[str, ...] = ("en", "pl"), pdf: bool = True, out_dir: Path = OUT_DIR) -> list[Path]:
    t = report_facts.load_tables()
    report_facts.cross_check_excel(t)
    facts = report_facts.build_facts(t)
    a = excel_assumptions()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "facts.json").write_text(
        json.dumps(
            {k: {"value": str(f.value), "kind": f.kind} for k, f in facts.items()},
            indent=1,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    written = []
    for lang in langs:
        charts = report_charts.render_all(t, out_dir / "charts", lang)
        path = build(lang, t, facts, charts, a, out_dir / f"{FILES[lang]}.docx")
        written.append(path)
        if pdf:
            written.append(word_finish(path))
    return written
