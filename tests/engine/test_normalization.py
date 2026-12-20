import pandas as pd
import pytest

from wig20_analytics.normalization import canonical, ifrs16, statements


def _fact(
    concept: str,
    value: float,
    end: str,
    start: str | None = None,
    dims: bool = False,
    unit: str = "iso4217:PLN",
) -> dict[str, object]:
    return {
        "concept": concept,
        "value": value,
        "unit": unit,
        "period_type": "duration" if start else "instant",
        "period_start": pd.Timestamp(start) if start else pd.NaT,
        "period_end": pd.Timestamp(end),
        "has_dimensions": dims,
    }


ITEMS = pd.DataFrame(
    {
        "item": ["revenue", "borrowings", "total_assets"],
        "period_type": ["duration", "instant", "instant"],
        "concepts": [
            "Revenue;RevenueFromContractsWithCustomers",
            "Borrowings;NoncurrentX+CurrentX",
            "Assets",
        ],
    }
)
NO_OVERRIDES = pd.DataFrame(columns=["item", "concepts"])


def test_parse_expression_default_prefix_and_sums() -> None:
    assert canonical.parse_expression("A+-B;x:C;0") == [
        [("ifrs-full:A", 1.0), ("ifrs-full:B", -1.0)],
        [("x:C", 1.0)],
        [("0", 1.0)],
    ]
    assert canonical.parse_expression("") == []


def test_fiscal_year_majority_rule() -> None:
    ends = pd.Series(pd.to_datetime(["2025-12-31", "2026-01-31", "2025-09-30"]))
    assert canonical.fiscal_year_of(ends).tolist() == [2025, 2025, 2025]


def test_map_facts_alternatives_sums_and_filters() -> None:
    facts = pd.DataFrame(
        [
            _fact("ifrs-full:RevenueFromContractsWithCustomers", 100e6, "2024-12-31", "2024-01-01"),
            _fact("ifrs-full:RevenueFromContractsWithCustomers", 90e6, "2023-12-31", "2023-01-01"),
            _fact("ifrs-full:RevenueFromContractsWithCustomers", 30e6, "2024-12-31", "2024-10-01"),  # quarter
            _fact("ifrs-full:RevenueFromContractsWithCustomers", 60e6, "2024-12-31", "2024-01-01", dims=True),
            _fact("ifrs-full:NoncurrentX", 7e6, "2024-12-31"),
            _fact("ifrs-full:CurrentX", 3e6, "2024-12-31"),
            _fact("ifrs-full:Assets", 500e6, "2024-12-31"),
            _fact("ifrs-full:Assets", 450e6, "2023-12-31"),
        ]
    )
    out = canonical.map_facts(facts, ITEMS, NO_OVERRIDES).set_index(["period_end", "item"])["value"]
    assert out[(pd.Timestamp("2024-12-31"), "revenue")] == 100e6
    assert out[(pd.Timestamp("2023-12-31"), "revenue")] == 90e6
    assert out[(pd.Timestamp("2024-12-31"), "borrowings")] == 10e6
    assert (pd.Timestamp("2023-12-31"), "borrowings") not in out.index  # partial sum is not a value
    assert out[(pd.Timestamp("2023-12-31"), "total_assets")] == 450e6


def test_map_facts_override_and_single_currency() -> None:
    facts = pd.DataFrame(
        [_fact("abc:Debt", 5e6, "2024-12-31"), _fact("ifrs-full:Revenue", 1.0, "2024-12-31", "2024-01-01")]
    )
    ov = pd.DataFrame({"item": ["borrowings"], "concepts": ["abc:Debt"]})
    out = canonical.map_facts(facts, ITEMS, ov)
    assert out.loc[out["item"] == "borrowings", "value"].item() == 5e6
    extra = [
        _fact("ifrs-full:Assets", 1.0, "2024-12-31", unit="iso4217:EUR"),  # 'selected data in EUR'
        _fact("ifrs-full:Assets", 2.0, "2024-12-31", unit="iso4217:PLN/xbrli:shares"),  # per-share unit
        _fact("ifrs-full:Assets", 9e6, "2024-12-31"),
    ]
    out = canonical.map_facts(pd.concat([facts, pd.DataFrame(extra)]), ITEMS, NO_OVERRIDES)
    assert set(out["currency"]) == {"PLN"}
    assert out.loc[out["item"] == "total_assets", "value"].item() == 9e6


