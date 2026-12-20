"""Financials track: banks, insurer (PZU) and debt collector (KRUK).

NIM and cost of risk use average balances (docs/methodology.md); the first year of a series has no average,
so it falls back to the year-end balance and is flagged in `avg_basis`.
"""

import pandas as pd


def _div(a: pd.Series, b: pd.Series) -> pd.Series:
    return a / b.where(b != 0)


def _avg(s: pd.Series) -> tuple[pd.Series, pd.Series]:
    s = s.sort_index()
    year = pd.Series(s.index.get_level_values("fiscal_year"), index=s.index)
    adjacent = year.groupby(level="ticker").shift(1) == year - 1  # a gap year must not feed the average
    prev = s.groupby(level="ticker").shift(1).where(adjacent)
    return ((s + prev) / 2).fillna(s), prev.notna()


def bank_and_other_ratios(wide: pd.DataFrame, subtrack: pd.Series) -> pd.DataFrame:
    """wide: index (ticker, fiscal_year), canonical items in PLN million; subtrack indexed by ticker."""
    w = wide.reindex(
        columns=wide.columns.union(
            pd.Index(
                [
                    "interest_income",
                    "interest_expense",
                    "total_income",
                    "operating_expenses",
                    "credit_impairment",
                    "loans_customers",
                    "deposits_customers",
                    "net_income_parent",
                    "equity_parent",
                    "total_assets",
                    "net_income",
                    "total_equity",
                    "total_liabilities",
                    "revenue",
                    "operating_profit",
                    "depreciation_amortisation",
                    "borrowings",
                    "cash",
                ]
            )
        )
    )
    sub = subtrack.reindex(w.index.get_level_values("ticker")).to_numpy()
    avg_assets, has_prev = _avg(w["total_assets"])
    avg_loans, _ = _avg(w["loans_customers"])
    m = pd.DataFrame(index=w.index)
    m["subtrack"] = sub
    m["roe"] = _div(w["net_income_parent"], w["equity_parent"])
    m["roa"] = _div(w["net_income"], w["total_assets"])
    m["equity_to_assets"] = _div(w["total_equity"], w["total_assets"])
    bank = sub == "bank"
    m["nim"] = _div(w["interest_income"] - w["interest_expense"], avg_assets).where(bank)
    m["cost_income"] = _div(w["operating_expenses"], w["total_income"]).where(bank)
    m["cost_of_risk"] = _div(w["credit_impairment"], avg_loans).where(bank)
    m["loans_to_deposits"] = _div(w["loans_customers"], w["deposits_customers"]).where(bank)
    dc = sub == "debt_collector"
    ebitda = w["operating_profit"] + w["depreciation_amortisation"]
    m["net_debt"] = (w["borrowings"] - w["cash"]).where(dc)
    # accounting EBITDA; the sector KPI (net debt / cash EBITDA) comes from the regulatory seed
    m["net_debt_to_accounting_ebitda"] = _div(w["borrowings"] - w["cash"], ebitda).where(dc & (ebitda > 0))
    m["avg_basis"] = has_prev.map({True: "average", False: "year_end_first_year"})
    return m


def regulatory_wide(reg: pd.DataFrame) -> pd.DataFrame:
    """Seed regulatory metrics (pct -> decimal; PLN_m and ratios unchanged), index (ticker, fiscal_year)."""
    if reg.empty:
        return pd.DataFrame(index=pd.MultiIndex.from_tuples([], names=["ticker", "fiscal_year"]))
    r = reg.assign(value=pd.to_numeric(reg["value"]))
    r.loc[r["unit"] == "pct", "value"] /= 100
    dup = r.duplicated(["ticker", "fiscal_year", "metric"], keep=False)
    if dup.any():
        raise ValueError(
            f"duplicate regulatory rows: {r.loc[dup, ['ticker', 'fiscal_year', 'metric']].values[:5]}"
        )
    return r.pivot(index=["ticker", "fiscal_year"], columns="metric", values="value")
