import numpy as np
import pandas as pd
import pytest

from wig20_analytics.analytics import corporates, financials, ltm, market
from wig20_analytics.normalization import ifrs16
from wig20_analytics.validation.checks import run_checks


def _wide(rows: dict[tuple[str, int], dict[str, float]]) -> pd.DataFrame:
    w = pd.DataFrame.from_dict(rows, orient="index")
    w.index = pd.MultiIndex.from_tuples(w.index, names=["ticker", "fiscal_year"])
    return w


CORP = {
    "revenue": 1000.0,
    "operating_profit": 100.0,
    "depreciation_amortisation": 50.0,
    "finance_costs": 20.0,
    "profit_before_tax": 80.0,
    "net_income": 60.0,
    "net_income_parent": 55.0,
    "total_assets": 900.0,
    "total_liabilities": 500.0,
    "total_equity": 400.0,
    "equity_parent": 380.0,
    "current_assets": 300.0,
    "current_liabilities": 200.0,
    "inventories": 100.0,
    "retained_earnings": 150.0,
    "cash": 30.0,
    "borrowings": 200.0,
    "cfo": 160.0,
    "capex": 60.0,
}


def test_corporate_ratios_and_dupont_identity() -> None:
    m = corporates.ratios(ifrs16.lease_bases(_wide({("AAA", 2018): CORP})), tax_rate=0.19)
    r = m.loc[("AAA", 2018, "reported")]
    assert r["current_ratio"] == 1.5 and r["quick_ratio"] == 1.0
    assert r["roe"] == pytest.approx(55 / 380) and r["ros"] == pytest.approx(0.06)
    assert r["net_debt_to_ebitda"] == pytest.approx(170 / 150) and r["interest_cover"] == 5.0
    product = np.prod(
        [
            r[f"dupont_{k}"]
            for k in ("tax_burden", "interest_burden", "ebit_margin", "asset_turnover", "equity_multiplier")
        ]
    )
    assert product == pytest.approx(r["dupont_roe"]) and r["dupont_roe"] == pytest.approx(60 / 400)
    assert r["roic"] == pytest.approx(100 * 0.81 / (400 + 170))
    z = 6.56 * 100 / 900 + 3.26 * 150 / 900 + 6.72 * 100 / 900 + 1.05 * 400 / 500
    assert r["altman_z2"] == pytest.approx(z) and r["altman_zone"] == "safe"  # 2.86 > 2.6


def test_ratio_zero_denominator_is_nan_not_inf() -> None:
    m = corporates.ratios(
        ifrs16.lease_bases(_wide({("AAA", 2018): {**CORP, "current_liabilities": 0.0}})), 0.19
    )
    assert pd.isna(m.loc[("AAA", 2018, "reported"), "current_ratio"])


def test_wacc_book_weights_and_nearest_year() -> None:
    bases = ifrs16.lease_bases(_wide({("AAA", 2016): CORP}))
    w = corporates.wacc(
        bases,
        betas=pd.Series({"AAA": 1.2}),
        rf_by_year=pd.Series({2016: 3.0}),
        erp_by_year=pd.Series({2017: 6.0, 2020: 5.0}),  # no 2016 -> nearest year 2017
        ref_rate_by_year=pd.Series({2016: 1.5}),
        spread_bps=150,
        tax_rate=0.19,
    ).loc[("AAA", 2016, "reported")]
    ke, kd, we = 0.03 + 1.2 * 0.06, 0.03, 400 / 570
    assert w["cost_of_equity"] == pytest.approx(ke)
    assert w["wacc"] == pytest.approx(we * ke + (1 - we) * kd * 0.81)


def test_bank_ratios_use_adjacent_year_average_only() -> None:
    rows = {
        ("BNK", 2019): {
            "interest_income": 10.0,
            "interest_expense": 2.0,
            "total_assets": 100.0,
            "loans_customers": 60.0,
        },
        ("BNK", 2020): {
            "interest_income": 12.0,
            "interest_expense": 2.0,
            "total_assets": 120.0,
            "loans_customers": 70.0,
            "credit_impairment": 1.3,
            "operating_expenses": 4.0,
            "total_income": 10.0,
        },
        ("BNK", 2022): {
            "interest_income": 15.0,
            "interest_expense": 3.0,
            "total_assets": 150.0,
            "loans_customers": 80.0,
        },
    }
    m = financials.bank_and_other_ratios(_wide(rows), pd.Series({"BNK": "bank"}))
    assert m.loc[("BNK", 2020), "nim"] == pytest.approx(10 / 110)
    assert m.loc[("BNK", 2020), "cost_of_risk"] == pytest.approx(1.3 / 65)
    assert m.loc[("BNK", 2020), "cost_income"] == pytest.approx(0.4)
    assert m.loc[("BNK", 2022), "nim"] == pytest.approx(12 / 150)  # 2021 missing: no average with 2020
    assert m.loc[("BNK", 2022), "avg_basis"] == "year_end_first_year"


