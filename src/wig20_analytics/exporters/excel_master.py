"""Excel Master (EN): Python writes inputs and live formulas, Excel (COM) recalculates and saves.

No computed metric is ever written from Python. Corp_Inputs, Corp_Metrics, Fin_Metrics, the Rates grid,
Control and Checks are formulas that re-implement the engine definitions (analytics/corporates.py,
financials.py, normalization/ifrs16.py), so scripts/audit_excel_master.py is a real cross-check, not a copy.
Missing inputs stay empty ("") and propagate like NaN in pandas; nothing is imputed.
"""

from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.workbook.properties import CalcProperties
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

from wig20_analytics import seed
from wig20_analytics.config import CURATED_DIR, HISTORY_START_YEAR, REPO_ROOT
from wig20_analytics.exporters.parquet import read_table

EXCEL_MASTER = REPO_ROOT / "excel" / "WIG20_Excel_Master.xlsx"

# Wording of the About sheet: (heading, lines). The first entry is the title block.
ABOUT: list[tuple[str, list[str]]] = [
    (
        "WIG20 Financial Health: Excel Master",
        ["Ten-year financial health model for the WIG20 constituents, built on live Excel formulas."],
    ),
    (
        "What this file is",
        [
            "Every ratio is an Excel formula over the Fundamentals sheet. Python only loads source data and "
            "writes the formulas; Excel does all the arithmetic.",
            "scripts/audit_excel_master.py re-checks each metric cell against the Python engine output.",
            "Start on Control: pick a company and a variant to see its ten-year profile.",
        ],
    ),
    (
        "Sources",
        [
            "Financial statements: ESEF/XBRL filings plus hand-checked annual-report values, in PLN million "
            "(foreign-currency reporters: balance sheet at the NBP mid rate on the period end, flows at the "
            "12-month average NBP rate).",
            "Prices and betas: Yahoo Finance weekly returns against the WIG20TR ETF over five years.",
            "Rates: NBP reference rate, Eurostat 10-year yield; equity risk premium from the NYU Stern "
            "(Damodaran) country risk dataset.",
        ],
    ),
    (
        "Variants",
        [
            "Reported: figures as filed under IFRS, leases included (IFRS 16).",
            "Lease-adjusted (ex-IFRS 16): lease payments are an operating cost and lease liabilities are not "
            "debt, as under IAS 17. Lease principal comes from the cash flow statement; lease interest is "
            "estimated as lease liabilities x (NBP reference rate + credit spread). The lease_basis column "
            "says how each adjusted row was built.",
            "Banks, PZU and KRUK sit on the Financials track (Fin_Metrics); no lease adjustment applies.",
        ],
    ),
    (
        "How to read",
        [
            "A blank cell means the input is missing or the ratio is undefined (zero or negative divisor); "
            "missing values are never imputed.",
            "Ratios use year-end balances; NIM and cost of risk use average balances.",
            "Indigo cells on Assumptions and Rates are inputs. On Fin_Metrics the reported KPIs from the "
            "regulatory seed (capital ratios, Solvency II, combined ratio, reported cost of risk, cash "
            "EBITDA and net debt / cash EBITDA) are inputs; every other metric cell is a formula.",
            "The Checks sheet must read OVERALL = OK.",
        ],
    ),
]

BG, INK, INDIGO, TINT = "F7F7F5", "1F2937", "4F46E5", "EEF2FF"
_FONT = "Segoe UI"
_BASE = Font(name=_FONT, size=10, color=INK)
_BOLD = Font(name=_FONT, size=10, bold=True, color=INK)
_HEAD = Font(name=_FONT, size=10, bold=True, color="FFFFFF")
_INPUT = Font(name=_FONT, size=10, color=INDIGO)
_MUTED = Font(name=_FONT, size=9, color="6B7280")
_SECTION = Font(name=_FONT, size=11, bold=True, color=INDIGO)
_BG_FILL = PatternFill("solid", fgColor=BG)
_HEAD_FILL = PatternFill("solid", fgColor=INDIGO)
_TINT_FILL = PatternFill("solid", fgColor=TINT)

CORP_ITEMS = [
    "revenue",
    "operating_profit",
    "depreciation_amortisation",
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
    "lease_principal_paid",
    "lease_liabilities",
    "right_of_use_assets",
    "borrowings",
    "debt_incl_leases",
]
FIN_ITEMS = [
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
    "operating_profit",
    "depreciation_amortisation",
    "borrowings",
    "cash",
]

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_PLN, _PCT, _X, _DATE = "#,##0.0", "0.0%", '0.00"x"', "yyyy-mm-dd"
_FORMATS = {
    _PLN: "ebitda net_debt fcf invested_capital ebit finance_costs cfo lease_cost lease_interest ll0 "
    "cash_ebitda avg_assets avg_loans revenue net_income_parent",
    "#,##0.00": "last_close high_52w low_52w",
    _PCT: "ebitda_margin ebit_margin ros roa roe debt_ratio fcf_conversion dupont_tax_burden "
    "dupont_interest_burden dupont_ebit_margin dupont_roe roic wacc roic_minus_wacc rf erp cost_of_equity "
    "cost_of_debt_pre_tax weight_equity equity_to_assets nim cost_income cost_of_risk loans_to_deposits "
    "combined_ratio combined_ratio_claims_basis cost_of_risk_reported solvency2_ratio tier1_ratio "
    "total_capital_ratio return_ytd return_1y weight_pct",
    _X: "current_ratio quick_ratio net_debt_to_ebitda net_debt_to_equity interest_cover "
    "dupont_asset_turnover "
    "dupont_equity_multiplier net_debt_to_accounting_ebitda net_debt_to_cash_ebitda",
    "0.00": "altman_z2 altman_x1 altman_x2 altman_x3 altman_x4 beta nbp_avg_pct reference_rate_pct",
    "0": "fiscal_year filing_year ifrs16_from ifrs16_year fy_end_month in_row post combined has_leases "
    "no_rou "
    "year",
    "#,##0.000": "value_m value_pln_m",
    _DATE: "period_end listed_since last_date effective_date refreshed_at data_refreshed_through",
}
FORMAT_OF = {name: fmt for fmt, names in _FORMATS.items() for name in names.split()}
FORMAT_OF |= dict.fromkeys([*CORP_ITEMS, *FIN_ITEMS], _PLN)
FORMAT_OF |= dict.fromkeys(MONTHS, "0.00")

