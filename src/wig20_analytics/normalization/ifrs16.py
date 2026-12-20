"""IFRS 16 lease adjustment: build Reported and Lease-adjusted (ex-IFRS 16) bases for corporates.

Lease-adjusted treats every lease payment as an operating cost and every lease liability as non-debt,
which is how the business looked under IAS 17 operating leases. Notes rarely tag right-of-use
depreciation or lease interest, so two proxies are used and the row is flagged:
- lease principal = cash repayment of lease liabilities (financing cash flow);
- lease interest = lease liabilities x the cost of debt of that year (NBP reference rate + spread).
EBITDA_adj = EBITDA - principal - interest (the IAS 17 rent); EBIT_adj = EBIT - interest, on the view
that right-of-use depreciation roughly equals the principal repaid; finance costs drop by the same
interest, so profit before tax and net income are unchanged.
"""

import pandas as pd

IFRS16_FIRST_YEAR = 2019
BASE_COLUMNS = [
    "revenue",
    "ebitda",
    "ebit",
    "finance_costs",
    "profit_before_tax",
    "net_income",
    "net_income_parent",
    "total_assets",
    "total_liabilities",
    "total_equity",
    "equity_parent",
    "current_assets",
    "current_liabilities",
    "inventories",
    "retained_earnings",
    "cash",
    "net_debt",
    "cfo",
    "capex",
    "fcf",
]


def _col(wide: pd.DataFrame, name: str) -> pd.Series:
    return wide[name] if name in wide.columns else pd.Series(float("nan"), index=wide.index)


def _nearest_year(rates: pd.Series | None, years: pd.Index) -> list[float]:
    """Rate for each row's year; the nearest available year fills gaps (0 when no rates are given)."""
    if rates is None or rates.dropna().empty:
        return [0.0] * len(years)
    r = rates.dropna().sort_index()
    known = [int(y) for y in r.index]
    return [float(r.iloc[min(range(len(known)), key=lambda i: abs(known[i] - int(y)))]) for y in years]


def lease_bases(
    wide: pd.DataFrame, ifrs16_from: pd.Series | None = None, lease_rate: pd.Series | None = None
) -> pd.DataFrame:
    """wide: index (ticker, fiscal_year), columns = canonical items in PLN million.
    ifrs16_from: first IFRS 16 year per ticker for early adopters (default IFRS16_FIRST_YEAR).
    lease_rate: pre-tax cost of debt by calendar year as a decimal (nearest year used when missing).
    Returns long-by-variant frame: index (ticker, fiscal_year, variant), BASE_COLUMNS + lease_basis."""
    c = {
        name: _col(wide, name)
        for name in wide.columns.union(
            pd.Index(
                [
                    "lease_principal_paid",
                    "lease_liabilities",
                    "right_of_use_assets",
                    "depreciation_amortisation",
                    "borrowings",
                    "debt_incl_leases",
                    "capex",
                ]
            )
        )
    }
    year = wide.index.get_level_values("fiscal_year")
    lease_liab = c["lease_liabilities"].fillna(0.0)
    lease_paid = c["lease_principal_paid"]
    rou = c["right_of_use_assets"].fillna(0.0)

    reported = pd.DataFrame(index=wide.index)
    for name in (
        "revenue",
        "finance_costs",
        "profit_before_tax",
        "net_income",
        "net_income_parent",
        "total_assets",
        "total_liabilities",
        "total_equity",
        "equity_parent",
        "current_assets",
        "current_liabilities",
        "inventories",
        "retained_earnings",
        "cash",
        "cfo",
        "capex",
    ):
        reported[name] = _col(wide, name)
    reported["ebit"] = _col(wide, "operating_profit")
    reported["ebitda"] = reported["ebit"] + c["depreciation_amortisation"]
    # Some issuers (BDX, KGH, PGE, TPE) show one balance-sheet line for loans, bonds and leases.
    combined = c["borrowings"].isna() & c["debt_incl_leases"].notna()
    reported["net_debt"] = (c["borrowings"] + lease_liab).where(~combined, c["debt_incl_leases"]) - reported[
        "cash"
    ]
    reported["fcf"] = reported["cfo"] - reported["capex"]

    tickers = wide.index.get_level_values("ticker")
    first = (ifrs16_from if ifrs16_from is not None else pd.Series(dtype=float)).reindex(tickers)
    post = pd.Series(year >= first.fillna(IFRS16_FIRST_YEAR).to_numpy(), index=wide.index)
    has_leases = (lease_liab > 0) | (lease_paid.fillna(0.0) > 0)
    basis = pd.Series("ias17_period", index=wide.index)
    basis[post & ~has_leases] = "no_lease_data"
    basis[post & has_leases & lease_paid.notna()] = "cf_lease_payments_proxy"
    basis[post & has_leases & lease_paid.isna()] = "missing_lease_payments"
    basis[post & combined] = "debt_includes_leases"  # lease split unknown: no adjusted debt or liabilities
    # IFRS 16 years with leases but no CF repayment line cannot be adjusted: leave them empty, not wrong.
    cost = lease_paid.where(post, 0.0).fillna(0.0).where(basis != "missing_lease_payments")
    rate = _nearest_year(lease_rate, year)
    interest = (lease_liab * pd.Series(rate, index=wide.index)).where(post, 0.0).fillna(0.0)
    # with leases but no right-of-use line (MDV 2018 seed) the adjusted balance sheet is unknown
    no_rou = post & has_leases & c["right_of_use_assets"].isna()

    adjusted = reported.copy()
    adjusted["ebitda"] = reported["ebitda"] - cost - interest
    adjusted["ebit"] = reported["ebit"] - interest
    adjusted["finance_costs"] = (reported["finance_costs"] - interest).clip(lower=0)
    adjusted["net_debt"] = c["borrowings"] - reported["cash"]  # all leases excluded in every year
    adjusted["total_assets"] = (reported["total_assets"] - rou.where(post, 0.0)).where(~no_rou)
    adjusted["total_liabilities"] = (reported["total_liabilities"] - lease_liab.where(post, 0.0)).where(
        (basis != "debt_includes_leases") & ~no_rou
    )
    adjusted["cfo"] = reported["cfo"] - cost
    adjusted["fcf"] = adjusted["cfo"] - reported["capex"]

    reported["lease_basis"] = "reported"
    adjusted["lease_basis"] = basis
    out = pd.concat({"reported": reported, "lease_adjusted": adjusted}, names=["variant"])
    return out.reorder_levels(["ticker", "fiscal_year", "variant"]).sort_index()[
        [*BASE_COLUMNS, "lease_basis"]
    ]
