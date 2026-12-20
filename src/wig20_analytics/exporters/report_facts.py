"""Every number quoted in the DOCX reports, computed from the curated Parquet store.

The report text never contains hand-typed figures: it refers to these facts by key (``{roe_med}``),
and the builder formats them per language. ``cross_check_excel`` ties each company-year value the
report uses to the recalculated Excel Master, so the workbook stays the reference engine.
"""

import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from wig20_analytics.analytics.corporates import ALTMAN_Z2_DISTRESS, ALTMAN_Z2_SAFE
from wig20_analytics.config import REPO_ROOT
from wig20_analytics.exporters.parquet import read_table

TABLES = (
    "companies", "corporate_metrics", "financial_metrics", "wacc", "market_summary", "index_snapshots",
    "macro", "data_quality", "meta_refresh", "prices_daily",
)  # fmt: skip
EXCEL_MASTER = REPO_ROOT / "excel" / "WIG20_Excel_Master.xlsx"
ETF = "ETFBW20TR"


@dataclass(frozen=True)
class Fact:
    value: Any
    kind: str  # pct | pct2 | pp | num1 | x | num | int | date | text | month | quarter


def load_tables() -> dict[str, pd.DataFrame]:
    tables = {n: read_table(n) for n in TABLES}
    missing = [n for n, df in tables.items() if df is None]
    if missing:
        raise FileNotFoundError(f"curated tables missing (run `wig20 refresh`): {missing}")
    return {n: df for n, df in tables.items() if df is not None}


def last_fy(t: dict[str, pd.DataFrame]) -> int:
    return int(t["meta_refresh"]["last_fiscal_year"].iloc[0])


def corp_year(t: dict[str, pd.DataFrame], fy: int, variant: str = "reported") -> pd.DataFrame:
    """Corporate metrics for one year and variant, with company names; n/m ROE blanked like Power BI."""
    cm = t["corporate_metrics"]
    d = cm[(cm.fiscal_year == fy) & (cm.variant == variant)].copy()
    d.loc[d.roe_flag == "n/m", "roe"] = math.nan
    return d.assign(name=d.ticker.map(DISPLAY)).sort_values("ticker").reset_index(drop=True)


def fin_year(t: dict[str, pd.DataFrame], fy: int) -> pd.DataFrame:
    fm = t["financial_metrics"]
    d = fm[fm.fiscal_year == fy].copy()
    return d.assign(name=d.ticker.map(DISPLAY)).sort_values("ticker").reset_index(drop=True)


def median(s: pd.Series) -> float:
    s = s.dropna()
    return float(s.median()) if len(s) else math.nan


def corp_median_series(t: dict[str, pd.DataFrame], col: str, variant: str = "reported") -> pd.Series:
    cm = t["corporate_metrics"]
    d = cm[cm.variant == variant].copy()
    if col == "roe":
        d.loc[d.roe_flag == "n/m", "roe"] = math.nan
    return d.groupby("fiscal_year")[col].median()


# Names as the market uses them (the register names are long and lack Polish diacritics).
DISPLAY = {
    "ALE": "Allegro", "ALR": "Alior Bank", "BDX": "Budimex", "BFT": "Benefit Systems", "CDR": "CD Projekt",
    "DNP": "Dino Polska", "EBP": "Erste Bank Polska", "KGH": "KGHM", "KRU": "KRUK", "KTY": "Grupa Kęty",
    "LPP": "LPP", "MBK": "mBank", "MDV": "Modivo", "PCO": "Pepco Group", "PEO": "Bank Pekao", "PGE": "PGE",
    "PKN": "ORLEN", "PKO": "PKO Bank Polski", "PZU": "PZU", "TPE": "Tauron",
}  # fmt: skip


def short_name(ticker: str) -> str:
    return DISPLAY.get(ticker, ticker)


def _first(d: pd.DataFrame) -> pd.Series:
    """First row, or an all-NaN row when the company has no figures for the year (facts stay defined)."""
    return d.iloc[0] if len(d) else pd.Series(math.nan, index=d.columns)