CORP_PROFILE = [
    ("EBITDA (PLN m)", "ebitda"),
    ("Net debt (PLN m)", "net_debt"),
    ("Free cash flow (PLN m)", "fcf"),
    ("EBITDA margin", "ebitda_margin"),
    ("ROS", "ros"),
    ("ROA", "roa"),
    ("ROE", "roe"),
    ("Current ratio", "current_ratio"),
    ("Debt ratio", "debt_ratio"),
    ("Net debt / EBITDA", "net_debt_to_ebitda"),
    ("Interest cover", "interest_cover"),
    ("FCF conversion", "fcf_conversion"),
    ("DuPont: tax burden", "dupont_tax_burden"),
    ("DuPont: interest burden", "dupont_interest_burden"),
    ("DuPont: EBIT margin", "dupont_ebit_margin"),
    ("DuPont: asset turnover", "dupont_asset_turnover"),
    ("DuPont: equity multiplier", "dupont_equity_multiplier"),
    ("ROIC", "roic"),
    ("WACC", "wacc"),
    ("ROIC minus WACC", "roic_minus_wacc"),
    ("Altman Z'' score", "altman_z2"),
    ("Altman zone", "altman_zone"),
    ("Lease basis", "lease_basis"),
]
FIN_PROFILE = [
    ("ROE", "roe"),
    ("ROA", "roa"),
    ("Equity / assets", "equity_to_assets"),
    ("Net interest margin", "nim"),
    ("Cost / income", "cost_income"),
    ("Cost of risk", "cost_of_risk"),
    ("Loans / deposits", "loans_to_deposits"),
    ("Net debt (PLN m)", "net_debt"),
    ("Net debt / accounting EBITDA", "net_debt_to_accounting_ebitda"),
    ("Tier 1 ratio", "tier1_ratio"),
    ("Total capital ratio", "total_capital_ratio"),
    ("Solvency II ratio", "solvency2_ratio"),
    ("Combined ratio", "combined_ratio"),
]
TABLES = [
    "companies",
    "fundamentals",
    "corporate_metrics",
    "financial_metrics",
    "wacc",
    "macro",
    "market_summary",
    "ltm",
    "data_quality",
    "meta_refresh",
]
KEY_COLUMNS = ["ticker", "fiscal_year", "variant"]
FIN_METRICS = [
    "roe",
    "roa",
    "equity_to_assets",
    "nim",
    "cost_income",
    "cost_of_risk",
    "loans_to_deposits",
    "net_debt",
    "net_debt_to_accounting_ebitda",
    "avg_basis",
]
# sheets scanned for Excel error values by Checks (Checks itself would be circular)
SCANNED = [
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
]

Col = tuple[str, "str | list[Any]"]  # (header, formula template | values)


def _fmt(name: str) -> str | None:
    return _PLN if name.startswith("i_") else FORMAT_OF.get(name)


def _py(v: Any) -> Any:
    """Scalar for openpyxl: NaN/NaT/NA -> empty cell, numpy/pandas scalars -> Python."""
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    return v.item() if hasattr(v, "item") else v


def _write_df(ws: Any, df: pd.DataFrame, row0: int = 1, col0: int = 1) -> None:
    for j, name in enumerate(df.columns):
        ws.cell(row0, col0 + j, str(name))
    for i, row in enumerate(df.itertuples(index=False), 1):
        for j, v in enumerate(row):
            cell = ws.cell(row0 + i, col0 + j, _py(v))
            if isinstance(cell.value, str) and cell.value.startswith("="):
                cell.data_type = "s"  # source text must never become a formula


def _style(
    ws: Any,
    headers: list[str],
    nrows: int,
    row0: int = 1,
    col0: int = 1,
    inputs: set[str] | None = None,
    widths: dict[str, int] | None = None,
) -> None:
    """Header band, background, fonts, number formats and widths for one block (header at row0)."""
    for j, name in enumerate(headers):
        head = ws.cell(row0, col0 + j)
        head.font, head.fill = _HEAD, _HEAD_FILL
        head.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        width = (widths or {}).get(name, max(10, min(len(name) + 3, 26)))
        ws.column_dimensions[get_column_letter(col0 + j)].width = width
        fmt, font = _fmt(name), (_INPUT if name in (inputs or set()) else _BASE)
        for r in range(row0 + 1, row0 + nrows + 1):
            cell = ws.cell(r, col0 + j)
            cell.font, cell.fill = font, _BG_FILL
            if fmt:
                cell.number_format = fmt


def _sheet_look(ws: Any, freeze: str | None = None) -> None:
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = freeze


def _grid(ws: Any, cols: list[Col], n: int, statics: dict[str, Any] | None = None) -> dict[str, str]:
    """Header in row 1, data rows 2..n+1. A str payload is a formula template: {col} is the same-row cell of
    that column, {col_prev} the cell above, other {NAMES} come from `statics`. A list payload is values."""
    letters = {name: get_column_letter(i) for i, (name, _) in enumerate(cols, 1)}
    for i, (name, _) in enumerate(cols, 1):
        ws.cell(1, i, name)
    for r in range(2, n + 2):
        refs = {k: f"{v}{r}" for k, v in letters.items()}
        refs |= {f"{k}_prev": f"{v}{r - 1}" for k, v in letters.items()}
        refs |= statics or {}
        for i, (_, payload) in enumerate(cols, 1):
            ws.cell(r, i, "=" + payload.format_map(refs) if isinstance(payload, str) else _py(payload[r - 2]))
    return letters


def _div(a: str, b: str, positive: bool = False) -> str:
    """pandas `a / b.where(b != 0)` (`b > 0` if positive): blank when a or b is blank or b is out of range."""
    cond = f"{b}>0" if positive else f"{b}<>0"
    return f'IF(COUNT({a},{b})<2,"",IF({cond},{a}/{b},""))'


def _lookup(values: str, keys: str, key: str) -> str:
    """INDEX/MATCH that stays blank when the target cell is empty (a bare INDEX would return 0)."""
    hit = f"INDEX({values},MATCH({key},{keys},0))"
    return f'IF(ISNUMBER({hit}),{hit},"")'


