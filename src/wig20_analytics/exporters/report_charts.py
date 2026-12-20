"""Report charts: Vega-Lite specs built with Altair, rendered to 300 DPI PNG by vl-convert (EN and PL)."""

import math
from collections.abc import Callable
from pathlib import Path
from typing import Literal

import altair as alt
import pandas as pd

from wig20_analytics.exporters.report_facts import (
    DISPLAY,
    ETF,
    corp_median_series,
    corp_year,
    fin_year,
    fmt,
    index_weights,
    last_fy,
    macro_series,
    total_return_cagr,
)

T = dict[str, pd.DataFrame]

INDIGO, INDIGO_LIGHT, INK, MUTED, GRID = "#4F46E5", "#A5B4FC", "#1F2937", "#6B7280", "#E5E7EB"
SLATE, RED, GREEN, GREY = "#64748B", "#DC2626", "#16A34A", "#9CA3AF"
WIDTH = 600  # px at 96 DPI = 6.25 in, the text width of the A4 page
DPI = 300

# Axis titles and legend labels; chart titles live in the report captions.
L: dict[str, dict[str, str]] = {
    "en": {
        "year": "Fiscal year",
        "median_roe": "Median ROE",
        "corporates": "Corporates",
        "financials": "Financials",
        "weight": "Index weight",
        "corporate": "Corporate",
        "financial": "Financial",
        "track": "Track",
        "ytd": "Total return YTD",
        "cagr": "Annualised total return since 2016 (or listing)",
        "since_listing": "listed after 2016",
        "full": "full period",
        "period": "Period",
        "nd_ebitda": "Net debt / EBITDA",
        "reported": "Reported",
        "lease_adjusted": "Lease-adjusted",
        "variant": "Variant",
        "asset_turnover": "Asset turnover",
        "ebit_margin": "EBIT margin",
        "equity_multiplier": "Equity multiplier",
        "spread": "ROIC − WACC (pp)",
        "fcf_conv": "FCF / EBITDA",
        "roe": "ROE",
        "company": "Company",
        "median": "Median",
        "nim": "Net interest margin",
        "cost_income": "Cost / income",
        "companies": "Companies",
        "zone": "Altman Z'' zone",
        "safe": "Safe",
        "grey": "Grey",
        "distress": "Distress",
        "n/a": "Not available",
        "rate": "Rate",
        "series": "Series",
        "nbp": "NBP reference rate",
        "pl10y": "Poland 10Y bond yield",
        "hicp": "HICP inflation (y/y)",
        "gdp": "Real GDP growth (y/y)",
        "quarter": "Quarter",
        "metric": "Metric",
        "score": "Rank in peer group",
        "worse": "weaker",
        "better": "stronger",
        "status": "Status",
        "have": "Metrics available",
        "missing": "Gap",
        "not_listed": "Not listed",
        "interest_cover": "Interest cover",
        "current_ratio": "Current ratio",
        "altman": "Altman Z''",
        "roic_wacc": "ROIC − WACC",
        "ebitda_margin": "EBITDA margin",
        "benchmark": "Beta ETF WIG20TR",
    },
    "pl": {
        "year": "Rok obrotowy",
        "median_roe": "Mediana ROE",
        "corporates": "Spółki niefinansowe",
        "financials": "Instytucje finansowe",
        "weight": "Udział w indeksie",
        "corporate": "Niefinansowa",
        "financial": "Finansowa",
        "track": "Grupa",
        "ytd": "Stopa zwrotu od początku roku",
        "cagr": "Średnioroczna stopa zwrotu od 2016 r. (lub debiutu)",
        "since_listing": "debiut po 2016 r.",
        "full": "pełny okres",
        "period": "Okres",
        "nd_ebitda": "Dług netto / EBITDA",
        "reported": "Raportowane",
        "lease_adjusted": "Bez MSSF 16",
        "variant": "Wariant",
        "asset_turnover": "Rotacja aktywów",
        "ebit_margin": "Marża EBIT",
        "equity_multiplier": "Mnożnik kapitałowy",
        "spread": "ROIC − WACC (p.p.)",
        "fcf_conv": "FCF / EBITDA",
        "roe": "ROE",
        "company": "Spółka",
        "median": "Mediana",
        "nim": "Marża odsetkowa netto",
        "cost_income": "Koszty / dochody",
        "companies": "Liczba spółek",
        "zone": "Strefa Altman Z''",
        "safe": "Bezpieczna",
        "grey": "Szara",
        "distress": "Zagrożenia",
        "n/a": "Brak danych",
        "rate": "Stopa",
        "series": "Seria",
        "nbp": "Stopa referencyjna NBP",
        "pl10y": "Rentowność obligacji 10-letnich",
        "hicp": "Inflacja HICP (r/r)",
        "gdp": "Realny wzrost PKB (r/r)",
        "quarter": "Kwartał",
        "metric": "Wskaźnik",
        "score": "Pozycja w grupie",
        "worse": "słabiej",
        "better": "lepiej",
        "status": "Status",
        "have": "Dane dostępne",
        "missing": "Luka",
        "not_listed": "Przed debiutem",
        "interest_cover": "Pokrycie odsetek",
        "current_ratio": "Płynność bieżąca",
        "altman": "Altman Z''",
        "roic_wacc": "ROIC − WACC",
        "ebitda_margin": "Marża EBITDA",
        "benchmark": "Beta ETF WIG20TR",
    },
}


