"""DOCX reports: number formatting, the text contract, and an end-to-end build (when curated data exist)."""

import re
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from wig20_analytics.config import CURATED_DIR
from wig20_analytics.exporters import report_facts as rf
from wig20_analytics.exporters import report_text as rt

HAVE_DATA = (CURATED_DIR / "corporate_metrics.parquet").exists() and rf.EXCEL_MASTER.exists()
needs_data = pytest.mark.skipif(not HAVE_DATA, reason="needs data/curated and the Excel Master")


@pytest.mark.parametrize(
    ("value", "kind", "lang", "expected"),
    [
        (0.16969, "pct", "en", "17.0%"),
        (0.16969, "pct", "pl", "17,0%"),
        (-0.0841, "pct", "en", "−8.4%"),
        (0.0042, "pct2", "pl", "0,42%"),
        (0.6612, "x", "pl", "0,66x"),
        (0.0436, "pp", "en", "4.4 pp"),
        (0.0436, "pp", "pl", "4,4 p.p."),
        (1234.5, "num", "pl", "1 234,50"),
        (date(2026, 12, 18), "date", "pl", "18 grudnia 2026"),
        ("2026-11", "month", "pl", "listopad 2026"),
        ("2026-Q3", "quarter", "pl", "3. kw. 2026"),
        (float("nan"), "pct", "pl", "b.d."),
    ],
)
def test_fmt(value: object, kind: str, lang: str, expected: str) -> None:
    assert rf.fmt(value, kind, lang) == expected


SAMPLE = """---
title: T
---
# Summary

ROE was {roe_med} in 2025 under IFRS 16.

- one
- two

> takeaway

[[figure:fig_a]] Caption A

[[table:tab_a]] Caption T

~ note

[[kpis]]
"""


def test_parse_blocks_and_guard(tmp_path: Path) -> None:
    (tmp_path / "en.md").write_text(SAMPLE, encoding="utf-8")
    meta, blocks = rt.read_text("en", tmp_path)
    assert meta == {"title": "T"}
    kinds = [b.kind for b in blocks]
    assert kinds == ["h1", "p", "bullet", "bullet", "callout", "figure", "table", "note", "kpis"]
    assert rt.structure(blocks) == [("h1", ""), ("figure", "fig_a"), ("table", "tab_a"), ("kpis", "")]
    found = rt.problems(meta, blocks, {"roe_med"}, {"fig_a", "fig_b"}, {"tab_a"})
    assert "figure 'fig_b' never used" in found
    assert any("front matter misses 'subtitle'" in p for p in found)
    assert not any("hand-typed" in p for p in found)  # a year and IFRS 16 are allowed
    typed = rt.parse("Median ROE was 17% and {missing} rose.")
    found = rt.problems({}, typed, {"roe_med"}, set(), set())
    assert any("hand-typed digits" in p for p in found)
    assert "unknown fact {missing}" in found


@needs_data
def test_texts_pass_contract() -> None:
    assert rt.check() == []


@needs_data
def test_facts_tie_to_excel_master() -> None:
    t = rf.load_tables()
    assert rf.cross_check_excel(t) > 1000
    facts = rf.build_facts(t)
    # the n/m company is out of the median and the medians match the Power BI measures
    roe = rf.corp_year(t, rf.last_fy(t)).roe
    assert facts["n_corp_roe_fy"].value == roe.notna().sum()
    assert facts["roe_med"].value == pytest.approx(rf.median(roe))
    ew = rf.early_warning(t, rf.last_fy(t))
    assert facts["z_distress"].value == int(ew.distress.sum())


@needs_data
def test_build_docx(tmp_path: Path) -> None:
    from docx import Document

    from wig20_analytics.exporters import report_charts as rc
    from wig20_analytics.exporters import report_docx as rd

    t = rf.load_tables()
    facts = rf.build_facts(t)
    charts = rc.render_all(t, tmp_path / "charts", "pl")
    out = rd.build("pl", t, facts, charts, rd.excel_assumptions(), tmp_path / "r.docx")
    doc = Document(str(out))
    text = "\n".join(p.text for p in doc.paragraphs)
    cells = "\n".join(c.text for tb in doc.tables for row in tb.rows for c in row.cells)
    assert len(doc.inline_shapes) == len(rc.CHARTS)
    assert not re.search(r"\{[a-z0-9_]+\}", text + cells), "unfilled placeholder"
    values = rf.formatted(facts, "pl")
    assert values["roe_med"] in cells  # KPI tile carries the fact as formatted for Polish
    assert values["data_through"] in text


