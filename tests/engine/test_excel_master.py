"""Excel Master generator: structure and formulas only (offline, no Excel COM)."""

import re
import sys
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

from wig20_analytics.exporters.excel_master import CORP_ITEMS, FIN_ITEMS, TABLES, build_workbook, export

ASSUMPTIONS = {"tax_rate_pl": 0.19, "credit_spread_bps": 150.0, "beta_window_years": 5.0}
SHEETS = [
    "About",
    "Control",
    "Companies",
    "Fundamentals",
    "Assumptions",
    "Rates",
    "Corp_Inputs",
    "Corp_Metrics",
    "Fin_Metrics",
    "Market",
    "Data_Quality",
    "Checks",
]


def _tables() -> dict[str, pd.DataFrame]:
    companies = pd.DataFrame(
        {
            "ticker": ["AAA", "BBB", "CCC"],
            "name": ["Alpha", "Beta", "Gamma Bank"],
            "isin": ["PLAAA0000019", "PLBBB0000011", "PLCCC0000013"],
            "lei": pd.array([None, None, None], dtype="string"),
            "yahoo": ["AAA.WA", "BBB.WA", "CCC.WA"],
            "track": ["corporate", "corporate", "financial"],
            "subtrack": [None, None, "bank"],
            "report_currency": ["PLN"] * 3,
            "fy_end_month": [12] * 3,
            "listed_since": pd.to_datetime(["2010-01-01"] * 3),
            "ifrs16_from": [None, 2018.0, None],
            "note": pd.array([None, None, None], dtype="string"),
        }
    )
    rows = []
    for t, items in (("AAA", CORP_ITEMS), ("BBB", CORP_ITEMS[:12]), ("CCC", FIN_ITEMS)):
        for fy in (2024, 2025):
            for k, item in enumerate(items):
                rows.append((t, fy, pd.Timestamp(f"{fy}-12-31"), item, 100.0 + k, "PLN", 100.0 + k, "seed"))
    fund = pd.DataFrame(
        rows,
        columns=[
            "ticker",
            "fiscal_year",
            "period_end",
            "item",
            "value_m",
            "currency",
            "value_pln_m",
            "source",
        ],
    ).assign(source_ref="=evil()", source_detail="x", filing_year=lambda d: d["fiscal_year"] + 1)
    keys = pd.DataFrame(
        [(t, fy, v) for t in ("AAA", "BBB") for fy in (2024, 2025) for v in ("lease_adjusted", "reported")],
        columns=["ticker", "fiscal_year", "variant"],
    )
    corp = keys.assign(ebitda=1.0, roe=0.1, wacc=0.08, lease_basis="reported", altman_zone="grey")
    wacc = keys.assign(
        beta=1.1,
        rf=0.05,
        erp=0.06,
        cost_of_equity=0.1,
        cost_of_debt_pre_tax=0.03,
        weight_equity=0.5,
        wacc=0.08,
    )
    fin = pd.DataFrame(
        {
            "ticker": ["CCC", "CCC"],
            "fiscal_year": [2024, 2025],
            "subtrack": ["bank", "bank"],
            "roe": [0.1, 0.1],
            "nim": [0.03, 0.03],
            "tier1_ratio": [0.15, 0.16],
        }
    )
    macro = pd.DataFrame(
        {
            "series": ["nbp_reference_rate", "nbp_reference_rate", "pl_10y_yield"],
            "period": ["2015-03-05", "2024-10-01", "2024-01"],
            "value": [1.5, 5.75, 5.5],
            "source": ["NBP", "NBP", "Eurostat"],
        }
    )
    meta = pd.DataFrame(
        {
            "refreshed_at": [pd.Timestamp("2026-01-02 10:00")],
            "data_refreshed_through": [pd.Timestamp("2025-12-31")],
            "label": ["Data Refreshed Through: 2025-12-31"],
            "package_version": ["0.1.0"],
            "last_fiscal_year": [2025],
        }
    )
    return {
        "companies": companies,
        "fundamentals": fund,
        "corporate_metrics": corp,
        "financial_metrics": fin,
        "wacc": wacc,
        "macro": macro,
        "market_summary": pd.DataFrame({"symbol": ["AAA.WA"], "last_close": [10.0], "return_ytd": [0.1]}),
        "ltm": pd.DataFrame(
            {"ticker": ["AAA"], "period_end": [pd.Timestamp("2026-09-30")], "revenue": [1.0]}
        ),
        "data_quality": pd.DataFrame(
            {
                "check": ["source_mix"],
                "severity": ["info"],
                "ticker": [None],
                "fiscal_year": [float("nan")],
                "detail": ["seed=1"],
            }
        ),
        "meta_refresh": meta,
    }


def _headers(ws: object) -> dict[str, int]:
    return {c.value: c.column_letter for c in ws[1]}