def test_regulatory_pct_to_decimal_and_duplicates() -> None:
    reg = pd.DataFrame(
        {
            "ticker": ["PZU", "KRU"],
            "fiscal_year": [2024, 2024],
            "metric": ["solvency2_ratio", "cash_ebitda"],
            "value": [227.0, 2370.0],
            "unit": ["pct", "PLN_m"],
        }
    )
    w = financials.regulatory_wide(reg)
    assert w.loc[("PZU", 2024), "solvency2_ratio"] == pytest.approx(2.27)
    assert w.loc[("KRU", 2024), "cash_ebitda"] == 2370.0
    with pytest.raises(ValueError, match="duplicate"):
        financials.regulatory_wide(pd.concat([reg, reg]))


def test_ltm_fy_plus_ytd() -> None:
    fund = pd.DataFrame(
        {
            "ticker": "AAA",
            "fiscal_year": 2025,
            "item": ["revenue", "operating_profit", "depreciation_amortisation", "net_income_parent"],
            "value_pln_m": [100.0, 20.0, 5.0, 10.0],
        }
    )
    q = pd.DataFrame(
        {
            "ticker": "AAA",
            "period": ["YTD2026"] * 7 + ["YTD2025"] * 4,
            "period_end": pd.to_datetime(["2026-09-30"] * 7 + ["2025-09-30"] * 4),
            "item": [
                "revenue",
                "operating_profit",
                "depreciation_amortisation",
                "net_income_parent",
                "borrowings",
                "lease_liabilities",
                "cash",
                "revenue",
                "operating_profit",
                "depreciation_amortisation",
                "net_income_parent",
            ],
            "value_pln_m": [80.0, 18.0, 4.0, 9.0, 50.0, 10.0, 15.0, 70.0, 15.0, 3.0, 7.0],
        }
    )
    r = ltm.ltm(fund, q).iloc[0]
    assert r["revenue"] == 110 and r["ebitda"] == 29 and r["net_income_parent"] == 12 and r["net_debt"] == 45


def test_weekly_beta_recovers_known_beta() -> None:
    rng = np.random.default_rng(0)
    dates = pd.bdate_range("2021-01-01", "2025-12-31")
    r = rng.normal(0, 0.01, len(dates))
    px = pd.concat(
        [
            pd.DataFrame({"date": dates, "symbol": "IDX", "adj_close": 100 * np.cumprod(1 + r)}),
            pd.DataFrame({"date": dates, "symbol": "AAA", "adj_close": 100 * np.cumprod(1 + 1.5 * r)}),
        ]
    )
    beta = market.weekly_beta(px, "IDX", pd.Timestamp("2025-12-31"))
    assert beta["AAA"] == pytest.approx(1.5, abs=0.15)


def test_checks_flag_unbalanced_sheet_and_missing_years() -> None:
    fund = pd.DataFrame(
        {
            "ticker": "AAA",
            "fiscal_year": 2024,
            "item": ["total_assets", "total_equity", "total_liabilities"],
            "value_pln_m": [100.0, 40.0, 50.0],
            "source": "seed",
        }
    )
    comp = pd.DataFrame(
        {"ticker": ["AAA"], "track": ["financial"], "listed_since": pd.to_datetime(["2020-01-01"])}
    )
    dq = run_checks(fund, comp, 2024, 2025)
    assert {"assets_eq_equity_plus_liabilities", "missing_fundamentals", "source_mix"} <= set(dq["check"])
    assert dq.loc[dq["check"] == "assets_eq_equity_plus_liabilities", "severity"].item() == "error"


def test_checks_bank_items_and_tax_reconciliation() -> None:
    items = [
        "total_assets",
        "total_equity",
        "total_liabilities",
        "net_income",
        "profit_before_tax",
        "income_tax",
    ]
    fund = pd.DataFrame(
        {
            "ticker": "BNK",
            "fiscal_year": 2024,
            "item": items,
            "value_pln_m": [100.0, 10.0, 90.0, 5.0, 10.0, 2.0],
            "source": "esef",
        }
    )
    comp = pd.DataFrame(
        {
            "ticker": ["BNK"],
            "track": ["financial"],
            "subtrack": ["bank"],
            "listed_since": pd.to_datetime(["2000-01-01"]),
        }
    )
    dq = run_checks(fund, comp, 2024, 2024)
    missing = dq.loc[dq["check"] == "missing_fundamentals", "detail"].item()
    assert "deposits_customers" in missing and "total_income" in missing
    assert dq.loc[dq["check"] == "tax_reconciliation", "detail"].item() == "NI - (PBT - tax) = -3.0 PLN m"


def test_ltm_picks_latest_period_by_date_and_combined_debt() -> None:
    q = pd.DataFrame(
        {
            "ticker": "PCO",
            "period": ["YTD2025", "FY2026", "FY2026", "FY2026"],
            "period_end": pd.to_datetime(["2025-06-30", "2026-09-30", "2026-09-30", "2026-09-30"]),
            "item": ["revenue", "revenue", "debt_incl_leases", "cash"],
            "value_pln_m": [1.0, 500.0, 90.0, 10.0],
        }
    )
    r = ltm.ltm(pd.DataFrame(columns=["ticker", "fiscal_year", "item", "value_pln_m"]), q).iloc[0]
    assert r["method"] == "full_fiscal_year" and r["revenue"] == 500 and r["net_debt"] == 80


def test_roe_flag_on_thin_equity() -> None:
    m = corporates.ratios(ifrs16.lease_bases(_wide({("AAA", 2018): {**CORP, "total_equity": 20.0}})), 0.19)
    assert m.loc[("AAA", 2018, "reported"), "roe_flag"] == "n/m"