@needs_data
def test_named_claims_in_text_hold() -> None:
    """Company names typed into en.md / pl.md (rankings the placeholders do not cover) must match the data.

    The text was written for fiscal 2025. When a refresh moves a ranking, this test fails: update the prose.
    """
    t = rf.load_tables()
    fy = rf.last_fy(t)
    assert fy == 2025, "new fiscal year: review the named claims in report_text/*.md, then update this test"
    c = rf.corp_year(t, fy).dropna(subset=["ebitda"]).set_index("ticker")

    def top(col: str) -> object:
        return c[col].idxmax()

    def low(col: str) -> object:
        return c[col].idxmin()

    # health matrix and corporates
    assert top("current_ratio") == top("altman_z2") == top("ebitda_margin") == "CDR" and c.fcf["CDR"] < 0
    assert c.invested_capital["BDX"] < 0 and pd.isna(c.net_debt["PCO"])
    assert c.net_debt_to_ebitda.nlargest(2).index[1] == "LPP"
    beta = t["wacc"].query("fiscal_year == @fy and variant == 'reported'").set_index("ticker").beta
    assert beta.idxmax() == "LPP" and c.wacc["LPP"] < c.wacc.median()
    assert set(c.index[c.roic_minus_wacc < 0]) == {"KGH", "PKN", "PGE"} and c.roic_minus_wacc["TPE"] > 0
    assert (
        top("dupont_ebit_margin") == low("dupont_asset_turnover") == "CDR"
        and top("dupont_asset_turnover") == "DNP"
    )
    assert top("dupont_equity_multiplier") == "PCO" and c.dupont_ebit_margin["PGE"] < 0
    assert low("dupont_tax_burden") in {"PCO", "PKN"} and c.dupont_tax_burden.drop("PCO").idxmin() == "PKN"
    assert set(c.fcf_conversion.nlargest(2).index) == {"PCO", "PKN"}
    assert {"TPE", "PGE"} <= set(c.fcf_conversion.nsmallest(4).index)
    ew = rf.early_warning(t, fy).set_index("ticker")
    assert set(ew.index[ew.liquidity]) & {"DNP", "LPP", "PCO"} == {"DNP", "LPP", "PCO"}
    # ROE history
    roe = (
        t["corporate_metrics"]
        .query("variant == 'reported'")
        .pivot(index="fiscal_year", columns="ticker", values="roe")
    )
    assert roe.DNP.loc[2022:].is_monotonic_decreasing
    zones = t["corporate_metrics"].query("variant == 'reported' and altman_zone == 'distress'").fiscal_year
    counts = zones.value_counts()
    assert set(counts[counts == counts.max()].index) == {2019, 2020} and 2023 not in counts.index
    # financials
    corp_med = rf.corp_median_series(t, "roe")
    fin_med = t["financial_metrics"].groupby("fiscal_year").roe.median()
    assert set(fin_med.index[fin_med > corp_med]) == {fy - 1, fy}
    b = rf.fin_year(t, fy).query("subtrack == 'bank'").set_index("ticker")
    assert b.nim.idxmax() == "ALR" and b.nim.idxmin() == "MBK"
    assert (
        b.cost_income.idxmax() == "PEO" and b.cost_income.idxmin() == "EBP" and b.loans_to_deposits.max() < 1
    )
    fm = t["financial_metrics"].pivot(index="fiscal_year", columns="ticker", values="roe")
    assert (fm.loc[2020, ["ALR", "PKO"]] < 0).all() and (fm.loc[[2021, 2022], "MBK"] < 0).all()
    # market: ten-year returns
    cagr = rf.total_return_cagr(t).set_index("ticker").cagr
    etf = cagr.pop(rf.ETF)
    assert set(cagr.nlargest(3).index) == {"BFT", "CDR", "DNP"}
    assert set(cagr.index[cagr < etf]) == {"PGE", "PCO", "MDV", "ALE", "ALR", "KRU"}