def _bs_check(a: str, e: str, liab: str) -> str:
    return f'IF(COUNT({a},{e},{liab})<3,"",IF({a}=0,"",IF(ABS(({a}-{e}-{liab})/{a})>BalanceTol,"FAIL","OK")))'


def _pull(item: str) -> Col:
    """One wide-grid input: blank when Fundamentals has no row for ticker x year x item."""
    where = f'tblFund[ticker],{{ticker}},tblFund[fiscal_year],{{fiscal_year}},tblFund[item],"{item}"'
    return item, f'IF(COUNTIFS({where})=0,"",SUMIFS(tblFund[value_pln_m],{where}))'


def _table(ws: Any, name: str, ncols: int, nrows: int) -> None:
    table = Table(displayName=name, ref=f"A1:{get_column_letter(ncols)}{nrows + 1}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
    ws.add_table(table)


def _name(wb: Workbook, name: str, ref: str) -> None:
    wb.defined_names[name] = DefinedName(name, attr_text=ref)


def _about(ws: Any, meta: pd.DataFrame) -> None:
    r = 1
    for k, (heading, lines) in enumerate(ABOUT):
        ws.cell(r, 1, heading).font = Font(name=_FONT, size=16 if k == 0 else 11, bold=True, color=INDIGO)
        r += 1
        for line in lines:
            cell = ws.cell(r, 1, line)
            cell.font, cell.alignment = _BASE, Alignment(wrap_text=True, vertical="top")
            ws.row_dimensions[r].height = 15 * (1 + len(line) // 110)
            r += 1
        r += 1
    m = meta.iloc[0]
    built = (
        f"Built {pd.Timestamp(m['refreshed_at']):%Y-%m-%d %H:%M} with wig20-analytics {m['package_version']}."
    )
    for line in (str(m["label"]), built):
        ws.cell(r, 1, line).font = _BOLD
        r += 1
    ws.column_dimensions["A"].width = 120
    for row in ws.iter_rows(min_row=1, max_row=r, max_col=1):
        row[0].fill = _BG_FILL
    _sheet_look(ws)


def _assumptions(
    wb: Workbook, ws: Any, assumptions: dict[str, float], betas: pd.Series, last_fy: int
) -> None:
    if not {"tax_rate_pl", "credit_spread_bps"} <= assumptions.keys():
        raise KeyError("assumptions.csv must define tax_rate_pl and credit_spread_bps")
    rows: list[tuple[str, str, Any, str, str]] = [  # (parameter, defined name, value, unit, note)
        ("tax_rate_pl", "TaxRate", assumptions["tax_rate_pl"], "ratio", "Statutory CIT rate: NOPAT and WACC"),
        (
            "credit_spread_bps",
            "SpreadBps",
            assumptions["credit_spread_bps"],
            "bps",
            "Cost of debt = NBP rate + spread",
        ),
        (
            "ifrs16_default_year",
            "Ifrs16Year",
            2019,
            "year",
            "First IFRS 16 year unless Companies.ifrs16_from",
        ),
        ("altman_c1", "AltmanC1", 6.56, "coef", "Altman Z'' (1995): (CA - CL) / TA"),
        ("altman_c2", "AltmanC2", 3.26, "coef", "Retained earnings / TA"),
        ("altman_c3", "AltmanC3", 6.72, "coef", "EBIT / TA"),
        ("altman_c4", "AltmanC4", 1.05, "coef", "Equity / total liabilities"),
        ("altman_safe", "AltmanSafe", 2.6, "score", "Above: safe zone"),
        ("altman_distress", "AltmanDistress", 1.1, "score", "Below: distress zone; in between: grey"),
        ("thin_equity_share", "ThinEquity", 0.05, "ratio", "ROE is n/m when equity < this share of assets"),
        ("roe_abs_cap", "RoeCap", 1, "ratio", "ROE is n/m when |ROE| exceeds this"),
        ("balance_tolerance", "BalanceTol", 0.005, "ratio", "A = E + L tolerance, share of total assets"),
        (
            "last_fiscal_year",
            "LastFiscalYear",
            last_fy,
            "year",
            "From meta_refresh; sets the Control year axis",
        ),
    ]
    headers = ["parameter", "value", "unit", "source / note"]
    _write_df(ws, pd.DataFrame([(r[0], r[2], r[3], r[4]) for r in rows], columns=headers))
    _style(ws, headers, len(rows), inputs={"value"}, widths={"source / note": 52, "parameter": 22})
    for i, row in enumerate(rows, 2):
        _name(wb, row[1], f"Assumptions!$B${i}")
    b = betas.rename("beta").rename_axis("ticker").reset_index()
    _write_df(ws, b, 1, 6)
    _style(ws, ["ticker", "beta"], len(b), col0=6, inputs={"beta"})
    ws.cell(len(b) + 3, 6, "beta: engine input from wacc.parquet (5Y weekly vs WIG20TR ETF)").font = _MUTED
    _sheet_look(ws, "A2")


def _rates(ws: Any, nbp: pd.DataFrame, years: list[int], rf: pd.Series, erp: pd.Series) -> None:
    n, d = len(years), len(nbp)
    dates, rates = f"$S$2:$S${d + 1}", f"$T$2:$T${d + 1}"
    cols: list[Col] = [("year", years)]
    for m, name in enumerate(MONTHS, 1):
        end = f"EOMONTH(DATE({{year}},{m},1),0)"  # rate in force at each month end, as in the engine
        cols.append((name, f'IF({end}<MIN({dates}),"",INDEX({rates},MATCH({end},{dates},1)))'))
    cols += [
        ("nbp_avg_pct", 'IF(COUNT({jan}:{dec})=0,"",AVERAGE({jan}:{dec}))'),
        ("cost_of_debt_pre_tax", 'IF({nbp_avg_pct}="","",{nbp_avg_pct}/100+SpreadBps/10000)'),
        ("rf", [rf.get(y) for y in years]),
        ("erp", [erp.get(y) for y in years]),
    ]
    _grid(ws, cols, n)
    _style(ws, [c[0] for c in cols], n, inputs={"year", "rf", "erp"}, widths={"cost_of_debt_pre_tax": 22})
    _write_df(ws, nbp, 1, 19)
    _style(ws, list(nbp.columns), d, col0=19, inputs=set(nbp.columns), widths={"effective_date": 14})
    ws.cell(d + 3, 19, "NBP decisions: macro.parquet. rf, erp: engine inputs (wacc.parquet).").font = _MUTED
    _sheet_look(ws, "B2")


def _corp_inputs(ws: Any, keys: pd.DataFrame) -> dict[str, str]:
    cols: list[Col] = [
        ("ticker", keys["ticker"].tolist()),
        ("fiscal_year", keys["fiscal_year"].tolist()),
        ("key", '{ticker}&"|"&{fiscal_year}'),
        *[_pull(i) for i in CORP_ITEMS],
        ("bs_check", _bs_check("{total_assets}", "{total_equity}", "{total_liabilities}")),
    ]
    letters = _grid(ws, cols, len(keys))
    _style(ws, [c[0] for c in cols], len(keys), widths={"key": 12})
    ws.auto_filter.ref = ws.dimensions
    _sheet_look(ws, "D2")
    return letters


_LEASE_BASIS = (
    'IF({variant}="reported","reported",IF({post}=0,"ias17_period",IF({combined}=1,"debt_includes_leases",'
    'IF({has_leases}=0,"no_lease_data",IF(ISNUMBER({i_lease_principal_paid}),"cf_lease_payments_proxy",'
    '"missing_lease_payments")))))'
)
_NET_DEBT = (
    'IF({variant}="reported",IF(NOT(ISNUMBER({i_cash})),"",IF({combined}=1,{i_debt_incl_leases}-{i_cash},'
    'IF(ISNUMBER({i_borrowings}),{i_borrowings}+{ll0}-{i_cash},""))),'
    'IF(COUNT({i_borrowings},{i_cash})<2,"",{i_borrowings}-{i_cash}))'
)
_DUPONT_CHECK = (
    "IF(COUNT({dupont_tax_burden},{dupont_interest_burden},{dupont_ebit_margin},{dupont_asset_turnover},"
    '{dupont_equity_multiplier},{dupont_roe})<6,"",IF(ABS({dupont_tax_burden}*{dupont_interest_burden}'
    "*{dupont_ebit_margin}*{dupont_asset_turnover}*{dupont_equity_multiplier}-{dupont_roe})"
    '<=0.000000001*MAX(1,ABS({dupont_roe})),"OK","FAIL"))'
)


def _corp_metrics(
    ws: Any, keys: pd.DataFrame, inp: dict[str, str], n_in: int, statics: dict[str, int]
) -> dict[str, str]:
    comp, key = "MATCH({ticker},tblCompanies[ticker],0)", inp["key"]
    year_rng = "Rates!$A$2:$A${N_RATES}"
    metrics: list[Col] = [  # engine: analytics/corporates.py (ratios, wacc) and normalization/ifrs16.py
        ("ticker", keys["ticker"].tolist()),
        ("fiscal_year", keys["fiscal_year"].tolist()),
        ("variant", keys["variant"].tolist()),
        ("lease_basis", _LEASE_BASIS),
        (
            "ebitda",
            'IF(COUNT({i_operating_profit},{i_depreciation_amortisation},{lease_cost})<3,"",'
            "{i_operating_profit}+{i_depreciation_amortisation}-{lease_cost}-{lease_interest})",
        ),
        ("net_debt", _NET_DEBT),
        ("fcf", 'IF(COUNT({cfo},{i_capex})<2,"",{cfo}-{i_capex})'),
        ("ebitda_margin", _div("{ebitda}", "{i_revenue}")),
        ("ebit_margin", _div("{ebit}", "{i_revenue}")),
        ("ros", _div("{i_net_income}", "{i_revenue}")),
        ("roa", _div("{i_net_income}", "{total_assets}")),
        ("roe", _div("{i_net_income_parent}", "{i_equity_parent}")),
        ("current_ratio", _div("{i_current_assets}", "{i_current_liabilities}")),
        (
            "quick_ratio",
            'IF(COUNT({i_current_assets},{i_current_liabilities})<2,"",IF({i_current_liabilities}=0,"",'
            "({i_current_assets}-N({i_inventories}))/{i_current_liabilities}))",
        ),
        ("debt_ratio", _div("{total_liabilities}", "{total_assets}")),
        ("net_debt_to_ebitda", _div("{net_debt}", "{ebitda}", positive=True)),
        ("net_debt_to_equity", _div("{net_debt}", "{i_total_equity}")),
        ("interest_cover", _div("{ebit}", "{finance_costs}")),
        ("fcf_conversion", _div("{fcf}", "{ebitda}", positive=True)),
        ("dupont_tax_burden", _div("{i_net_income}", "{i_profit_before_tax}")),
        ("dupont_interest_burden", _div("{i_profit_before_tax}", "{ebit}")),
        ("dupont_ebit_margin", "{ebit_margin}"),
        ("dupont_asset_turnover", _div("{i_revenue}", "{total_assets}")),
        ("dupont_equity_multiplier", _div("{total_assets}", "{i_total_equity}")),
        ("dupont_roe", _div("{i_net_income}", "{i_total_equity}")),
        ("invested_capital", 'IF(COUNT({i_total_equity},{net_debt})<2,"",{i_total_equity}+{net_debt})'),
        (
            "roic",
            'IF(COUNT({ebit},{invested_capital})<2,"",IF({invested_capital}>0,'
            '{ebit}*(1-TaxRate)/{invested_capital},""))',
        ),
        (
            "altman_z2",
            'IF(COUNT({altman_x1},{altman_x2},{altman_x3},{altman_x4})<4,"",AltmanC1*{altman_x1}'
            "+AltmanC2*{altman_x2}+AltmanC3*{altman_x3}+AltmanC4*{altman_x4})",
        ),
        (
            "altman_zone",
            'IF(NOT(ISNUMBER({altman_z2})),"n/a",IF({altman_z2}>AltmanSafe,"safe",'
            'IF({altman_z2}>=AltmanDistress,"grey","distress")))',
        ),
        (
            "roe_flag",
            "IF(IF(COUNT({i_total_equity},{total_assets})=2,{i_total_equity}<ThinEquity*{total_assets},FALSE),"
            '"n/m",IF(IF(ISNUMBER({roe}),ABS({roe})>RoeCap,FALSE),"n/m","ok"))',
        ),
        ("beta", _lookup("Assumptions!$G$2:$G${N_BETA}", "Assumptions!$F$2:$F${N_BETA}", "{ticker}")),
        ("rf", _lookup("Rates!$P$2:$P${N_RATES}", year_rng, "{fiscal_year}")),
        ("erp", _lookup("Rates!$Q$2:$Q${N_RATES}", year_rng, "{fiscal_year}")),
        ("cost_of_equity", 'IF(COUNT({rf},{beta},{erp})<3,"",{rf}+{beta}*{erp})'),
        ("cost_of_debt_pre_tax", _lookup("Rates!$O$2:$O${N_RATES}", year_rng, "{fiscal_year}")),
        (
            "weight_equity",
            'IF(COUNT({i_total_equity},{net_debt})<2,"",IF({i_total_equity}>0,'
            '{i_total_equity}/({i_total_equity}+MAX({net_debt},0)),""))',
        ),
        (
            "wacc",
            'IF(COUNT({weight_equity},{cost_of_equity},{cost_of_debt_pre_tax})<3,"",'
            "{weight_equity}*{cost_of_equity}+(1-{weight_equity})*{cost_of_debt_pre_tax}*(1-TaxRate))",
        ),
        ("roic_minus_wacc", 'IF(COUNT({roic},{wacc})<2,"",{roic}-{wacc})'),
    ]
    work: list[Col] = [  # workings: inputs pulled from Corp_Inputs, lease mechanics, Altman terms, checks
        ("key", '{ticker}&"|"&{fiscal_year}&"|"&{variant}'),
        ("in_row", f'MATCH({{ticker}}&"|"&{{fiscal_year}},Corp_Inputs!${key}$2:${key}${n_in + 1},0)'),
        *[
            (f"i_{item}", f"INDEX(Corp_Inputs!${inp[item]}$2:${inp[item]}${n_in + 1},{{in_row}})")
            for item in CORP_ITEMS
        ],
        (
            "ifrs16_year",
            f"IF(ISNUMBER(INDEX(tblCompanies[ifrs16_from],{comp})),INDEX(tblCompanies[ifrs16_from],{comp}),"
            "Ifrs16Year)",
        ),
        ("post", "IF({fiscal_year}>={ifrs16_year},1,0)"),
        ("combined", "IF(AND(NOT(ISNUMBER({i_borrowings})),ISNUMBER({i_debt_incl_leases})),1,0)"),
        ("ll0", "N({i_lease_liabilities})"),
        ("has_leases", "IF(OR({ll0}>0,N({i_lease_principal_paid})>0),1,0)"),
        ("no_rou", "IF(AND({post}=1,{has_leases}=1,NOT(ISNUMBER({i_right_of_use_assets}))),1,0)"),
        (
            "lease_cost",
            'IF({variant}="reported",0,IF({lease_basis}="missing_lease_payments","",'
            "IF({post}=1,N({i_lease_principal_paid}),0)))",
        ),
        ("lease_interest", 'IF(OR({variant}="reported",{post}=0),0,{ll0}*{cost_of_debt_pre_tax})'),
        ("ebit", 'IF(ISNUMBER({i_operating_profit}),{i_operating_profit}-{lease_interest},"")'),
        (
            "finance_costs",
            'IF(NOT(ISNUMBER({i_finance_costs})),"",IF({variant}="reported",{i_finance_costs},'
            "MAX({i_finance_costs}-{lease_interest},0)))",
        ),
        (
            "total_assets",
            'IF(NOT(ISNUMBER({i_total_assets})),"",IF({variant}="reported",{i_total_assets},IF({no_rou}=1,"",'
            "{i_total_assets}-IF({post}=1,N({i_right_of_use_assets}),0))))",
        ),
        (
            "total_liabilities",
            'IF(NOT(ISNUMBER({i_total_liabilities})),"",IF({variant}="reported",{i_total_liabilities},'
            'IF(OR({lease_basis}="debt_includes_leases",{no_rou}=1),"",'
            "{i_total_liabilities}-IF({post}=1,{ll0},0))))",
        ),
        ("cfo", 'IF(COUNT({i_cfo},{lease_cost})<2,"",{i_cfo}-{lease_cost})'),
        (
            "altman_x1",
            'IF(COUNT({i_current_assets},{i_current_liabilities},{total_assets})<3,"",IF({total_assets}=0,"",'
            "({i_current_assets}-{i_current_liabilities})/{total_assets}))",
        ),
        ("altman_x2", _div("{i_retained_earnings}", "{total_assets}")),
        ("altman_x3", _div("{ebit}", "{total_assets}")),
        ("altman_x4", _div("{i_total_equity}", "{total_liabilities}")),
        ("dupont_check", _DUPONT_CHECK),
    ]
    cols = metrics + work
    letters = _grid(ws, cols, len(keys), statics)
    _style(ws, [c[0] for c in cols], len(keys), widths={"lease_basis": 24, "key": 22})
    ws.auto_filter.ref = ws.dimensions
    _sheet_look(ws, "E2")
    return letters


def _fin_metrics(ws: Any, fin: pd.DataFrame) -> dict[str, str]:
    reg = [c for c in fin.columns if c not in {"ticker", "fiscal_year", "subtrack", *FIN_METRICS}]
    adjacent = "AND({ticker_prev}={ticker},{fiscal_year_prev}={fiscal_year}-1)"
    prev_ok = "AND({prev_adjacent}=1,ISNUMBER({%s_prev}))"

    def bank(expr: str, den: str, *cells: str) -> str:
        return f'IF(COUNT({",".join(cells)})<{len(cells)},"",IF(OR({{subtrack}}<>"bank",{den}=0),"",{expr}))'

    def avg(item: str) -> str:
        return (
            f'IF(NOT(ISNUMBER({{{item}}})),"",IF({prev_ok % item},({{{item}}}+{{{item}_prev}})/2,{{{item}}}))'
        )

    ebitda = "({operating_profit}+{depreciation_amortisation})"
    cols: list[Col] = [  # engine: analytics/financials.py
        ("ticker", fin["ticker"].tolist()),
        ("fiscal_year", fin["fiscal_year"].tolist()),
        ("subtrack", "INDEX(tblCompanies[subtrack],MATCH({ticker},tblCompanies[ticker],0))"),
        ("roe", _div("{net_income_parent}", "{equity_parent}")),
        ("roa", _div("{net_income}", "{total_assets}")),
        ("equity_to_assets", _div("{total_equity}", "{total_assets}")),
        (
            "nim",
            bank(
                "({interest_income}-{interest_expense})/{avg_assets}",
                "{avg_assets}",
                "{interest_income}",
                "{interest_expense}",
                "{avg_assets}",
            ),
        ),
        (
            "cost_income",
            bank(
                "{operating_expenses}/{total_income}",
                "{total_income}",
                "{operating_expenses}",
                "{total_income}",
            ),
        ),
        (
            "cost_of_risk",
            bank("{credit_impairment}/{avg_loans}", "{avg_loans}", "{credit_impairment}", "{avg_loans}"),
        ),
        (
            "loans_to_deposits",
            bank(
                "{loans_customers}/{deposits_customers}",
                "{deposits_customers}",
                "{loans_customers}",
                "{deposits_customers}",
            ),
        ),
        (
            "net_debt",
            'IF({subtrack}<>"debt_collector","",IF(COUNT({borrowings},{cash})<2,"",{borrowings}-{cash}))',
        ),
        (
            "net_debt_to_accounting_ebitda",
            'IF({subtrack}<>"debt_collector","",IF(COUNT({borrowings},{cash},{operating_profit},'
            f'{{depreciation_amortisation}})<4,"",IF({ebitda}>0,({{borrowings}}-{{cash}})/{ebitda},"")))',
        ),
        ("avg_basis", f'IF({prev_ok % "total_assets"},"average","year_end_first_year")'),
        *[(c, fin[c].tolist()) for c in reg],  # regulatory seed ratios: inputs
        ("key", '{ticker}&"|"&{fiscal_year}'),
        ("prev_adjacent", f"IF({adjacent},1,0)"),
        ("avg_assets", avg("total_assets")),
        ("avg_loans", avg("loans_customers")),
        *[_pull(i) for i in FIN_ITEMS],
        ("bs_check", _bs_check("{total_assets}", "{total_equity}", "{total_liabilities}")),
    ]
    letters = _grid(ws, cols, len(fin))
    _style(ws, [c[0] for c in cols], len(fin), inputs=set(reg), widths={"net_debt_to_accounting_ebitda": 28})
    ws.auto_filter.ref = ws.dimensions
    _sheet_look(ws, "D2")
    return letters


def _profile_block(
    ws: Any,
    top: int,
    title: str,
    sheet: str,
    letters: dict[str, str],
    n: int,
    rows: list[tuple[str, str]],
    by_variant: bool,
) -> int:
    """Years across (formulas), one source-row lookup per year, one INDEX/MATCH per metric cell."""
    ws.cell(top, 1, title).font = _SECTION
    head, src = top + 1, top + 2
    for c, text in ((1, "Metric"), (2, "Column in " + sheet)):
        ws.cell(head, c, text)
    ws.cell(src, 1, "Source row (blank = no data for the year)").font = _MUTED
    key_rng = f"{sheet}!${letters['key']}$2:${letters['key']}${n + 1}"
    last = get_column_letter(len(letters))
    table, header = f"{sheet}!$A$2:${last}${n + 1}", f"{sheet}!$A$1:${last}$1"
    for j in range(10):
        col = get_column_letter(3 + j)
        ws.cell(head, 3 + j, "=LastFiscalYear-9" if j == 0 else f"={get_column_letter(2 + j)}{head}+1")
        key = f'$B$4&"|"&{col}${head}' + ('&"|"&$B$5' if by_variant else "")
        ws.cell(src, 3 + j, f'=IF(COUNTIF({key_rng},{key})=0,"",MATCH({key},{key_rng},0))').font = _MUTED
    for c in range(1, 13):
        h = ws.cell(head, c)
        h.font, h.fill, h.alignment = _HEAD, _HEAD_FILL, Alignment(horizontal="center")
    for i, (label, key_name) in enumerate(rows, src + 1):
        ws.cell(i, 1, label).font = _BASE
        ws.cell(i, 2, key_name).font = _MUTED
        for j in range(10):
            col = get_column_letter(3 + j)
            cell = ws.cell(
                i, 3 + j, f'=IF({col}${src}="","",INDEX({table},{col}${src},MATCH($B{i},{header},0)))'
            )
            cell.font = _BASE
            if fmt := _fmt(key_name):
                cell.number_format = fmt
            cell.alignment = Alignment(horizontal="right")
    return src + len(rows) + 2


def _control(
    ws: Any,
    label: str,
    default: str,
    n_comp: int,
    corp: tuple[dict[str, str], int],
    fin: tuple[dict[str, str], int],
) -> None:
    ws.cell(1, 1, "WIG20 company profile").font = Font(name=_FONT, size=16, bold=True, color=INDIGO)
    ws.cell(2, 1, label).font = _MUTED
    for r, text, value in ((4, "Company (ticker)", default), (5, "Variant", "reported")):
        ws.cell(r, 1, text).font = _BOLD
        cell = ws.cell(r, 2, value)
        cell.font, cell.fill = Font(name=_FONT, size=10, bold=True, color=INDIGO), _TINT_FILL
    pick = "MATCH($B$4,tblCompanies[ticker],0)"
    for r, text, col in ((6, "Name", "name"), (7, "Track", "track")):
        ws.cell(r, 1, text).font = _BOLD
        ws.cell(r, 2, f"=INDEX(tblCompanies[{col}],{pick})").font = _BASE
    companies = DataValidation(type="list", formula1=f"=Companies!$A$2:$A${n_comp + 1}", allow_blank=False)
    variant = DataValidation(type="list", formula1='"reported,lease_adjusted"', allow_blank=False)
    for dv, cell in ((companies, "B4"), (variant, "B5")):
        ws.add_data_validation(dv)
        dv.add(cell)
    corp_rows = [r for r in CORP_PROFILE if r[1] in corp[0]]
    fin_rows = [r for r in FIN_PROFILE if r[1] in fin[0]]
    nxt = _profile_block(
        ws,
        9,
        "Corporate profile (Track = corporate; uses Variant)",
        "Corp_Metrics",
        corp[0],
        corp[1],
        corp_rows,
        True,
    )
    last = _profile_block(
        ws, nxt, "Financial profile (Track = financial)", "Fin_Metrics", fin[0], fin[1], fin_rows, False
    )
    for row in ws.iter_rows(min_row=1, max_row=last, max_col=12):
        for cell in row:
            if cell.fill.fill_type is None:
                cell.fill = _BG_FILL
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 30
    for j in range(10):
        ws.column_dimensions[get_column_letter(3 + j)].width = 12
    _sheet_look(ws, "C4")


def _checks(
    ws: Any,
    wb: Workbook,
    inp: dict[str, str],
    n_in: int,
    cm: dict[str, str],
    n_cm: int,
    fl: dict[str, str],
    n_fin: int,
    n_rates: int,
) -> None:
    def rng(sheet: str, letters: dict[str, str], col: str, n: int) -> str:
        return f"{sheet}!${letters[col]}$2:${letters[col]}${n + 1}"

    in_items = f"Corp_Inputs!${inp[CORP_ITEMS[0]]}$1:${inp[CORP_ITEMS[-1]]}$1"
    fin_items = f"Fin_Metrics!${fl[FIN_ITEMS[0]]}$1:${fl[FIN_ITEMS[-1]]}$1"
    checks: list[tuple[str, str, Any]] = [
        (
            "Balance sheet A = E + L fails (corporates)",
            f'COUNTIF({rng("Corp_Inputs", inp, "bs_check", n_in)},"FAIL")',
            0,
        ),
        (
            "Balance sheet A = E + L fails (financials)",
            f'COUNTIF({rng("Fin_Metrics", fl, "bs_check", n_fin)},"FAIL")',
            0,
        ),
        (
            "Corp_Inputs numeric cells = Fundamentals corporate rows",
            f"COUNT(Corp_Inputs!${inp[CORP_ITEMS[0]]}$2:${inp[CORP_ITEMS[-1]]}${n_in + 1})",
            f'SUMPRODUCT(COUNTIFS(tblFund[track],"corporate",tblFund[item],{in_items}))',
        ),
        (
            "Fin_Metrics numeric inputs = Fundamentals financial rows",
            f"COUNT(Fin_Metrics!${fl[FIN_ITEMS[0]]}$2:${fl[FIN_ITEMS[-1]]}${n_fin + 1})",
            f'SUMPRODUCT(COUNTIFS(tblFund[track],"financial",tblFund[item],{fin_items}))',
        ),
        (
            "Corp_Metrics rows linked to Corp_Inputs",
            f"COUNT({rng('Corp_Metrics', cm, 'in_row', n_cm)})",
            f"ROWS({rng('Corp_Metrics', cm, 'ticker', n_cm)})",
        ),
        (
            "Corp_Metrics reported rows = lease-adjusted rows",
            f'COUNTIF({rng("Corp_Metrics", cm, "variant", n_cm)},"reported")',
            f'COUNTIF({rng("Corp_Metrics", cm, "variant", n_cm)},"lease_adjusted")',
        ),
        (
            "DuPont product = ROE: fails",
            f'COUNTIF({rng("Corp_Metrics", cm, "dupont_check", n_cm)},"FAIL")',
            0,
        ),
        (
            "Fundamentals rows with a known track",
            'COUNTIFS(tblFund[track],"corporate")+COUNTIFS(tblFund[track],"financial")',
            "ROWS(tblFund[ticker])",
        ),
        (
            "Companies with a known track",
            'COUNTIFS(tblCompanies[track],"corporate")+COUNTIFS(tblCompanies[track],"financial")',
            "ROWS(tblCompanies[ticker])",
        ),
        ("Rates: NBP average available for every year", f"COUNT(Rates!$N$2:$N${n_rates + 1})", n_rates),
        ("Assumptions: tax rate and credit spread numeric", "COUNT(TaxRate,SpreadBps)", 2),
    ]
    for name in SCANNED:
        sheet = wb[name]
        area = f"{name}!$A$1:${get_column_letter(sheet.max_column)}${sheet.max_row}"
        checks.append((f"Error cells on {name}", f"SUMPRODUCT(--ISERROR({area}))", 0))
    ws.cell(1, 1, "Checks").font = Font(name=_FONT, size=16, bold=True, color=INDIGO)
    ws.cell(3, 1, "OVERALL").font = _BOLD
    top, last = 6, 5 + len(checks)
    ws.cell(3, 2, f'=IF(COUNTIF(D{top}:D{last},"OK")=ROWS(D{top}:D{last}),"OK","FAIL")').font = _BOLD
    for j, h in enumerate(["Check", "Observed", "Expected", "Status"], 1):
        ws.cell(5, j, h)
    for i, (label, observed, expected) in enumerate(checks, top):
        ws.cell(i, 1, label)
        ws.cell(i, 2, f"={observed}")
        ws.cell(i, 3, f"={expected}" if isinstance(expected, str) else expected)
        ws.cell(i, 4, f'=IF(OR(ISERROR(B{i}),ISERROR(C{i})),"FAIL",IF(B{i}=C{i},"OK","FAIL"))')
    _style(ws, ["Check", "Observed", "Expected", "Status"], len(checks), row0=5, widths={"Check": 58})
    for row in ws.iter_rows(min_row=1, max_row=last, max_col=4):
        for cell in row:
            if cell.fill.fill_type is None:
                cell.fill = _BG_FILL
    for area in (f"D{top}:D{last}", "B3"):
        ws.conditional_formatting.add(
            area, CellIsRule(operator="equal", formula=['"FAIL"'], font=Font(color="B91C1C", bold=True))
        )
        ws.conditional_formatting.add(
            area, CellIsRule(operator="equal", formula=['"OK"'], font=Font(color="047857", bold=True))
        )
    _sheet_look(ws, "A6")


def build_workbook(tables: dict[str, pd.DataFrame], assumptions: dict[str, float]) -> Workbook:
    """Workbook with inputs and formulas only (no cached values until Excel recalculates it)."""
    companies, fund, meta = tables["companies"], tables["fundamentals"], tables["meta_refresh"]
    cm, fm, w = tables["corporate_metrics"], tables["financial_metrics"], tables["wacc"]
    rf, erp, beta = (
        w.groupby(k)[c] for k, c in (("fiscal_year", "rf"), ("fiscal_year", "erp"), ("ticker", "beta"))
    )
    if any((g.nunique() > 1).any() for g in (rf, erp, beta)):
        raise ValueError("wacc.parquet: rf/erp must be one value per year and beta one value per ticker")
    nbp = tables["macro"].query("series == 'nbp_reference_rate'")
    if nbp.empty:
        raise ValueError("macro.parquet has no nbp_reference_rate series")
    nbp = pd.DataFrame(
        {"effective_date": pd.to_datetime(nbp["period"]), "reference_rate_pct": nbp["value"].to_numpy()}
    ).sort_values("effective_date")

    wb = Workbook()
    names = ["About", "Control", "Companies", "Fundamentals", "Assumptions", "Rates", "Corp_Inputs",
             "Corp_Metrics", "Fin_Metrics", "Market", "Data_Quality", "Checks"]  # fmt: skip
    ws = {n: wb.create_sheet(n) for n in names}
    del wb["Sheet"]
    wb.calculation = CalcProperties(fullCalcOnLoad=True)

    _about(ws["About"], meta)
    _write_df(ws["Companies"], companies)
    _style(
        ws["Companies"], list(companies.columns), len(companies), widths={"name": 30, "note": 40, "lei": 24}
    )
    _table(ws["Companies"], "tblCompanies", len(companies.columns), len(companies))
    _sheet_look(ws["Companies"], "B2")

    lead = ["ticker", "fiscal_year", "item", "value_pln_m", "track"]
    fund = fund.assign(track=fund["ticker"].map(companies.set_index("ticker")["track"]))
    fund = fund[lead + [c for c in fund.columns if c not in lead]]
    _write_df(ws["Fundamentals"], fund)
    _style(ws["Fundamentals"], list(fund.columns), len(fund),
           widths={"source_ref": 40, "source_detail": 40, "item": 26})  # fmt: skip
    _table(ws["Fundamentals"], "tblFund", len(fund.columns), len(fund))
    _sheet_look(ws["Fundamentals"], "E2")

    last_fy = (
        int(meta["last_fiscal_year"].iloc[0]) if "last_fiscal_year" in meta else int(cm["fiscal_year"].max())
    )
    years = list(
        range(
            min(HISTORY_START_YEAR, int(cm["fiscal_year"].min())),
            max(last_fy, pd.Timestamp(meta["data_refreshed_through"].iloc[0]).year) + 1,
        )
    )
    betas = beta.first()
    _assumptions(wb, ws["Assumptions"], assumptions, betas, last_fy)
    _rates(ws["Rates"], nbp, years, rf.first(), erp.first())

    in_keys = cm[["ticker", "fiscal_year"]].drop_duplicates().sort_values(["ticker", "fiscal_year"])
    cm_keys = cm[KEY_COLUMNS].sort_values(KEY_COLUMNS, ascending=[True, True, False])  # reported first
    fin = fm.sort_values(["ticker", "fiscal_year"])
    inp = _corp_inputs(ws["Corp_Inputs"], in_keys)
    statics = {"N_RATES": len(years) + 1, "N_BETA": len(betas) + 1}
    cml = _corp_metrics(ws["Corp_Metrics"], cm_keys, inp, len(in_keys), statics)
    fl = _fin_metrics(ws["Fin_Metrics"], fin)
    uncovered = (set(cm.columns) | set(w.columns)) - set(cml) | set(fm.columns) - set(fl)
    if uncovered:
        raise ValueError(f"curated columns without an Excel column: {sorted(uncovered)}")

    mk = ws["Market"]
    ms, ltm = tables["market_summary"], tables["ltm"]
    mk.cell(1, 1, "Market summary (engine input: market_summary.parquet)").font = _SECTION
    _write_df(mk, ms, 2)
    _style(mk, list(ms.columns), len(ms), row0=2, inputs=set(ms.columns))
    top = len(ms) + 5
    mk.cell(top - 1, 1, "LTM headline items, PLN m (engine input: ltm.parquet)").font = _SECTION
    _write_df(mk, ltm, top)
    _style(
        mk,
        list(ltm.columns),
        len(ltm),
        row0=top,
        inputs=set(ltm.columns),
        widths={"method": 30, "period_end": 12},
    )
    _sheet_look(mk, "A3")
    dq = tables["data_quality"]
    _write_df(ws["Data_Quality"], dq)
    _style(ws["Data_Quality"], list(dq.columns), len(dq), widths={"check": 28, "detail": 90})
    _sheet_look(ws["Data_Quality"], "A2")

    default = str(cm["ticker"].iloc[0])
    _control(
        ws["Control"],
        str(meta["label"].iloc[0]),
        default,
        len(companies),
        (cml, len(cm_keys)),
        (fl, len(fin)),
    )
    _checks(ws["Checks"], wb, inp, len(in_keys), cml, len(cm_keys), fl, len(fin), len(years))
    wb.active = 1  # open on Control
    return wb


def recalculate(path: Path) -> None:
    """Open in Excel (COM), recalculate everything, save, and always quit Excel. Windows only."""
    import win32com.client  # optional extra "excel"; imported here so building the file needs no Windows

    app = win32com.client.DispatchEx("Excel.Application")
    app.Visible = False
    app.DisplayAlerts = False
    book = None
    try:
        book = app.Workbooks.Open(str(path.resolve()))
        app.CalculateFull()
        book.Save()
    finally:
        if book is not None:
            book.Close(SaveChanges=False)
        app.Quit()


def export(
    curated_dir: Path = CURATED_DIR,
    out: Path = EXCEL_MASTER,
    recalc: bool = True,
    assumptions: dict[str, float] | None = None,
) -> Path:
    tables = {n: t for n in TABLES if (t := read_table(n, curated_dir)) is not None}
    if missing := sorted(set(TABLES) - tables.keys()):
        raise FileNotFoundError(f"curated tables missing in {curated_dir}: {missing}; run `wig20 refresh`")
    wb = build_workbook(tables, assumptions or seed.assumptions())
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    if recalc:
        recalculate(out)
    return out