def test_combine_priorities() -> None:
    esef = pd.DataFrame(
        {
            "ticker": ["AAA"] * 3,
            "filing_year": [2021, 2020, 2020],
            "period_end": pd.to_datetime(["2020-12-31", "2020-12-31", "2019-12-31"]),
            "item": ["revenue"] * 3,
            "value": [110e6, 100e6, 80e6],
            "currency": ["PLN"] * 3,
            "concept": ["ifrs-full:Revenue"] * 3,
            "url": ["u21", "u20", "u20"],
        }
    )
    seed = pd.DataFrame(
        {
            "ticker": ["AAA", "AAA"],
            "fiscal_year": [2019, 2018],
            "period_end": pd.to_datetime(["2019-12-31", "2018-12-31"]),
            "item": ["revenue", "revenue"],
            "value_m": [79.0, 70.0],
            "currency": ["PLN", "PLN"],
            "source_url": ["s", "s"],
            "source_doc": ["AR", "AR"],
            "page": ["5", "6"],
        }
    )
    out = statements.combine(esef, seed).set_index("fiscal_year")
    assert out.loc[2020, "value_pln_m"] == 110.0 and out.loc[2020, "source_ref"] == "u21"  # restated wins
    assert out.loc[2019, "source"] == "esef"  # ESEF beats seed
    assert out.loc[2018, "source"] == "seed" and out.loc[2018, "source_detail"] == "p. 6 AR"


def test_convert_to_pln_instant_vs_flow() -> None:
    items = pd.DataFrame({"item": ["cash", "revenue"], "period_type": ["instant", "duration"]})
    fx = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-12-30", "2025-03-31", "2025-09-30"]),
            "currency": "EUR",
            "mid": [4.0, 4.2, 4.4],
        }
    )
    df = pd.DataFrame(
        {
            "ticker": "PCO",
            "period_end": pd.Timestamp("2025-09-30"),
            "item": ["cash", "revenue"],
            "value_m": [10.0, 10.0],
            "currency": "EUR",
            "value_pln_m": [10.0, 10.0],
        }
    )
    out = statements.convert_to_pln(df, items, fx).set_index("item")["value_pln_m"]
    assert out["cash"] == pytest.approx(44.0)
    assert out["revenue"] == pytest.approx(10 * (4.0 + 4.2 + 4.4) / 3)
    with pytest.raises(ValueError, match="no NBP"):
        statements.convert_to_pln(df.assign(currency="USD"), items, fx)


def _wide(rows: dict[tuple[str, int], dict[str, float]]) -> pd.DataFrame:
    w = pd.DataFrame.from_dict(rows, orient="index")
    w.index = pd.MultiIndex.from_tuples(w.index, names=["ticker", "fiscal_year"])
    return w


BASE = {
    "revenue": 1000.0,
    "operating_profit": 100.0,
    "depreciation_amortisation": 50.0,
    "borrowings": 200.0,
    "lease_liabilities": 80.0,
    "right_of_use_assets": 75.0,
    "cash": 30.0,
    "lease_principal_paid": 20.0,
    "cfo": 160.0,
    "capex": 60.0,
    "total_assets": 900.0,
    "total_liabilities": 500.0,
    "total_equity": 400.0,
}


def test_lease_bases_post_ifrs16() -> None:
    b = ifrs16.lease_bases(_wide({("AAA", 2020): BASE}))
    rep, adj = b.loc[("AAA", 2020, "reported")], b.loc[("AAA", 2020, "lease_adjusted")]
    assert rep["ebitda"] == 150 and rep["net_debt"] == 250 and rep["fcf"] == 100
    assert adj["ebitda"] == 130 and adj["net_debt"] == 170 and adj["cfo"] == 140 and adj["fcf"] == 80
    assert adj["total_assets"] == 825 and adj["total_liabilities"] == 420
    assert adj["lease_basis"] == "cf_lease_payments_proxy"


def test_lease_bases_pre_ifrs16_and_missing_payments() -> None:
    w = _wide({("AAA", 2018): BASE, ("BBB", 2021): {**BASE, "lease_principal_paid": float("nan")}})
    b = ifrs16.lease_bases(w)
    pre = b.loc[("AAA", 2018, "lease_adjusted")]
    assert pre["lease_basis"] == "ias17_period" and pre["ebitda"] == 150 and pre["total_assets"] == 900
    assert pre["net_debt"] == 170  # IAS 17 finance leases excluded too, for one definition across years
    miss = b.loc[("BBB", 2021, "lease_adjusted")]
    assert miss["lease_basis"] == "missing_lease_payments" and pd.isna(miss["ebitda"])


def test_lease_bases_early_adopter() -> None:
    w = _wide({("MDV", 2018): {**BASE, "lease_principal_paid": float("nan")}, ("AAA", 2018): BASE})
    b = ifrs16.lease_bases(w, pd.Series({"MDV": 2018.0}))
    assert b.loc[("MDV", 2018, "lease_adjusted"), "lease_basis"] == "missing_lease_payments"
    assert b.loc[("AAA", 2018, "lease_adjusted"), "lease_basis"] == "ias17_period"


def test_normalize_signs_for_negative_cost_filers() -> None:
    end = pd.Timestamp("2020-12-31")
    df = pd.DataFrame(
        {
            "period_end": end,
            "item": [
                "interest_expense",
                "credit_impairment",
                "income_tax",
                "profit_before_tax",
                "net_income",
            ],
            "value": [-647.0, -500.0, -622.0, 1725.0, 1103.0],
            "currency": "PLN",
            "concept": "x",
        }
    )
    out = canonical.normalize_signs(df).set_index("item")["value"]
    assert out["interest_expense"] == 647 and out["credit_impairment"] == 500 and out["income_tax"] == 622


