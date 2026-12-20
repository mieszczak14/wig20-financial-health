# Methodology

This page documents how every number in the curated tables, the Excel Master, the Power BI model and the DOCX reports is produced. The code is the reference: function names and file paths are given so each rule can be checked against its source. Caveats that apply to the whole project are collected in the README under [Known limits](../README.md#known-limits) and are only referred to here.

## 1. Scope and conventions

- Universe: the 20 companies in the WIG20 index at the time of the last refresh, 2016 to the latest fiscal year plus year-to-date (YTD) figures. A company listed after 2016 starts at its debut year (`listed_since` in `data/seed/companies.csv`). The constant `HISTORY_START_YEAR = 2016` is in `config.py`.
- Two tracks. Corporates use the full ratio set. Financials are banks, the insurer (PZU) and the debt collector (KRUK), and use the set in section 8.
- Statements are consolidated IFRS. Amounts are stored in millions of the reporting currency and in PLN millions (`value_pln_m`).
- Ratios are stored as decimals (0.15 means 15%). Multiples such as net debt to EBITDA are stored as plain numbers.
- All balance-sheet ratios use year-end balances. The only averages are the bank ratios that divide a flow by assets or loans (section 8).
- Fiscal year labelling: for a 12-month year, the fiscal year is the calendar year containing most of its months. A period ending in June or later gets the year of its end date, an earlier end gets the previous year (`fiscal_year_of` in `normalization/canonical.py`). LPP and Modivo (MDV) close in January, so a year ending January 2020 is fiscal 2019. The 330 to 400 day window below also admits LPP's 13-month 2019.
- One calculation engine. Python writes the Parquet tables. The Excel Master recomputes every ratio with live formulas over its Fundamentals sheet, using named constants for the thresholds below, and `scripts/audit_excel_master.py` compares each formula result with the Parquet table and fails on any difference. Power BI reads stored values and does not recompute ratios. The DOCX exporter stops if its numbers differ from the recalculated Excel Master.

## 2. From filings to canonical line items

### 2.1 Canonical items

Every statement line used downstream is a canonical item, defined by one row of `data/seed/canonical_items.csv`: its name, the track it applies to (`all`, `corporate` or `financial`), the statement (income statement, balance sheet, cash flow), whether it is a duration or an instant, and a mapping expression over IFRS taxonomy concepts. The full list with meanings is in the [data dictionary](data_dictionary.md#fundamentals).

The expression syntax is parsed by `parse_expression` in `normalization/canonical.py`:

- `;` separates alternatives, tried in order. The first alternative whose concepts are all present wins.
- `+` adds concepts. A leading `-` subtracts one. The literal `0` stands for a line an issuer omits because it is nil.
- A concept without a prefix is read as `ifrs-full:<name>`. Extension concepts carry their own prefix.
- `data/seed/concept_overrides.csv` replaces the default expression for one company and item, for example where Pepco shows right-of-use depreciation on its own line.

`map_facts` reads only non-dimensional monetary facts, so segment and equity-component breakdowns cannot leak in. The reporting currency is the unit used by most facts in the package (Polish reports also carry a EUR "selected data" block). Annual flows are durations of 330 to 400 days. If a package has no such duration, which happened with some Grupa Kety contexts, durations that end on a balance-sheet date are accepted and the source detail is tagged `[period-start-fix]`.

Sign convention: costs are positive. `normalize_signs` takes the absolute value of items that cannot be negative (interest expense, operating expenses, finance costs, capex, lease principal paid, interest paid, D&A). A filing that tags expenses with a minus sign is detected from its interest expense, finance costs or operating expenses. For such a filing the credit impairment charge and income tax are flipped as well. Tax is never derived as profit before tax minus net income, because discontinued operations sit between the two.

### 2.2 Hand-typed seed rows

Where no consolidated ESEF package could be fetched, headline lines were typed into `data/seed/fundamentals_seed*.csv` from the annual-report PDF. Each row carries the document, page, URL and unit. `seed.fundamentals` scales `value` by `unit` into millions and rejects duplicate ticker, year and item rows.

### 2.3 Restatement rule: the newer filing wins

`statements.combine` keeps one value per ticker, fiscal year and item:

1. ESEF values take priority over seed values. A seed row only fills a gap.
2. Within ESEF, the filing with the latest `filing_year` wins, because it carries restated comparatives.
3. A filing contributes only its own year and the comparative year. Older years that it happens to tag (multi-year summaries, opening balances) are dropped, so they cannot overrule the audited report of that year.

Each row keeps `source`, `source_ref` and `source_detail` (the concept expression, or the page and document for seed rows) and the `filing_year` it came from.

### 2.4 EUR translation

Only Pepco reports in EUR among the current constituents. `statements.convert_to_pln` translates with NBP table A mid rates:

- balance-sheet (instant) items at the last fixing on or before the period end;
- flow (duration) items at the simple average of daily mid rates over the 12 months ending on the period end.

A missing rate raises an error. Interim seed periods used for LTM are translated with the same 12-month average, which is an approximation for nine-month flows.

## 3. Reported and Lease-adjusted (ex-IFRS 16)

Under IFRS 16 (from 2019) a lease moves debt and depreciation onto the balance sheet, which lifts EBITDA and net debt against the IAS 17 years. Every corporate metric is therefore computed on two bases (`variant` column): `reported`, as filed, and `lease_adjusted`, which treats lease payments as operating cost and lease liabilities as non-debt. The financial track has no variants. Implementation: `normalization/ifrs16.py`, function `lease_bases`.

The first IFRS 16 year is 2019 (`IFRS16_FIRST_YEAR`), or the `ifrs16_from` year in `companies.csv` for an early adopter.

Notes to ESEF filings rarely tag right-of-use depreciation or lease interest, so the adjustment rests on two proxies:

```
lease principal  = cash repayment of lease liabilities (financing cash flow)
lease interest   = lease liabilities (year end) x cost of debt of the year
cost of debt     = average NBP reference rate of the year + credit spread
```

The credit spread is 150 basis points (`credit_spread_bps` in `data/seed/assumptions.csv`), an author assumption that applies to every company until company-level spreads are available. The reference rate is the yearly mean of the rate in force at each month end, with months not yet elapsed carrying the latest rate.

| Line | Reported | Lease-adjusted |
|---|---|---|
| EBIT | operating profit as reported | EBIT - lease interest |
| EBITDA | EBIT + D&A as tagged | EBITDA - lease principal - lease interest |
| Finance costs | as reported | max(finance costs - lease interest, 0) |
| Profit before tax, net income | as reported | unchanged |
| Net debt | borrowings + lease liabilities - cash; if the issuer shows loans and leases on one line, that line - cash | borrowings - cash, in every year |
| Total assets | as reported | - right-of-use assets (IFRS 16 years) |
| Total liabilities | as reported | - lease liabilities (IFRS 16 years) |
| Operating cash flow | as reported | - lease principal |
| FCF | operating cash flow - capex | adjusted operating cash flow - capex |
| Equity | as reported | as reported |

EBIT falls by the interest proxy only, on the view that right-of-use depreciation roughly equals the principal repaid. Finance costs fall by the same amount, so profit before tax and net income stay as reported.

The `lease_basis` column says how each row was built:

| Value | Meaning |
|---|---|
| `reported` | the Reported variant, nothing adjusted |
| `ias17_period` | Lease-adjusted row before the company's first IFRS 16 year, so there is no lease cost to remove |
| `no_lease_data` | IFRS 16 year with no lease liability and no lease repayment |
| `cf_lease_payments_proxy` | IFRS 16 year adjusted with the two proxies |
| `missing_lease_payments` | IFRS 16 year with leases but no cash repayment line; adjusted EBITDA, operating cash flow and FCF are left empty |
| `debt_includes_leases` | the issuer reports loans, bonds and leases on one line; the lease split is unknown, so adjusted net debt and total liabilities are left empty |

A year with leases but no right-of-use asset line leaves adjusted total assets and total liabilities empty. Rows that cannot be adjusted stay empty, and the README lists the coverage gaps.

## 4. Corporate ratios

`analytics/corporates.py`, function `ratios`, runs on each variant. A ratio is empty when its denominator is zero or missing. Inputs are canonical items; "owners" means attributable to owners of the parent.

| Metric (column) | Formula | Empty when |
|---|---|---|
| `ebitda_margin` | EBITDA / revenue | |
| `ebit_margin` | EBIT / revenue | |
| `ros` | total net income / revenue | |
| `roa` | total net income / total assets | |
| `roe` | net income to owners / equity to owners | |
| `current_ratio` | current assets / current liabilities | |
| `quick_ratio` | (current assets - inventories) / current liabilities | missing inventories count as 0 |
| `debt_ratio` | total liabilities / total assets | |
| `net_debt_to_ebitda` | net debt / EBITDA | EBITDA <= 0 |
| `net_debt_to_equity` | net debt / total equity | |
| `interest_cover` | EBIT / finance costs | finance costs are 0 |
| `fcf` | operating cash flow - capex | |
| `fcf_conversion` | FCF / EBITDA | EBITDA <= 0 |

EBITDA is operating profit plus D&A as tagged. The README explains how large impairments and company-specific lines (PGE, CD Projekt) affect it. Interest cover uses gross finance costs, not finance costs net of finance income. Net debt is negative for a net cash position and is not floored in these ratios.

## 5. DuPont, five factors

The five factors are computed on total net income and total equity, so their product equals `dupont_roe` exactly:

```
ROE (DuPont) = tax burden x interest burden x EBIT margin x asset turnover x equity multiplier

tax burden        = net income / profit before tax
interest burden   = profit before tax / EBIT
EBIT margin       = EBIT / revenue
asset turnover    = revenue / total assets
equity multiplier = total assets / total equity
```

`roe` (owners over owners) and `dupont_roe` (total over total) differ whenever there are non-controlling interests. The Lease-adjusted variant changes EBIT, total assets and, through them, interest burden, margin and turnover. Profit before tax, net income and equity stay as reported.

## 6. ROIC and WACC

### 6.1 ROIC

```
invested capital = total equity + net debt
ROIC             = EBIT x (1 - tax rate) / invested capital       (empty if invested capital <= 0)
spread           = ROIC - WACC                                   (column roic_minus_wacc)
```

The tax rate is the statutory Polish CIT rate, 19% (`tax_rate_pl` in `assumptions.csv`), applied to every company and year. Net debt follows the variant, so Reported invested capital includes lease liabilities and Lease-adjusted does not.

### 6.2 WACC (CAPM)

`corporates.wacc` returns one row per ticker, fiscal year and variant. Inputs are percentages and the output is decimal.

```
cost of equity  = Rf + beta x ERP
cost of debt    = NBP reference rate (yearly mean) + credit spread          (pre-tax)
E               = total equity            (empty if equity <= 0)
D               = max(net debt, 0)
weight of equity = E / (E + D)
WACC            = weight of equity x cost of equity + (1 - weight of equity) x cost of debt x (1 - tax rate)
```

| Input | Source and rule |
|---|---|
| Beta | One current value per company, used for every year and both variants. Slope of weekly returns on the market proxy over the last 5 years (section 7). |
| Rf | Mean of the monthly Polish 10-year government bond yield (Eurostat `irt_lt_mcby_m`) over the calendar year. In the current year, the mean of the months available. |
| ERP | `total_erp` from `data/seed/erp_history.csv`: the mature-market premium plus the Poland country risk premium, from the January update of each year, with the source URL on every row. 2016 has no usable January dataset, so the nearest available year (2017) is used. |
| Cost of debt | Yearly mean of the NBP reference rate plus 150 bps, the same rate that drives the lease-interest proxy. |
| Tax rate | 19%. |
| Weights | Book values: total equity against positive net debt. Market-cap weights and rolling betas would need share counts per year and are not used. |

When a year has no Rf, ERP or reference rate, the nearest available year fills in (`by_year` in `corporates.py`). A beta that could not be estimated leaves WACC empty. The `wacc` contract requires values between 0 and 30%.

## 7. Market layer

`analytics/market.py` works on daily adjusted closes. These prices are local-only data (see [data sources](data_sources.md)); the published `wacc.parquet` carries the derived betas instead.

Beta:

```
weekly price      = last adjusted close of each week, week ending Friday
weekly return     = percentage change of the weekly price
beta              = covariance(stock, market) / variance(market), on weeks where both exist
window            = 5 years up to the refresh date
minimum sample    = 104 overlapping weeks, otherwise beta is empty
```

The market proxy is the Beta ETF WIG20TR (`ETFBW20TR.WA`), listed from January 2019. Yahoo keeps no usable history for the WSE index series, and the ETF tracks the total-return index. The 5-year window is the default argument of `weekly_beta`. The `beta_window_years` row in `assumptions.csv` records the choice but the pipeline does not read it. A company with fewer than 104 overlapping weeks has an empty beta.

`price_summary` produces the per-symbol summary: last close, YTD return (last adjusted close against the last adjusted close before 1 January of the latest year), 1-year return (against the last close on or before the same date a year earlier), and the 52-week high and low of the unadjusted close.

## 8. Financials track

`analytics/financials.py`, function `bank_and_other_ratios`. The track mixes three business models, so some metrics apply to one sub-track only (`subtrack` is `bank`, `insurer` or `debt_collector`).

| Metric (column) | Applies to | Formula |
|---|---|---|
| `roe` | all | net income to owners / equity to owners |
| `roa` | all | total net income / total assets |
| `equity_to_assets` | all | total equity / total assets |
| `nim` | banks | (interest income - interest expense) / average total assets |
| `cost_income` | banks | operating expenses / core income |
| `cost_of_risk` | banks | net credit impairment charge / average net loans to customers |
| `loans_to_deposits` | banks | net loans to customers / customer deposits |
| `net_debt` | KRUK | borrowings - cash |
| `net_debt_to_accounting_ebitda` | KRUK | (borrowings - cash) / (operating profit + D&A), empty if EBITDA <= 0 |

Notes:

- Core income is net interest income plus net fee and commission income (`total_income`). It is the one definition all banks tag the same way, since trading and other income lines are extension-tagged. Hand-typed bank years use the same definition, computed from their interest and fee lines. Operating expenses are general administrative expenses plus D&A, with a company-specific mapping.
- The average is the mean of the current and the previous year-end balance. A first year, or a year after a gap, falls back to the year-end balance, and `avg_basis` says `year_end_first_year` instead of `average`. The flag follows total assets.
- NIM divides by average total assets, not by interest-earning assets.
- The cost of risk sign is positive for a charge.
- Banks do not get an `n/m` ROE flag. The `financial_metrics` contract bounds NIM to -5% to 15% and cost/income to 0 to 200%.

Sector figures that cannot be derived from the statements come from `data/seed/financials_regulatory.csv`, with page references. Percent values are converted to decimals; ratios and PLN millions are unchanged; a duplicate ticker, year and metric stops the refresh.

| Metric | Applies to | Meaning |
|---|---|---|
| `tier1_ratio` | banks | Tier 1 capital ratio as published; a per-row note in the seed says where the bank's table shows CET1 |
| `total_capital_ratio` | banks | total capital ratio |
| `cost_of_risk_reported` | banks | the bank's own published cost of risk, kept next to the computed `cost_of_risk` |
| `solvency2_ratio` | PZU | group Solvency II ratio |
| `combined_ratio`, `combined_ratio_claims_basis` | PZU | non-life combined ratio on the IFRS 17 basis and on the earlier claims-plus-expenses basis |
| `cash_ebitda`, `net_debt_to_cash_ebitda` | KRUK | cash EBITDA (PLN million) and interest-bearing net debt over cash EBITDA, as the company reports them |

For KRUK, the sector KPI is the reported net debt to cash EBITDA. The accounting version above is a cross-check on the same statements.

## 9. The n/m flag and medians

ROE on a thin or negative equity base says little. The corporate `roe_flag` is `n/m` when either holds:

```
total equity < 5% of total assets        (ThinEquity in the Excel Master)
|ROE| > 100%                             (RoeCap)
```

The value stays in the table and `roe_flag` tells the consumer to blank it. The Power BI medians and the report facts skip `n/m` ROE.

WIG20 medians (`WIG20 Median` measures in Power BI, `report_facts.py` in the reports) are medians across the companies of the same track for one fiscal year and, for corporates, one variant. Blank values are dropped before the median. Ratios are never averaged or summed across companies. Financial-track medians mix banks, the insurer and KRUK, so NIM, cost/income and similar are bank-only by data. The aggregation rules for the Power BI model are in `powerbi/MODEL_NOTES.md`.

## 10. Altman Z''

Altman's 1995 Z'' for non-manufacturing firms and emerging markets, in the form without the additive constant:

```
Z'' = 6.56 X1 + 3.26 X2 + 6.72 X3 + 1.05 X4

X1 = (current assets - current liabilities) / total assets
X2 = retained earnings / total assets
X3 = EBIT / total assets
X4 = total equity / total liabilities
```

Zones (`ALTMAN_Z2_SAFE = 2.6`, `ALTMAN_Z2_DISTRESS = 1.1`):

| Z'' | `altman_zone` |
|---|---|
| above 2.6 | `safe` |
| 1.1 to 2.6 | `grey` |
| below 1.1 | `distress` |
| any input missing | `n/a` |

A Z'' of exactly 2.6 or 1.1 falls in the grey zone. Z'' is computed per variant. In the Lease-adjusted variant, EBIT, total assets and total liabilities are the adjusted ones, so Z'' is empty wherever right-of-use assets are not tagged. The model was estimated on non-financial firms, and the code computes it for corporates only.

## 11. LTM (last twelve months)

`analytics/ltm.py` covers four headline items: revenue, EBITDA, net income to owners and net debt. Interim figures come from `data/seed/quarterly_seed.csv`, typed from quarterly reports.

```
LTM flow  = last full fiscal year + current YTD - prior-year YTD
net debt  = borrowings + lease liabilities - cash at the interim period end
            (loans, bonds and leases on one line: that line - cash)
EBITDA    = operating profit + D&A, each built by the same LTM formula
```

If a company's latest seed period is a full fiscal year, that year is used directly (`method = full_fiscal_year`; otherwise `fy_plus_ytd_minus_prior_ytd`). LTM net debt is on the Reported basis. Banks, the insurer and KRUK need only net income. A missing input is logged as `ltm_incomplete` in `data_quality`. A company with no interim rows in the seed is absent from the table and logged the same way.

## 12. Data-quality checks

Two layers protect the published files.

Pandera contracts (`validation/schemas.py`) are hard gates. `wig20 refresh` validates every table first and writes nothing unless all pass, then replaces each file atomically. `wig20 validate` re-runs the contracts on the existing files. They cover keys and uniqueness for every table, the ticker and ISIN patterns, the allowed values of `track`, `variant`, `subtrack` and `altman_zone`, and plausibility ranges (WACC 0 to 30%, NBP-based FX rates between 0.5 and 10, positive prices, index weights 0 to 100).

Accounting checks (`validation/checks.py`) are soft. They write to `data_quality` and do not stop a refresh.

| Check | Severity | Rule |
|---|---|---|
| `assets_eq_equity_plus_liabilities` | error | total assets differ from equity plus liabilities by more than 0.5% of total assets |
| `unit_jump` | warning | revenue or total assets change by more than 20x or less than 1/20 year on year, which usually means thousands against millions |
| `missing_fundamentals` | warning | a required item is absent for a year from the debut year (or 2016) to the last fiscal year. Required for corporates: revenue, operating profit, net income, total assets, total equity, cash. Banks add the interest, income, expense, impairment, loan and deposit lines. Other financials need net income, total assets and total equity. |
| `tax_reconciliation` | info | profit before tax - tax differs from net income by more than 1% of net income, which usually points to discontinued operations |
| `source_mix` | info | row counts of `esef` and `seed` values |

The pipeline adds its own entries: `source_unavailable` (warning: a source failed and the previous table was kept), `esef_package` (error when a package cannot be parsed, warning when it holds no canonical facts), `index_composition` (error when the latest WIG20 snapshot differs from `companies.csv`) and `ltm_incomplete`.

Before the scheduled workflow commits, `scripts/refresh_guard.py` compares the new files with the published ones. It stops the commit if `fundamentals`, `corporate_metrics`, `financial_metrics`, `wacc`, `macro` or `fx_daily` have fewer rows, or if the number of `data_quality` errors grew.

## 13. Known limits

Survivorship bias, the single-beta and book-weight WACC, the lease proxies, EBITDA conventions, the two ROE definitions, hand-typed gaps and LPP's 13-month 2019 are described in the README under [Known limits](../README.md#known-limits). One further point is specific to section 3: if an issuer reports lease principal and interest on a single financing line, the canonical item includes both, and the interest proxy then overlaps with it in Lease-adjusted EBITDA.
