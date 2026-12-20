"""Non-financial corporates: ratios on Reported and Lease-adjusted bases (year-end balances).

All ratios use year-end balance-sheet values (one convention across the 10-year window);
NOPAT uses the statutory Polish CIT rate from assumptions.csv.
"""

import numpy as np
import pandas as pd

# Altman Z'' (1995, non-manufacturing / emerging markets form without the +3.25 constant).
ALTMAN_Z2_SAFE, ALTMAN_Z2_DISTRESS = 2.6, 1.1


def _div(a: pd.Series, b: pd.Series) -> pd.Series:
    """Ratio that is NaN (not inf) when the denominator is zero or missing."""
    return a / b.where(b != 0)


def ratios(bases: pd.DataFrame, tax_rate: float) -> pd.DataFrame:
    """bases: output of normalization.ifrs16.lease_bases. Returns the same index with metric columns."""
    b = bases
    m = pd.DataFrame(index=b.index)
    m["ebitda"] = b["ebitda"]
    m["net_debt"] = b["net_debt"]
    m["fcf"] = b["fcf"]
    m["ebitda_margin"] = _div(b["ebitda"], b["revenue"])
    m["ebit_margin"] = _div(b["ebit"], b["revenue"])
    m["ros"] = _div(b["net_income"], b["revenue"])
    m["roa"] = _div(b["net_income"], b["total_assets"])
    m["roe"] = _div(b["net_income_parent"], b["equity_parent"])
    m["current_ratio"] = _div(b["current_assets"], b["current_liabilities"])
    m["quick_ratio"] = _div(b["current_assets"] - b["inventories"].fillna(0.0), b["current_liabilities"])
    m["debt_ratio"] = _div(b["total_liabilities"], b["total_assets"])
    m["net_debt_to_ebitda"] = _div(b["net_debt"], b["ebitda"]).where(b["ebitda"] > 0)
    m["net_debt_to_equity"] = _div(b["net_debt"], b["total_equity"])
    m["interest_cover"] = _div(b["ebit"], b["finance_costs"])
    m["fcf_conversion"] = _div(b["fcf"], b["ebitda"]).where(b["ebitda"] > 0)
    # 5-factor DuPont on total net income / total equity, so the product equals ROE exactly.
    m["dupont_tax_burden"] = _div(b["net_income"], b["profit_before_tax"])
    m["dupont_interest_burden"] = _div(b["profit_before_tax"], b["ebit"])
    m["dupont_ebit_margin"] = m["ebit_margin"]
    m["dupont_asset_turnover"] = _div(b["revenue"], b["total_assets"])
    m["dupont_equity_multiplier"] = _div(b["total_assets"], b["total_equity"])
    m["dupont_roe"] = _div(b["net_income"], b["total_equity"])
    invested = b["total_equity"] + b["net_debt"]
    m["invested_capital"] = invested
    m["roic"] = _div(b["ebit"] * (1 - tax_rate), invested).where(invested > 0)
    x1 = _div(b["current_assets"] - b["current_liabilities"], b["total_assets"])
    x2 = _div(b["retained_earnings"], b["total_assets"])
    x3 = _div(b["ebit"], b["total_assets"])
    x4 = _div(b["total_equity"], b["total_liabilities"])
    m["altman_z2"] = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4
    m["altman_zone"] = np.select(
        [
            m["altman_z2"] > ALTMAN_Z2_SAFE,
            m["altman_z2"] >= ALTMAN_Z2_DISTRESS,
            m["altman_z2"] < ALTMAN_Z2_DISTRESS,
        ],
        ["safe", "grey", "distress"],
        default="n/a",
    )
    thin_equity = (b["total_equity"] < 0.05 * b["total_assets"]) | (m["roe"].abs() > 1)
    m["roe_flag"] = np.where(thin_equity, "n/m", "ok")  # ROE on near-zero equity is not meaningful
    m["lease_basis"] = b["lease_basis"]
    return m


def wacc(
    bases: pd.DataFrame,
    betas: pd.Series,
    rf_by_year: pd.Series,
    erp_by_year: pd.Series,
    ref_rate_by_year: pd.Series,
    spread_bps: float,
    tax_rate: float,
) -> pd.DataFrame:
    """CAPM WACC per ticker/year/variant (inputs in percent, output as decimals).

    shortcut: book-value weights (equity vs net debt) and one current 5Y beta for all years;
    upgrade to market-cap weights and rolling betas once share counts per year are in the data.
    """
    idx = bases.index
    ticker = idx.get_level_values("ticker")
    year = idx.get_level_values("fiscal_year")

    def by_year(s: pd.Series) -> np.ndarray:
        # nearest available year when a year is missing (e.g. no January 2016 ERP dataset)
        s = s.dropna().sort_index()
        if s.empty:
            return np.full(len(year), np.nan)
        return np.array([s.iloc[int(np.argmin(np.abs(s.index.to_numpy() - y)))] for y in year], dtype=float)

    out = pd.DataFrame(index=idx)
    out["beta"] = betas.reindex(ticker).to_numpy()
    out["rf"] = by_year(rf_by_year) / 100
    out["erp"] = by_year(erp_by_year) / 100
    out["cost_of_equity"] = out["rf"] + out["beta"] * out["erp"]
    out["cost_of_debt_pre_tax"] = by_year(ref_rate_by_year) / 100 + spread_bps / 10_000
    debt = bases["net_debt"].clip(lower=0)
    equity = bases["total_equity"].where(bases["total_equity"] > 0)
    w_e = equity / (equity + debt)
    out["weight_equity"] = w_e
    out["wacc"] = w_e * out["cost_of_equity"] + (1 - w_e) * out["cost_of_debt_pre_tax"] * (1 - tax_rate)
    return out