def theme() -> dict[str, object]:
    font = "Segoe UI"
    axis = {
        "labelColor": MUTED,
        "titleColor": INK,
        "labelFont": font,
        "titleFont": font,
        "labelFontSize": 11,
        "titleFontSize": 11,
        "titleFontWeight": 600,
        "gridColor": GRID,
        "domainColor": GRID,
        "tickColor": GRID,
    }
    return {
        "background": "#FFFFFF",
        "font": font,
        "view": {"stroke": None},
        "axis": axis,
        "legend": {
            "labelFont": font,
            "titleFont": font,
            "labelColor": INK,
            "titleColor": INK,
            "labelFontSize": 11,
            "titleFontSize": 11,
            "orient": "bottom",
            "direction": "horizontal",
        },
        "header": {"labelFont": font, "labelColor": INK, "labelFontSize": 11, "labelFontWeight": 600},
        "text": {"font": font, "color": INK},
    }


def _corp_order(d: pd.DataFrame, col: str, ascending: bool = False) -> list[str]:
    return list(d.sort_values(col, ascending=ascending).name)


# --- charts -----------------------------------------------------------------------------------------


def exec_roe_trend(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    corp = corp_median_series(t, "roe").rename(lab["corporates"])
    fin = t["financial_metrics"].groupby("fiscal_year").roe.median().rename(lab["financials"])
    d = pd.concat([corp, fin], axis=1).reset_index().melt("fiscal_year", var_name="group", value_name="roe")
    base = alt.Chart(d).encode(
        x=alt.X("fiscal_year:O", title=lab["year"], axis=alt.Axis(labelAngle=0)),
        y=alt.Y("roe:Q", title=lab["median_roe"], axis=alt.Axis(format=".0%")),
        color=alt.Color(
            "group:N",
            title=None,
            scale=alt.Scale(domain=[lab["corporates"], lab["financials"]], range=[INDIGO, SLATE]),
        ),
    )
    return (base.mark_line(strokeWidth=2.5) + base.mark_point(filled=True, size=45)).properties(
        width=WIDTH, height=260
    )


def market_weights(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    w = index_weights(t)
    w = w.assign(
        name=w.ticker.map(DISPLAY),
        track=w.track.map({"corporate": lab["corporate"], "financial": lab["financial"]}),
    )
    bars = alt.Chart(w).encode(
        y=alt.Y("name:N", sort=list(w.name), title=None),
        x=alt.X("weight:Q", title=lab["weight"], axis=alt.Axis(format=".0%")),
    )
    color = alt.Color(
        "track:N",
        title=lab["track"],
        scale=alt.Scale(domain=[lab["corporate"], lab["financial"]], range=[INDIGO, SLATE]),
    )
    text = bars.mark_text(align="left", dx=3, fontSize=10, color=INK).encode(
        text=alt.Text("weight:Q", format=".1%")
    )
    return (bars.mark_bar(height=13).encode(color=color) + text).properties(width=WIDTH - 140, height=360)


def market_ytd(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    ms = t["market_summary"].assign(ticker=lambda d: d.symbol.str.removesuffix(".WA"))
    etf = float(ms.loc[ms.ticker == ETF, "return_ytd"].iloc[0])
    d = ms[ms.ticker != ETF].assign(name=lambda x: x.ticker.map(DISPLAY), pos=lambda x: x.return_ytd >= 0)
    order = _corp_order(d, "return_ytd")
    base = alt.Chart(d).encode(
        y=alt.Y("name:N", sort=order, title=None),
        x=alt.X("return_ytd:Q", title=lab["ytd"], axis=alt.Axis(format=".0%"), scale=_padded(d.return_ytd)),
    )
    bars = base.mark_bar(height=13).encode(
        color=alt.Color("pos:N", scale=alt.Scale(domain=[True, False], range=[INDIGO, RED]), legend=None)
    )
    text = _value_labels(base, "return_ytd", ".0%")
    rule_df = pd.DataFrame({"x": [etf], "label": [f"{lab['benchmark']} {fmt(etf, 'pct', lang)}"]})
    rule = alt.Chart(rule_df).mark_rule(color=INK, strokeDash=[4, 3]).encode(x="x:Q")
    rule_text = (
        alt.Chart(rule_df)
        .mark_text(align="left", dx=4, dy=-6, fontSize=10, color=INK, baseline="bottom")
        .encode(x="x:Q", y=alt.value(0), text="label:N")
    )
    return (bars + text + rule + rule_text).properties(width=WIDTH - 140, height=360)


def market_cagr(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    d = total_return_cagr(t)
    d = d.assign(
        name=d.ticker.map(DISPLAY).fillna(lab["benchmark"]),
        period=d.late.map({True: lab["since_listing"], False: lab["full"]}),
    )
    d.loc[d.ticker == ETF, "period"] = lab["since_listing"]
    order = _corp_order(d, "cagr")
    base = alt.Chart(d).encode(
        y=alt.Y("name:N", sort=order, title=None),
        x=alt.X("cagr:Q", title=lab["cagr"], axis=alt.Axis(format=".0%"), scale=_padded(d.cagr)),
    )
    bars = base.mark_bar(height=12).encode(
        color=alt.Color(
            "period:N",
            title=lab["period"],
            scale=alt.Scale(domain=[lab["full"], lab["since_listing"]], range=[INDIGO, INDIGO_LIGHT]),
        ),
        stroke=alt.condition(alt.datum.ticker == ETF, alt.value(INK), alt.value(None)),
    )
    text = _value_labels(base, "cagr", ".1%")
    return (bars + text).properties(width=WIDTH - 140, height=380)


HEALTH = [  # (column, label key, higher is better)
    ("roe", "roe", True),
    ("ebitda_margin", "ebitda_margin", True),
    ("roic_minus_wacc", "roic_wacc", True),
    ("net_debt_to_ebitda", "nd_ebitda", False),
    ("interest_cover", "interest_cover", True),
    ("current_ratio", "current_ratio", True),
    ("fcf_conversion", "fcf_conv", True),
    ("altman_z2", "altman", True),
]
HEALTH_KIND = {
    "roe": "pct",
    "ebitda_margin": "pct",
    "roic_minus_wacc": "pp",
    "fcf_conversion": "pct",
    "net_debt_to_ebitda": "x",
    "interest_cover": "x",
    "current_ratio": "x",
    "altman_z2": "num",
}


HEALTH_LABEL = {
    "en": {
        "roe": "ROE",
        "ebitda_margin": "EBITDA|margin",
        "roic_wacc": "ROIC −|WACC",
        "nd_ebitda": "Net debt /|EBITDA",
        "interest_cover": "Interest|cover",
        "current_ratio": "Current|ratio",
        "fcf_conv": "FCF /|EBITDA",
        "altman": "Altman|Z''",
    },
    "pl": {
        "roe": "ROE",
        "ebitda_margin": "Marża|EBITDA",
        "roic_wacc": "ROIC −|WACC",
        "nd_ebitda": "Dług netto /|EBITDA",
        "interest_cover": "Pokrycie|odsetek",
        "current_ratio": "Płynność|bieżąca",
        "fcf_conv": "FCF /|EBITDA",
        "altman": "Altman|Z''",
    },
}


def _padded(s: pd.Series) -> alt.Scale:
    """Room beyond the longest bars for their value labels (both sides of zero)."""
    lo, hi = min(float(s.min()), 0.0), max(float(s.max()), 0.0)
    pad = (hi - lo) * 0.14
    return alt.Scale(domain=[lo - pad if lo < 0 else 0, hi + pad], nice=False)


def _value_labels(base: alt.Chart, field: str, fmt_: str) -> alt.Chart:
    """Value labels outside the bar end, on whichever side of zero the bar sits."""
    return base.mark_text(
        fontSize=10,
        color=INK,
        align=alt.expr(f"datum.{field} < 0 ? 'right' : 'left'"),
        dx=alt.expr(f"datum.{field} < 0 ? -3 : 3"),
    ).encode(text=alt.Text(f"{field}:Q", format=fmt_))


def health_matrix(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    c = corp_year(t, last_fy(t)).dropna(subset=["ebitda"])
    rows = []
    for col, key, higher in HEALTH:
        rank = c[col].rank(pct=True, ascending=higher)
        if col == "net_debt_to_ebitda":  # net cash is the strongest position, whatever the ratio's sign
            rank = c[col].where((c.net_debt >= 0) | c.net_debt.isna(), -1e9).rank(pct=True, ascending=False)
        for (_, r), s in zip(c.iterrows(), rank, strict=True):
            v = r[col]
            text = fmt(v, HEALTH_KIND[col], lang) if pd.notna(v) else ("n/m" if col == "roe" else "–")
            if col == "net_debt_to_ebitda" and r.net_debt < 0:
                text = "net cash" if lang == "en" else "gotówka netto"
            rows.append({"name": r["name"], "metric": HEALTH_LABEL[lang][key], "score": s, "text": text})
    d = pd.DataFrame(rows)
    order = _corp_order(c, "roe")
    base = alt.Chart(d).encode(
        x=alt.X(
            "metric:N",
            sort=[HEALTH_LABEL[lang][k] for _, k, _ in HEALTH],
            title=None,
            axis=alt.Axis(
                orient="top",
                labelAngle=0,
                labelFontWeight=600,
                labelColor=INK,
                labelExpr="split(datum.label, '|')",
                labelBaseline="top",
                labelLineHeight=14,
                labelPadding=32,
            ),
        ),
        y=alt.Y("name:N", sort=order, title=None, axis=alt.Axis(labelFontWeight=600, labelColor=INK)),
    )
    cells = base.mark_rect(stroke="#FFFFFF", strokeWidth=2).encode(
        color=alt.Color(
            "score:Q",
            title=lab["score"],
            scale=alt.Scale(domain=[0, 0.5, 1], range=["#FCA5A5", "#F3F4F6", "#86EFAC"], interpolate="rgb"),
            legend=alt.Legend(
                format=".0%",
                gradientLength=180,
                values=[0, 0.5, 1],
                labelExpr=f"datum.value == 0 ? '{lab['worse']}' : datum.value == 1 ? '{lab['better']}' : ''",
            ),
        )
    )
    text = base.mark_text(fontSize=10, color=INK).encode(text="text:N")
    return (cells + text).properties(width=WIDTH, height=330)


def ifrs16(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    fy = last_fy(t)
    rep, la = corp_year(t, fy), corp_year(t, fy, "lease_adjusted")
    d = pd.concat([rep.assign(variant=lab["reported"]), la.assign(variant=lab["lease_adjusted"])])
    d = d.dropna(subset=["net_debt_to_ebitda"])[["name", "variant", "net_debt_to_ebitda"]]
    order = _corp_order(rep.dropna(subset=["net_debt_to_ebitda"]), "net_debt_to_ebitda")
    y = alt.Y("name:N", sort=order, title=None)
    line = (
        alt.Chart(d)
        .mark_line(color=GREY, strokeWidth=2)
        .encode(y=y, x="net_debt_to_ebitda:Q", detail="name:N")
    )
    pts = (
        alt.Chart(d)
        .mark_point(filled=True, size=90, opacity=1)
        .encode(
            y=y,
            x=alt.X("net_debt_to_ebitda:Q", title=lab["nd_ebitda"], axis=alt.Axis(format=".1f")),
            color=alt.Color(
                "variant:N",
                title=None,
                scale=alt.Scale(domain=[lab["reported"], lab["lease_adjusted"]], range=[INDIGO, SLATE]),
            ),
        )
    )
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=MUTED).encode(x="x:Q")
    return (zero + line + pts).properties(width=WIDTH - 120, height=300)


def dupont(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    c = corp_year(t, last_fy(t)).dropna(subset=["dupont_asset_turnover", "dupont_ebit_margin"])
    base = alt.Chart(c).encode(
        x=alt.X("dupont_asset_turnover:Q", title=lab["asset_turnover"], axis=alt.Axis(format=".1f")),
        y=alt.Y("dupont_ebit_margin:Q", title=lab["ebit_margin"], axis=alt.Axis(format=".0%")),
    )
    pts = base.mark_circle(color=INDIGO, opacity=0.75, stroke="#FFFFFF").encode(
        size=alt.Size(
            "dupont_equity_multiplier:Q",
            title=lab["equity_multiplier"],
            scale=alt.Scale(range=[80, 900]),
            legend=alt.Legend(format=".1f"),
        ),
    )
    text = base.mark_text(align="left", dx=9, dy=-6, fontSize=10, color=INK).encode(text="name:N")
    return (pts + text).properties(width=WIDTH, height=320)


def roic_wacc(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    c = (
        corp_year(t, last_fy(t))
        .dropna(subset=["roic_minus_wacc"])
        .assign(pp=lambda d: d.roic_minus_wacc * 100, pos=lambda d: d.roic_minus_wacc >= 0)
    )
    base = alt.Chart(c).encode(
        y=alt.Y("name:N", sort=_corp_order(c, "pp"), title=None),
        x=alt.X("pp:Q", title=lab["spread"], scale=_padded(c.pp)),
    )
    bars = base.mark_bar(height=14).encode(
        color=alt.Color("pos:N", scale=alt.Scale(domain=[True, False], range=[GREEN, RED]), legend=None)
    )
    text = _value_labels(base, "pp", "+.1f")
    return (bars + text).properties(width=WIDTH - 120, height=260)


def fcf(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    c = corp_year(t, last_fy(t)).dropna(subset=["fcf_conversion"]).assign(pos=lambda d: d.fcf_conversion >= 0)
    base = alt.Chart(c).encode(
        y=alt.Y("name:N", sort=_corp_order(c, "fcf_conversion"), title=None),
        x=alt.X(
            "fcf_conversion:Q",
            title=lab["fcf_conv"],
            axis=alt.Axis(format=".0%"),
            scale=_padded(c.fcf_conversion),
        ),
    )
    bars = base.mark_bar(height=14).encode(
        color=alt.Color("pos:N", scale=alt.Scale(domain=[True, False], range=[INDIGO, RED]), legend=None)
    )
    text = _value_labels(base, "fcf_conversion", ".0%")
    return (bars + text).properties(width=WIDTH - 120, height=280)


def _small_multiples(d: pd.DataFrame, med: pd.Series, lang: str, columns: int) -> alt.FacetChart:
    lab = L[lang]
    med_df = med.rename("median").reset_index()
    d = d.merge(med_df, on="fiscal_year", how="left")
    base = alt.Chart().encode(
        x=alt.X("fiscal_year:O", title=None, axis=alt.Axis(labelAngle=0, values=[2016, 2020, 2025]))
    )
    median_line = base.mark_line(color=GREY, strokeDash=[3, 2], strokeWidth=1.5).encode(y="median:Q")
    company = base.mark_line(
        color=INDIGO, strokeWidth=2, point=alt.OverlayMarkDef(size=14, color=INDIGO)
    ).encode(y=alt.Y("roe:Q", title=None, axis=alt.Axis(format=".0%", tickCount=4)))
    return (
        alt.layer(median_line, company, data=d)
        .properties(width=(WIDTH - 40 * columns) / columns, height=95)
        .facet(facet=alt.Facet("name:N", title=None, header=alt.Header(labelAnchor="start")), columns=columns)
        .resolve_scale(y="independent")
        .properties(
            title=alt.TitleParams(
                f"— {lab['company']}   - - {lab['median']}",
                fontSize=10,
                color=MUTED,
                anchor="end",
                fontWeight="normal",
            )
        )
    )


def corp_roe_sm(t: T, lang: str) -> alt.FacetChart:
    cm = t["corporate_metrics"].query("variant == 'reported'").copy()
    cm.loc[cm.roe_flag == "n/m", "roe"] = math.nan
    d = cm.assign(name=cm.ticker.map(DISPLAY))[["name", "fiscal_year", "roe"]]
    return _small_multiples(d, corp_median_series(t, "roe"), lang, 4)


def fin_roe_sm(t: T, lang: str) -> alt.FacetChart:
    fm = t["financial_metrics"]
    d = fm.assign(name=fm.ticker.map(DISPLAY))[["name", "fiscal_year", "roe"]]
    return _small_multiples(d, fm.groupby("fiscal_year").roe.median(), lang, 4)


def fin_nim_ci(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    b = fin_year(t, last_fy(t)).query("subtrack == 'bank'")
    base = alt.Chart(b).encode(
        x=alt.X(
            "nim:Q", title=lab["nim"], axis=alt.Axis(format=".1%"), scale=alt.Scale(zero=False, padding=20)
        ),
        y=alt.Y(
            "cost_income:Q",
            title=lab["cost_income"],
            axis=alt.Axis(format=".0%"),
            scale=alt.Scale(zero=False, padding=20),
        ),
    )
    pts = base.mark_circle(color=SLATE, opacity=0.8).encode(
        size=alt.Size(
            "roe:Q", title=lab["roe"], scale=alt.Scale(range=[150, 900]), legend=alt.Legend(format=".0%")
        )
    )
    text = base.mark_text(align="left", dx=12, fontSize=10, color=INK).encode(text="name:N")
    return (pts + text).properties(width=WIDTH - 60, height=280)


def altman_zones(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    cm = t["corporate_metrics"].query("variant == 'reported'")
    d = cm.groupby(["fiscal_year", "altman_zone"]).size().rename("n").reset_index()
    d["zone"] = d.altman_zone.map(lab)
    zones = [lab[z] for z in ("safe", "grey", "distress", "n/a")]
    order = {z: i for i, z in enumerate(zones)}
    d["order"] = d.zone.map(order)
    return (
        alt.Chart(d)
        .mark_bar(size=34)
        .encode(
            x=alt.X("fiscal_year:O", title=lab["year"], axis=alt.Axis(labelAngle=0)),
            y=alt.Y("n:Q", title=lab["companies"], axis=alt.Axis(tickMinStep=1)),
            color=alt.Color(
                "zone:N",
                title=lab["zone"],
                scale=alt.Scale(domain=zones, range=[GREEN, GREY, RED, "#E5E7EB"]),
            ),
            order=alt.Order("order:Q"),
        )
        .properties(width=WIDTH, height=250)
    )


def macro_rates(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    first = int(t["corporate_metrics"].fiscal_year.min())
    parts = []
    for key, series in [("nbp", "nbp_reference_rate"), ("pl10y", "pl_10y_yield"), ("hicp", "pl_hicp_yoy")]:
        s = macro_series(t, series)
        s = s.assign(date=pd.to_datetime(s.period.str[:7] if key != "nbp" else s.period), series=lab[key])
        if key == "nbp":  # step series: carry the last decision forward to the start and to today
            start = (
                s[s.date <= pd.Timestamp(f"{first}-01-01")]
                .tail(1)
                .assign(date=pd.Timestamp(f"{first}-01-01"))
            )
            end = s.tail(1).assign(date=pd.Timestamp(t["meta_refresh"].data_refreshed_through.iloc[0]))
            s = pd.concat([start, s[s.date > pd.Timestamp(f"{first}-01-01")], end])
        parts.append(s[s.date >= pd.Timestamp(f"{first}-01-01")])
    d = pd.concat(parts).assign(value=lambda x: x.value / 100)
    domain = [lab["nbp"], lab["pl10y"], lab["hicp"]]
    return (
        alt.Chart(d)
        .mark_line(
            strokeWidth=2, interpolate=alt.expr(f"datum.series == '{lab['nbp']}' ? 'step-after' : 'linear'")
        )
        .encode(
            x=alt.X("date:T", title=None, axis=alt.Axis(format="%Y", tickCount="year")),
            y=alt.Y("value:Q", title=lab["rate"], axis=alt.Axis(format=".0%")),
            color=alt.Color(
                "series:N", title=None, scale=alt.Scale(domain=domain, range=[INDIGO, SLATE, "#D97706"])
            ),
            strokeDash=alt.condition(alt.datum.series == lab["hicp"], alt.value([4, 2]), alt.value([1, 0])),
        )
        .properties(width=WIDTH, height=260)
    )


def macro_gdp(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    s = macro_series(t, "pl_gdp_growth_yoy").assign(value=lambda x: x.value / 100, pos=lambda x: x.value >= 0)
    return (
        alt.Chart(s)
        .mark_bar(size=9)
        .encode(
            x=alt.X(
                "period:O",
                title=None,
                axis=alt.Axis(
                    labelAngle=0, labelExpr="slice(datum.value, 5) == 'Q1' ? slice(datum.value, 0, 4) : ''"
                ),
            ),
            y=alt.Y("value:Q", title=lab["gdp"], axis=alt.Axis(format=".0%")),
            color=alt.Color("pos:N", scale=alt.Scale(domain=[True, False], range=[INDIGO, RED]), legend=None),
        )
        .properties(width=WIDTH, height=200)
    )


def coverage_map(t: T, lang: str) -> alt.Chart:
    lab = L[lang]
    fy, first = last_fy(t), int(t["corporate_metrics"].fiscal_year.min())
    corp = t["corporate_metrics"].query("variant == 'reported'")[["ticker", "fiscal_year"]]
    have = set(
        map(tuple, pd.concat([corp, t["financial_metrics"][["ticker", "fiscal_year"]]]).values.tolist())
    )
    comp = t["companies"].set_index("ticker")
    listed = pd.to_datetime(comp.listed_since).dt.year
    rows = []
    for tk in comp.index:
        for y in range(first, fy + 1):
            status = "have" if (tk, y) in have else ("not_listed" if y < listed[tk] else "missing")
            rows.append({"name": DISPLAY[tk], "year": y, "status": lab[status], "track": comp.track[tk]})
    d = pd.DataFrame(rows)
    order = list(d.sort_values(["track", "name"]).name.drop_duplicates())
    domain = [lab["have"], lab["missing"], lab["not_listed"]]
    return (
        alt.Chart(d)
        .mark_rect(stroke="#FFFFFF", strokeWidth=1.5)
        .encode(
            x=alt.X("year:O", title=None, axis=alt.Axis(orient="top", labelAngle=0)),
            y=alt.Y("name:N", sort=order, title=None),
            color=alt.Color(
                "status:N", title=None, scale=alt.Scale(domain=domain, range=[INDIGO_LIGHT, RED, "#F3F4F6"])
            ),
        )
        .properties(width=WIDTH - 140, height=400)
    )


CHARTS: dict[str, Callable[[T, str], alt.TopLevelMixin]] = {
    "exec_roe_trend": exec_roe_trend,
    "market_weights": market_weights,
    "market_ytd": market_ytd,
    "market_cagr": market_cagr,
    "health_matrix": health_matrix,
    "ifrs16": ifrs16,
    "dupont": dupont,
    "roic_wacc": roic_wacc,
    "fcf": fcf,
    "corp_roe_sm": corp_roe_sm,
    "fin_roe_sm": fin_roe_sm,
    "fin_nim_ci": fin_nim_ci,
    "altman_zones": altman_zones,
    "macro_rates": macro_rates,
    "macro_gdp": macro_gdp,
    "coverage": coverage_map,
}


def spec(chart: alt.TopLevelMixin) -> dict[str, object]:
    out: dict[str, object] = chart.to_dict()
    out["config"] = theme()
    return out


def render_all(t: T, out_dir: Path, lang: str) -> dict[str, Path]:
    """Render every chart for one language; returns chart id -> PNG path."""
    import vl_convert as vlc

    out_dir.mkdir(parents=True, exist_ok=True)
    locale: Literal["pl-PL", "en-US"] = "pl-PL" if lang == "pl" else "en-US"
    paths = {}
    for key, build in CHARTS.items():
        png = vlc.vegalite_to_png(
            spec(build(t, lang)), scale=72 / 96, ppi=DPI, format_locale=locale, time_format_locale=locale
        )
        path = out_dir / f"{key}_{lang}.png"
        path.write_bytes(png)
        paths[key] = path
    return paths