def test_normalize_signs_keeps_release_for_positive_cost_filers() -> None:
    df = pd.DataFrame(
        {
            "period_end": pd.Timestamp("2020-12-31"),
            "item": ["interest_expense", "credit_impairment"],
            "value": [100.0, -20.0],
            "currency": "PLN",
            "concept": "x",
        }
    )
    out = canonical.normalize_signs(df).set_index("item")["value"]
    assert out["credit_impairment"] == -20  # a net release stays negative


def test_map_facts_period_start_fix_for_misdated_annual_contexts() -> None:
    facts = pd.DataFrame(
        [
            _fact("ifrs-full:Revenue", 100e6, "2021-12-31", "2021-12-01"),  # issuer tagged 1-31 Dec
            _fact("ifrs-full:Assets", 500e6, "2021-12-31"),
        ]
    )
    out = canonical.map_facts(facts, ITEMS, NO_OVERRIDES).set_index("item")
    assert out.loc["revenue", "value"] == 100e6
    assert str(out.loc["revenue", "concept"]).endswith("[period-start-fix]")


def test_map_facts_subtraction_and_zero_constant() -> None:
    facts = pd.DataFrame(
        [
            _fact("ifrs-full:NoncurrentX", 7e6, "2024-12-31"),
            _fact("ifrs-full:CurrentX", 3e6, "2024-12-31"),
            _fact("ifrs-full:Revenue", 1.0, "2024-12-31", "2024-01-01"),
        ]
    )
    ov = pd.DataFrame({"item": ["borrowings", "total_assets"], "concepts": ["NoncurrentX+-CurrentX", "0"]})
    out = canonical.map_facts(facts, ITEMS, ov).set_index("item")["value"]
    assert out["borrowings"] == 4e6 and out["total_assets"] == 0.0


def test_lease_bases_combined_debt_and_lease_line() -> None:
    row = {**BASE, "borrowings": float("nan"), "lease_liabilities": float("nan"), "debt_incl_leases": 280.0}
    b = ifrs16.lease_bases(_wide({("TPE", 2022): row}))
    assert b.loc[("TPE", 2022, "reported"), "net_debt"] == 250  # 280 - 30 cash
    adj = b.loc[("TPE", 2022, "lease_adjusted")]
    assert adj["lease_basis"] == "debt_includes_leases"
    assert pd.isna(adj["net_debt"]) and pd.isna(adj["total_liabilities"]) and adj["ebitda"] == 130


def test_combine_ignores_years_older_than_the_comparative() -> None:
    esef = pd.DataFrame(
        {
            "ticker": ["DNP"],
            "filing_year": [2020],
            "period_end": pd.to_datetime(["2018-12-31"]),
            "item": ["net_income"],
            "value": [344.859e6],
            "currency": ["PLN"],
            "concept": ["x"],
            "url": ["u"],
        }
    )
    seed = pd.DataFrame(
        {
            "ticker": ["DNP"],
            "fiscal_year": [2018],
            "period_end": pd.to_datetime(["2018-12-31"]),
            "item": ["net_income"],
            "value_m": [307.554],
            "currency": ["PLN"],
            "source_url": ["s"],
            "source_doc": ["AR 2018"],
            "page": ["5"],
        }
    )
    out = statements.combine(esef, seed)
    assert out["value_pln_m"].item() == 307.554 and out["source"].item() == "seed"


def test_lease_interest_proxy_adjusts_ebitda_ebit_and_finance_costs() -> None:
    w = _wide({("AAA", 2020): {**BASE, "finance_costs": 10.0}})
    adj = ifrs16.lease_bases(w, lease_rate=pd.Series({2019: 0.04, 2021: 0.06, 2020: 0.05})).loc[
        ("AAA", 2020, "lease_adjusted")
    ]
    interest = 80 * 0.05
    assert adj["ebitda"] == pytest.approx(150 - 20 - interest)
    assert adj["ebit"] == pytest.approx(100 - interest) and adj["finance_costs"] == pytest.approx(
        10 - interest
    )


def test_lease_bases_unknown_balance_sheet_without_rou_and_ias17_liabilities() -> None:
    w = _wide({("MDV", 2018): {**BASE, "right_of_use_assets": float("nan")}, ("AAA", 2017): BASE})
    b = ifrs16.lease_bases(w, pd.Series({"MDV": 2018.0}))
    mdv = b.loc[("MDV", 2018, "lease_adjusted")]
    assert pd.isna(mdv["total_assets"]) and pd.isna(mdv["total_liabilities"])
    assert b.loc[("AAA", 2017, "lease_adjusted"), "total_liabilities"] == 500  # IAS 17: no lease deduction
