"""Build the long fundamentals table (one row per ticker x fiscal year x item, in PLN million)."""

import pandas as pd

from wig20_analytics.normalization.canonical import fiscal_year_of

FUNDAMENTALS_COLUMNS = [
    "ticker",
    "fiscal_year",
    "period_end",
    "item",
    "value_m",
    "currency",
    "value_pln_m",
    "source",
    "source_ref",
    "source_detail",
    "filing_year",
]


def combine(esef: pd.DataFrame, seed: pd.DataFrame) -> pd.DataFrame:
    """Stack ESEF-mapped and seed values; keep one value per ticker/year/item.

    esef: [ticker, filing_year, period_end, item, value, currency, concept, url] (value in units).
    Priority: ESEF over seed; within ESEF the newest filing wins (restated comparatives beat originals).
    A filing contributes only its own year and the comparative year: older years it happens to tag
    (multi-year summaries, opening balances) are dropped, so they cannot overrule the audited report.
    """
    parts = []
    if not esef.empty:
        e = esef.assign(
            period_end=pd.to_datetime(esef["period_end"]),
            fiscal_year=fiscal_year_of(pd.to_datetime(esef["period_end"])),
            value_m=esef["value"] / 1e6,
            source="esef",
            source_ref=esef["url"],
            source_detail=esef["concept"],
            rank=0,
        )
        parts.append(e[e["fiscal_year"] >= e["filing_year"] - 1])
    if not seed.empty:
        s = seed.assign(
            source="seed",
            source_ref=seed["source_url"],
            source_detail=(
                "p. " + seed["page"].fillna("?").astype(str) + " " + seed["source_doc"].astype(str)
            ),
            filing_year=seed["fiscal_year"],
            rank=1,
        )
        parts.append(s)
    if not parts:
        return pd.DataFrame(columns=FUNDAMENTALS_COLUMNS)
    df = pd.concat(parts, ignore_index=True)
    df = df.sort_values(
        ["ticker", "fiscal_year", "item", "rank", "filing_year"], ascending=[True, True, True, True, False]
    )
    df = df.drop_duplicates(["ticker", "fiscal_year", "item"], keep="first")
    df["value_pln_m"] = df["value_m"]  # overwritten for non-PLN rows by convert_to_pln
    return df[FUNDAMENTALS_COLUMNS].reset_index(drop=True)


def convert_to_pln(df: pd.DataFrame, items: pd.DataFrame, fx: pd.DataFrame) -> pd.DataFrame:
    """Translate non-PLN rows: balance-sheet items at the NBP mid rate on the period end (last
    fixing on or before), flows at the average mid rate over the 12 months to the period end."""
    out = df.copy()
    foreign = out["currency"] != "PLN"
    if not foreign.any():
        return out
    instant_items = set(items.loc[items["period_type"] == "instant", "item"])
    rows = out[foreign]
    converted = []
    for ticker, cur, end_raw, item, value in zip(
        rows["ticker"], rows["currency"], rows["period_end"], rows["item"], rows["value_m"], strict=True
    ):
        end = pd.Timestamp(end_raw)
        rates = fx[fx["currency"] == cur].set_index("date")["mid"].sort_index()
        if item in instant_items:
            window = rates[rates.index <= end]
            rate = float(window.iloc[-1]) if not window.empty else float("nan")
        else:
            window = rates[(rates.index > end - pd.DateOffset(years=1)) & (rates.index <= end)]
            rate = float(window.mean()) if not window.empty else float("nan")
        if pd.isna(rate):
            raise ValueError(f"no NBP {cur} rate for {ticker} {end:%Y-%m-%d}")
        converted.append(float(value) * rate)
    out.loc[foreign, "value_pln_m"] = converted
    return out