def test_sheets_tables_and_named_inputs() -> None:
    tables = _tables()
    wb = build_workbook(tables, ASSUMPTIONS)
    assert wb.sheetnames == SHEETS
    assert wb["Fundamentals"].tables["tblFund"].ref == f"A1:L{len(tables['fundamentals']) + 1}"
    assert "tblCompanies" in wb["Companies"].tables
    assert {"TaxRate", "SpreadBps", "LastFiscalYear"} <= set(wb.defined_names)
    assert wb["Assumptions"]["B2"].value == 0.19


def test_corp_metrics_holds_formulas_only() -> None:
    wb = build_workbook(_tables(), ASSUMPTIONS)
    ws = wb["Corp_Metrics"]
    keys = {"ticker", "fiscal_year", "variant"}
    h = _headers(ws)
    assert keys <= set(h)
    for name, letter in h.items():
        if name in keys:
            continue
        for r in range(2, ws.max_row + 1):
            v = ws[f"{letter}{r}"].value
            assert isinstance(v, str) and v.startswith("="), f"{name} row {r} is a hard-coded value"
    assert [ws[f"C{r}"].value for r in (2, 3)] == ["reported", "lease_adjusted"]


def test_selected_formulas_follow_engine_definitions() -> None:
    wb = build_workbook(_tables(), ASSUMPTIONS)
    ws, h = wb["Corp_Metrics"], _headers(wb["Corp_Metrics"])
    e, rev = f"{h['ebitda']}2", f"{h['i_revenue']}2"
    assert ws[f"{h['ebitda_margin']}2"].value == f'=IF(COUNT({e},{rev})<2,"",IF({rev}<>0,{e}/{rev},""))'
    nd, eb = f"{h['net_debt']}2", f"{h['ebitda']}2"
    assert ws[f"{h['net_debt_to_ebitda']}2"].value == (f'=IF(COUNT({nd},{eb})<2,"",IF({eb}>0,{nd}/{eb},""))')
    assert "missing_lease_payments" in ws[f"{h['lease_cost']}2"].value
    assert "TaxRate" in ws[f"{h['roic']}2"].value and "AltmanSafe" in ws[f"{h['altman_zone']}2"].value
    inputs = wb["Corp_Inputs"]["D2"].value
    assert inputs.startswith(
        '=IF(COUNTIFS(tblFund[ticker],A2,tblFund[fiscal_year],B2,tblFund[item],"revenue")=0,"",'
    )
    assert "SUMIFS(tblFund[value_pln_m]" in inputs


def test_fin_metrics_average_basis_uses_row_above() -> None:
    wb = build_workbook(_tables(), ASSUMPTIONS)
    ws, h = wb["Fin_Metrics"], _headers(wb["Fin_Metrics"])
    ta = h["total_assets"]
    assert f"{ta}2" in ws[f"{h['avg_assets']}3"].value and f"{ta}3" in ws[f"{h['avg_assets']}3"].value
    assert ws[f"{h['tier1_ratio']}2"].value == 0.15  # regulatory ratios are inputs, not formulas
    assert str(ws[f"{h['nim']}2"].value).startswith("=")


def test_control_dropdowns_and_checks_overall() -> None:
    wb = build_workbook(_tables(), ASSUMPTIONS)
    lists = {dv.formula1 for dv in wb["Control"].data_validations.dataValidation}
    assert lists == {"=Companies!$A$2:$A$4", '"reported,lease_adjusted"'}
    ws = wb["Checks"]
    assert ws["A3"].value == "OVERALL" and ws["B3"].value.startswith("=IF(COUNTIF(D6:D")
    assert any("ISERROR" in str(c.value) for row in ws.iter_rows() for c in row)


def test_source_text_never_becomes_a_formula() -> None:
    cell = build_workbook(_tables(), ASSUMPTIONS)["Fundamentals"]["J2"]
    assert cell.value == "=evil()" and cell.data_type == "s"


def test_unmapped_curated_column_is_rejected() -> None:
    tables = _tables()
    tables["corporate_metrics"] = tables["corporate_metrics"].assign(brand_new_metric=1.0)
    with pytest.raises(ValueError, match="brand_new_metric"):
        build_workbook(tables, ASSUMPTIONS)


def test_export_without_recalc_needs_no_windows(tmp_path: Path) -> None:
    curated = tmp_path / "curated"
    curated.mkdir()
    for name, df in _tables().items():
        df.to_parquet(curated / f"{name}.parquet", index=False)
    out = export(curated, tmp_path / "x" / "master.xlsx", recalc=False, assumptions=ASSUMPTIONS)
    assert load_workbook(out).sheetnames == SHEETS
    assert "win32com" not in sys.modules
    (curated / "ltm.parquet").unlink()
    with pytest.raises(FileNotFoundError, match="ltm"):
        export(curated, tmp_path / "y.xlsx", recalc=False, assumptions=ASSUMPTIONS)
    assert set(TABLES) == set(_tables())


def test_cli_excel_command_offers_no_recalc() -> None:
    from typer.testing import CliRunner

    from wig20_analytics.cli import app

    help_text = CliRunner().invoke(app, ["excel", "--help"]).output
    assert "--no-recalc" in re.sub(r"\x1b\[[0-9;]*m", "", help_text)  # CI forces Rich colours