def total_return_cagr(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Annualised total return from the first price on or after the history start (or listing) to the last."""
    p = t["prices_daily"]
    p = p[p.date >= pd.Timestamp(f"{int(t['corporate_metrics'].fiscal_year.min())}-01-01")].sort_values(
        "date"
    )
    g = p.groupby("symbol")
    d = pd.DataFrame(
        {"d0": g.date.first(), "d1": g.date.last(), "p0": g.adj_close.first(), "p1": g.adj_close.last()}
    )
    years = (d.d1 - d.d0).dt.days / 365.25
    d["cagr"] = (d.p1 / d.p0) ** (1 / years) - 1
    d["late"] = d.d0 > d.d0.min() + pd.Timedelta(days=30)
    return d.reset_index().assign(ticker=lambda x: x.symbol.str.removesuffix(".WA"))


def _extreme(d: pd.DataFrame, col: str, largest: bool) -> pd.Series:
    d = d.dropna(subset=[col])
    return d.iloc[int(d[col].to_numpy().argmax() if largest else d[col].to_numpy().argmin())]


def build_facts(t: dict[str, pd.DataFrame]) -> dict[str, Fact]:
    fy = last_fy(t)
    first = int(t["corporate_metrics"].fiscal_year.min())
    meta = t["meta_refresh"].iloc[0]
    comp = t["companies"]
    f: dict[str, Fact] = {}

    def put(key: str, value: Any, kind: str) -> None:
        f[key] = Fact(value, kind)

    def put_company(key: str, row: pd.Series, col: str, kind: str) -> None:
        put(f"{key}_name", short_name(str(row["ticker"])), "text")
        put(key, float(row[col]), kind)

    # --- scope
    put("fy", fy, "year")
    put("fy_prev", fy - 1, "year")
    put("first_fy", first, "year")
    put("data_through", pd.Timestamp(meta["data_refreshed_through"]).date(), "date")
    put("n_companies", len(comp), "int")
    put("n_corporates", int((comp.track == "corporate").sum()), "int")
    put("n_financials", int((comp.track == "financial").sum()), "int")
    put("n_banks", int((comp.subtrack == "bank").sum()), "int")
    put("package_version", str(meta["package_version"]), "text")

    # --- corporates, last fiscal year
    c = corp_year(t, fy)
    cl = corp_year(t, fy, "lease_adjusted")
    put("n_corp_fy", int(c.ebitda.notna().sum()), "int")
    put("n_corp_roe_fy", int(c.roe.notna().sum()), "int")
    for col, kind in [
        ("roe", "pct"), ("ebitda_margin", "pct"), ("net_debt_to_ebitda", "x"), ("roic", "pct"),
        ("wacc", "pct"), ("roic_minus_wacc", "pp"), ("current_ratio", "x"), ("interest_cover", "x"),
        ("fcf_conversion", "pct"), ("debt_ratio", "pct"), ("altman_z2", "num"),
    ]:  # fmt: skip
        put(f"{col}_med", median(c[col]), kind)
        put(f"{col}_med_la", median(cl[col]), kind)
    roe_series = corp_median_series(t, "roe")
    put("roe_med_first", float(roe_series.loc[first]), "pct")
    put("roe_med_peak", float(roe_series.max()), "pct")
    put("roe_med_peak_year", int(roe_series.index[int(roe_series.to_numpy().argmax())]), "year")
    put("roe_med_low", float(roe_series.min()), "pct")
    put("roe_med_low_year", int(roe_series.index[int(roe_series.to_numpy().argmin())]), "year")
    put("roe_med_prev", float(roe_series.loc[fy - 1]), "pct")
    put_company("roe_top", _extreme(c, "roe", True), "roe", "pct")
    put_company("roe_bottom", _extreme(c, "roe", False), "roe", "pct")
    put_company("ebitda_margin_top", _extreme(c, "ebitda_margin", True), "ebitda_margin", "pct")
    put_company("nd_ebitda_top", _extreme(c, "net_debt_to_ebitda", True), "net_debt_to_ebitda", "x")
    put("n_net_cash", int((c.net_debt < 0).sum()), "int")
    put("n_nd_ebitda_above_3", int((c.net_debt_to_ebitda > 3).sum()), "int")

    nm = t["corporate_metrics"].query("fiscal_year == @fy and variant == 'reported' and roe_flag == 'n/m'")
    put("nm_count", len(nm), "int")
    # always present, so the text still builds after a refresh with no n/m case
    put("nm_name", short_name(str(nm.ticker.iloc[0])) if len(nm) else "–", "text")
    put("nm_roe", float(nm.roe.iloc[0]) if len(nm) else math.nan, "pct")

    # IFRS 16: largest gap between reported and lease-adjusted net debt / EBITDA
    gap = c[["ticker", "name", "net_debt_to_ebitda"]].merge(
        cl[["ticker", "net_debt_to_ebitda"]], on="ticker", suffixes=("", "_la")
    )
    gap["diff"] = (gap.net_debt_to_ebitda - gap.net_debt_to_ebitda_la).abs()
    gap = gap.dropna(subset=["diff"]).reset_index(drop=True)  # argmax would pick a NaN row
    g = gap.iloc[int(gap["diff"].to_numpy().argmax())]
    put("ifrs16_gap_name", short_name(str(g["ticker"])), "text")
    put("ifrs16_gap_rep", float(g.net_debt_to_ebitda), "x")
    put("ifrs16_gap_la", float(g.net_debt_to_ebitda_la), "x")

    # ROIC vs WACC
    spread = c.dropna(subset=["roic_minus_wacc"])
    put("n_roic_above_wacc", int((spread.roic_minus_wacc > 0).sum()), "int")
    put("n_roic_spread", len(spread), "int")
    put_company("spread_top", _extreme(spread, "roic_minus_wacc", True), "roic_minus_wacc", "pp")
    put_company("spread_bottom", _extreme(spread, "roic_minus_wacc", False), "roic_minus_wacc", "pp")
    w = t["wacc"].query("fiscal_year == @fy and variant == 'reported'")
    put("rf", median(w.rf), "pct")  # one value per year, shared by all companies
    put("erp", median(w.erp), "pct")
    put("cost_of_debt", median(w.cost_of_debt_pre_tax), "pct")
    put("altman_safe", ALTMAN_Z2_SAFE, "num1")
    put("altman_distress", ALTMAN_Z2_DISTRESS, "num1")
    put("beta_min", float(w.beta.min()), "num")
    put("beta_max", float(w.beta.max()), "num")

    # FCF
    put("n_fcf_negative", int((c.fcf < 0).sum()), "int")
    put("fcf_total_bn", float(c.fcf.sum()) / 1000, "num")
    fcf_top = _extreme(c, "fcf", True)
    put("fcf_top_name", short_name(str(fcf_top.ticker)), "text")
    put("fcf_top_share", float(fcf_top.fcf) / float(c.fcf.sum()), "pct")

    # Altman Z'' zones
    for zone in ("safe", "grey", "distress", "n/a"):
        put(f"z_{zone.replace('/', '')}", int((c.altman_zone == zone).sum()), "int")

    # Early-warning signals
    ew = early_warning(t, fy)
    top = ew.sort_values(["signals", "ticker"], ascending=[False, True]).iloc[0]
    put("ew_max_name", short_name(str(top.ticker)), "text")
    put("ew_max", int(top.signals), "int")
    put("n_ew_zero", int((ew.signals == 0).sum()), "int")
    put("n_ew_3plus", int((ew.signals >= 3).sum()), "int")
    put("n_ew_liquidity", int(ew.liquidity.sum()), "int")
    put("n_ew_cover", int(ew.cover.sum()), "int")

    # --- financials
    fi = fin_year(t, fy)
    banks = fi[fi.subtrack == "bank"]
    put("fin_roe_med", median(fi.roe), "pct")
    put("bank_roe_med", median(banks.roe), "pct")
    put("bank_nim_med", median(banks.nim), "pct")
    put("bank_ci_med", median(banks.cost_income), "pct")
    put("bank_cor_med", median(banks.cost_of_risk), "pct2")
    put("bank_ltd_med", median(banks.loans_to_deposits), "pct")
    put("bank_tier1_med", median(banks.tier1_ratio), "pct")
    put_company("bank_roe_top", _extreme(banks, "roe", True), "roe", "pct")
    put_company("bank_roe_bottom", _extreme(banks, "roe", False), "roe", "pct")
    pzu = _first(fi[fi.subtrack == "insurer"])
    put("pzu_roe", float(pzu.roe), "pct")
    put("pzu_combined", float(pzu.combined_ratio), "pct")
    put("pzu_solvency", float(pzu.solvency2_ratio), "pct")
    kru = _first(fi[fi.subtrack == "debt_collector"])
    put("kru_roe", float(kru.roe), "pct")
    put("kru_nd_cash_ebitda", float(kru.net_debt_to_cash_ebitda), "x")
    fin_series = t["financial_metrics"].groupby("fiscal_year").roe.median()
    put("fin_roe_med_first", float(fin_series.loc[first]), "pct")

    # --- market
    ms = t["market_summary"].assign(ticker=lambda d: d.symbol.str.removesuffix(".WA"))
    put("etf_ytd", float(ms.loc[ms.ticker == ETF, "return_ytd"].iloc[0]), "pct")
    stocks = ms[ms.ticker != ETF].merge(comp[["ticker", "name"]], on="ticker")
    put_company("ytd_top", _extreme(stocks, "return_ytd", True), "return_ytd", "pct")
    put_company("ytd_bottom", _extreme(stocks, "return_ytd", False), "return_ytd", "pct")
    put("n_ytd_positive", int((stocks.return_ytd > 0).sum()), "int")
    cagr = total_return_cagr(t).set_index("ticker")
    put("n_cagr_below_etf", int((cagr.drop(ETF).cagr < cagr.cagr[ETF]).sum()), "int")
    put("etf_cagr", float(cagr.cagr[ETF]), "pct")
    put("etf_start_year", int(cagr.d0[ETF].year), "year")
    put("ytd_median", median(stocks.return_ytd), "pct")
    wts = index_weights(t)
    put_company("weight_top", wts.iloc[0], "weight", "pct")
    put("weight_top3", float(wts.weight.head(3).sum()), "pct")
    put("weight_financials", float(wts.loc[wts.track == "financial", "weight"].sum()), "pct")
    put("weights_date", pd.Timestamp(t["index_snapshots"].snapshot_date.iloc[0]).date(), "date")

    # --- macro (latest observation of each series)
    for key, series, kind in [
        ("nbp_rate", "nbp_reference_rate", "date"), ("pl10y", "pl_10y_yield", "month"),
        ("hicp", "pl_hicp_yoy", "month"), ("gdp", "pl_gdp_growth_yoy", "quarter"),
    ]:  # fmt: skip
        s = macro_series(t, series)
        put(key, float(s.value.iloc[-1]) / 100, "pct")
        put(f"{key}_period", s.period.iloc[-1], kind)
    hicp = macro_series(t, "pl_hicp_yoy")
    peak = hicp.iloc[int(hicp.value.to_numpy().argmax())]
    put("hicp_peak", float(peak.value) / 100, "pct")
    put("hicp_peak_period", peak.period, "month")
    nbp = macro_series(t, "nbp_reference_rate")
    put("nbp_rate_peak", float(nbp[nbp.period >= str(first)].value.max()) / 100, "pct")

    # --- data quality and coverage
    dq = t["data_quality"]
    for sev in ("error", "warning", "info"):
        put(f"dq_{sev}", int((dq.severity == sev).sum()), "int")
    put("dq_missing", int((dq.check == "missing_fundamentals").sum()), "int")
    put("dq_ltm_incomplete", int((dq.check == "ltm_incomplete").sum()), "int")
    cov = coverage(t)
    put("coverage_have", int(cov.have.sum()), "int")
    put("coverage_possible", int(cov.possible.sum()), "int")
    put("coverage_pct", float(cov.have.sum() / cov.possible.sum()), "pct")
    return f


EW_SIGNALS = ("distress", "leverage", "cover", "liquidity", "fcf", "loss", "value")


def early_warning(t: dict[str, pd.DataFrame], fy: int) -> pd.DataFrame:
    """Seven yes/no warning signals per corporate (reported basis); missing data raises no signal."""
    c = corp_year(t, fy).dropna(subset=["ebitda"])
    raw = t["corporate_metrics"].query("fiscal_year == @fy and variant == 'reported'").set_index("ticker")
    sig = pd.DataFrame(
        {
            "distress": c.altman_zone == "distress",  # Altman Z'' below 1.1
            "leverage": c.net_debt_to_ebitda > 3,
            "cover": c.interest_cover < 3,
            "liquidity": c.current_ratio < 1,
            "fcf": c.fcf < 0,
            "loss": (c.roe < 0) | c.ticker.map(raw.roe_flag).eq("n/m"),  # n/m here means equity near zero
            "value": c.roic_minus_wacc < 0,
        }
    )
    return pd.concat([c[["ticker", "name"]], sig], axis=1).assign(signals=sig.sum(axis=1))


def index_weights(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Index weights by ticker (the snapshot names instruments, matched to companies on ISIN)."""
    snap = t["index_snapshots"].merge(t["companies"][["isin", "ticker", "name", "track"]], on="isin")
    out = snap.assign(weight=snap.weight_pct / 100)[["ticker", "name", "track", "weight"]]
    return out.sort_values("weight", ascending=False).reset_index(drop=True)


def macro_series(t: dict[str, pd.DataFrame], series: str) -> pd.DataFrame:
    m = t["macro"]
    return m[m.series == series].sort_values("period").reset_index(drop=True)


def coverage(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Fiscal years with metrics per company, against the years since listing (or the history start)."""
    fy, first = last_fy(t), int(t["corporate_metrics"].fiscal_year.min())
    corp = t["corporate_metrics"].query("variant == 'reported'")[["ticker", "fiscal_year"]]
    fin = t["financial_metrics"][["ticker", "fiscal_year"]]
    comp = t["companies"].set_index("ticker")
    start = pd.to_datetime(comp.listed_since).dt.year.clip(lower=first)
    rows = pd.concat([corp, fin])
    rows = rows[rows.fiscal_year >= rows.ticker.map(start)]  # pre-IPO years (e.g. Dino 2016) are not counted
    have = rows.groupby("ticker").fiscal_year.nunique()
    possible = (fy - start + 1).clip(lower=0)
    return pd.DataFrame({"have": have.reindex(comp.index).fillna(0).astype(int), "possible": possible})


def cross_check_excel(t: dict[str, pd.DataFrame], path: Path = EXCEL_MASTER, tol: float = 1e-9) -> int:
    """Compare the curated metrics with the Excel Master's recalculated cells; return cells compared."""
    import openpyxl

    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    compared, bad = 0, []
    for sheet, table, keys in [
        ("Corp_Metrics", "corporate_metrics", ["ticker", "fiscal_year", "variant"]),
        ("Fin_Metrics", "financial_metrics", ["ticker", "fiscal_year"]),
    ]:
        rows = list(wb[sheet].iter_rows(values_only=True))
        xl = pd.DataFrame(rows[1:], columns=rows[0]).set_index(keys)
        pq = t[table].set_index(keys)
        cols = [col for col in pq.columns if col in xl.columns and pd.api.types.is_numeric_dtype(pq[col])]
        for col in cols:
            a = pd.to_numeric(pq[col], errors="coerce")
            b = pd.to_numeric(xl[col].reindex(pq.index), errors="coerce")
            both = a.notna() & b.notna()
            diff = (a[both] - b[both]).abs() > tol * (1 + b[both].abs())
            nan_mismatch = a.isna() != b.isna()
            compared += int(both.sum())
            bad += [(sheet, col, k) for k in a[both][diff].index] + [
                (sheet, col, k) for k in a[nan_mismatch].index
            ]
    wb.close()
    if bad:
        raise ValueError(f"{len(bad)} report values differ from the Excel Master, e.g. {bad[:5]}")
    return compared


# --- formatting -------------------------------------------------------------------------------------

MONTHS = {
    "en": [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ],
    "pl": [
        "stycznia",
        "lutego",
        "marca",
        "kwietnia",
        "maja",
        "czerwca",
        "lipca",
        "sierpnia",
        "września",
        "października",
        "listopada",
        "grudnia",
    ],
}
MONTHS_NOM = {
    "en": MONTHS["en"],
    "pl": [
        "styczeń",
        "luty",
        "marzec",
        "kwiecień",
        "maj",
        "czerwiec",
        "lipiec",
        "sierpień",
        "wrzesień",
        "październik",
        "listopad",
        "grudzień",
    ],
}


def fmt_number(x: float, decimals: int, lang: str) -> str:
    s = f"{x:,.{decimals}f}"
    if lang == "pl":  # Polish: thin non-breaking space for thousands, decimal comma
        s = s.replace(",", " ").replace(".", ",")
    return s.replace("-", "−")


def fmt(value: Any, kind: str, lang: str) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "n/a" if lang == "en" else "b.d."
    if kind in ("pct", "pct2"):
        return fmt_number(value * 100, 2 if kind == "pct2" else 1, lang) + "%"
    if kind == "pp":
        return fmt_number(value * 100, 1, lang) + (" pp" if lang == "en" else " p.p.")
    if kind == "x":
        return fmt_number(value, 2, lang) + "x"
    if kind in ("num", "num1"):
        return fmt_number(value, 1 if kind == "num1" else 2, lang)
    if kind == "int":
        return str(int(value))
    if kind == "year":
        return str(int(value))
    if kind == "date":
        d = date.fromisoformat(str(value)[:10]) if isinstance(value, str) else value
        return f"{d.day} {MONTHS[lang][d.month - 1]} {d.year}"
    if kind == "month":  # 'YYYY-MM'
        y, m = str(value).split("-")
        return f"{MONTHS_NOM[lang][int(m) - 1]} {y}"
    if kind == "quarter":  # 'YYYY-Qn'
        y, q = str(value).split("-")
        return f"{q} {y}" if lang == "en" else f"{q.replace('Q', '')}. kw. {y}"
    return str(value)


def formatted(facts: dict[str, Fact], lang: str) -> dict[str, str]:
    return {k: fmt(v.value, v.kind, lang) for k, v in facts.items()}
