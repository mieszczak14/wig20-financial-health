"""Accounting and series checks. Findings go to the `data_quality` table for review; they do not stop
a refresh (the Pandera contracts in schemas.py do)."""

import pandas as pd

BALANCE_TOLERANCE = 0.005  # 0.5% of total assets
UNIT_JUMP_FACTOR = 20.0  # year-on-year change this large usually means thousands vs millions

DQ_COLUMNS = ["check", "severity", "ticker", "fiscal_year", "detail"]
REQUIRED_CORPORATE = ["revenue", "operating_profit", "net_income", "total_assets", "total_equity", "cash"]
REQUIRED_FINANCIAL = ["net_income", "total_assets", "total_equity"]
REQUIRED_BANK = [
    *REQUIRED_FINANCIAL,
    "interest_income",
    "interest_expense",
    "total_income",
    "operating_expenses",
    "credit_impairment",
    "loans_customers",
    "deposits_customers",
]
TAX_TOLERANCE = 0.01  # PBT - tax vs net income; a gap usually means discontinued operations


def _cells(s: pd.Series) -> dict[tuple[str, int], float]:
    """Non-null values of a (ticker, fiscal_year)-indexed series as a typed dict."""
    s = s.dropna()
    tickers, years = s.index.get_level_values(0), s.index.get_level_values(1)
    return {(str(t), int(y)): float(v) for t, y, v in zip(tickers, years, s, strict=True)}


def run_checks(
    fundamentals: pd.DataFrame, companies: pd.DataFrame, first_year: int, last_year: int
) -> pd.DataFrame:
    rows: list[tuple[str, str, str | None, float | None, str]] = []
    wide = fundamentals.pivot_table(index=["ticker", "fiscal_year"], columns="item", values="value_pln_m")
    cells = {item: _cells(wide[item]) for item in wide.columns}

    if {"total_assets", "total_equity", "total_liabilities"} <= cells.keys():
        for key, assets in cells["total_assets"].items():
            if key in cells["total_equity"] and key in cells["total_liabilities"] and assets:
                gap = assets - cells["total_equity"][key] - cells["total_liabilities"][key]
                if abs(gap / assets) > BALANCE_TOLERANCE:
                    detail = f"gap {gap:.1f} PLN m ({abs(gap / assets):.2%})"
                    rows.append(("assets_eq_equity_plus_liabilities", "error", key[0], key[1], detail))

    for item in ("revenue", "total_assets"):
        for (t, y), v in cells.get(item, {}).items():
            prev = cells[item].get((t, y - 1))
            if prev and v and not 1 / UNIT_JUMP_FACTOR <= abs(v / prev) <= UNIT_JUMP_FACTOR:
                rows.append(
                    ("unit_jump", "warning", t, y, f"{item} changed x{abs(v / prev):.2f} year on year")
                )

    subtrack = dict(zip(companies["ticker"], companies.get("subtrack", pd.Series(dtype=str)), strict=False))
    for ticker, track, listed in zip(
        companies["ticker"], companies["track"], companies["listed_since"], strict=True
    ):
        start = max(first_year, pd.Timestamp(listed).year)  # history shown from the debut year
        required = (
            REQUIRED_CORPORATE
            if track == "corporate"
            else REQUIRED_BANK
            if subtrack.get(ticker) == "bank"
            else REQUIRED_FINANCIAL
        )
        for y in range(start, last_year + 1):
            missing = [i for i in required if (str(ticker), y) not in cells.get(i, {})]
            if missing:
                rows.append(
                    ("missing_fundamentals", "warning", str(ticker), y, "missing: " + ", ".join(missing))
                )

    if {"profit_before_tax", "income_tax", "net_income"} <= cells.keys():
        for key, pbt in cells["profit_before_tax"].items():
            tax, ni = cells["income_tax"].get(key), cells["net_income"].get(key)
            if tax is not None and ni is not None and abs(pbt - tax - ni) > TAX_TOLERANCE * max(abs(ni), 1.0):
                gap = ni - (pbt - tax)
                rows.append(
                    ("tax_reconciliation", "info", key[0], key[1], f"NI - (PBT - tax) = {gap:.1f} PLN m")
                )

    src = fundamentals.groupby("source").size()
    rows.append(("source_mix", "info", None, None, ", ".join(f"{k}={v}" for k, v in src.items())))
    return pd.DataFrame(rows, columns=DQ_COLUMNS).astype({"fiscal_year": float})
