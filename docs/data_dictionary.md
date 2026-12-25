# Data dictionary

`wig20 refresh` writes 13 Parquet tables to `data/curated/`. Power BI, the Excel Master and the DOCX reports all read them. This page lists each table with its grain, columns, units and the code that produces it. Column types are those found in the Parquet files. The Pandera contract for every table is in `src/wig20_analytics/validation/schemas.py`, and the formulas behind the metrics are in [methodology](methodology.md).

Units used below:

| Unit | Meaning |
|---|---|
| PLN m | PLN million |
| ratio | decimal share, 0.15 means 15% |
| x | multiple or factor, stored as a plain number |
| % | percent as published, 5 means 5% (macro and index tables only) |

Fiscal years follow the rule in methodology section 1. A null means the value is not available. The few places where a missing input is read as zero (for example inventories in the quick ratio) are stated in the methodology.

## Tables at a glance

| Table | Grain | In the GitHub repo | Produced by |
|---|---|---|---|
| [companies](#companies) | ticker | yes | `seed.companies` |
| [fundamentals](#fundamentals) | ticker, fiscal_year, item | yes | `pipeline.fetch_fundamentals`, `statements.combine`, `statements.convert_to_pln` |
| [corporate_metrics](#corporate_metrics) | ticker, fiscal_year, variant | yes | `ifrs16.lease_bases`, `corporates.ratios` |
| [financial_metrics](#financial_metrics) | ticker, fiscal_year | yes | `financials.bank_and_other_ratios`, `financials.regulatory_wide` |
| [wacc](#wacc) | ticker, fiscal_year, variant | yes | `corporates.wacc` |
| [ltm](#ltm) | ticker | yes | `ltm.ltm` |
| [macro](#macro) | series, period | yes | `nbp`, `eurostat`, `gus` ingestion modules |
| [fx_daily](#fx_daily) | date, currency | yes | `nbp.fetch_fx_rates` |
| [data_quality](#data_quality) | none (event log) | yes | `validation.checks.run_checks` and the pipeline |
| [meta_refresh](#meta_refresh) | one row | yes | `pipeline.refresh` |
| [prices_daily](#prices_daily) | date, symbol | **no, local only** | `prices.fetch_daily_prices` |
| [market_summary](#market_summary) | symbol | **no, local only** | `market.price_summary` |
| [index_snapshots](#index_snapshots) | snapshot_date, isin | **no, local only** | `index.fetch_wig20_portfolio` |

The three local-only tables are built from sources that do not permit redistribution. They are listed in `.gitignore`, so a clone of the repository has none of them. Power BI loads them empty from the GitHub URL and fills them after a local `uv run wig20 refresh`. See [data sources](data_sources.md#what-the-repository-publishes-and-what-stays-local).

## companies

Grain: one row per ticker. Source: `data/seed/companies.csv`, hand-maintained. The refresh compares the latest WIG20 snapshot with this list and logs an `index_composition` error if they differ.

| Column | Type | Meaning |
|---|---|---|
| ticker | string | three-character GPW ticker, the key used in every table |
| name | string | registered name |
| isin | string | ISIN of the ordinary share |
| lei | string | Legal Entity Identifier |
| yahoo | string | Yahoo Finance symbol (ends in `.WA`), used for local price downloads |
| track | string | `corporate` or `financial` |
| subtrack | string | `bank`, `insurer` or `debt_collector` for the financial track, empty for corporates |
| report_currency | string | `PLN` or `EUR` |
| fy_end_month | int | month in which the fiscal year ends (1 to 12) |
| listed_since | date | first listing date, which sets the first year shown |
| ifrs16_from | float | first IFRS 16 fiscal year for an early adopter, empty for the default of 2019 |
| note | string | free text, for example former names |

## fundamentals

Grain: ticker, fiscal_year, item. The long table of canonical line items after the restatement rule (newer filing wins) and EUR translation. Written by `pipeline.refresh` from `statements.convert_to_pln`.

| Column | Type | Meaning | Unit |
|---|---|---|---|
| ticker | string | company | |
| fiscal_year | int | fiscal year, see methodology section 1 | |
| period_end | date | balance-sheet date of the period | |
| item | string | canonical item name, listed below | |
| value_m | float | value in the reporting currency | millions of `currency` |
| currency | string | reporting currency of the filing | |
| value_pln_m | float | the same value in PLN, the basis for every metric | PLN m |
| source | string | `esef` (parsed from a filing package) or `seed` (typed from a report) | |
| source_ref | string | URL of the ESEF package or of the seed document | |
| source_detail | string | the taxonomy concept expression used, or the page and document name for seed rows | |
| filing_year | int | fiscal year of the filing that supplied the value; later than `fiscal_year` when a restated comparative won | |

Costs are positive. Instant items are balances at `period_end`, duration items are flows over the 12 months to `period_end`.

Canonical items (`data/seed/canonical_items.csv`):

| Item | Track | Statement | Meaning |
|---|---|---|---|
| revenue | all | income statement | total revenue |
| operating_profit | all | income statement | operating profit as reported (EBIT) |
| depreciation_amortisation | all | cash flow | D&A, positive. Taken from the cash-flow adjustments; an impairment-inclusive line is used only as a last resort |
| finance_costs | all | income statement | finance costs, positive |
| profit_before_tax | all | income statement | profit before tax |
| income_tax | all | income statement | income tax expense, positive means expense |
| net_income | all | income statement | net profit including non-controlling interests |
| net_income_parent | all | income statement | net profit attributable to owners of the parent |
| total_assets | all | balance sheet | total assets |
| cash | all | balance sheet | cash and cash equivalents |
| total_equity | all | balance sheet | total equity including non-controlling interests |
| equity_parent | all | balance sheet | equity attributable to owners of the parent |
| total_liabilities | all | balance sheet | total liabilities |
| borrowings | all | balance sheet | loans and bonds, excluding lease liabilities |
| cfo | all | cash flow | net cash from operating activities |
| current_assets | corporate | balance sheet | current assets |
| inventories | corporate | balance sheet | inventories |
| trade_receivables | corporate | balance sheet | trade and other current receivables |
| retained_earnings | corporate | balance sheet | retained earnings |
| current_liabilities | corporate | balance sheet | current liabilities |
| lease_liabilities | corporate | balance sheet | lease liabilities (IFRS 16; finance leases before 2019) |
| right_of_use_assets | corporate | balance sheet | right-of-use assets |
| debt_incl_leases | corporate | balance sheet | loans, bonds and leases for issuers that show them on one line |
| capex | corporate | cash flow | purchase of property, plant, equipment and intangibles, positive |
| lease_principal_paid | corporate | cash flow | cash repayment of lease liabilities, positive (includes interest where the issuer reports both together) |
| interest_paid | corporate | cash flow | interest paid, positive |
| interest_income | financial | income statement | interest income of a bank |
| interest_expense | financial | income statement | interest expense of a bank, positive |
| fee_commission_net | financial | income statement | net fee and commission income |
| total_income | financial | income statement | core income: net interest plus net fee and commission income |
| operating_expenses | financial | income statement | administrative expenses plus D&A of a bank, positive |
| credit_impairment | financial | income statement | net credit impairment charge, positive means cost |
| loans_customers | financial | balance sheet | net loans and advances to customers |
| deposits_customers | financial | balance sheet | amounts due to customers |

Contract: key unique, `source` in (`esef`, `seed`), `source_ref` present.

## corporate_metrics

Grain: ticker, fiscal_year, variant, for the corporate track only. Each company-year appears twice, once per variant (see methodology section 3). Written from `ifrs16.lease_bases` through `corporates.ratios`, with `wacc` and `roic_minus_wacc` joined from the `wacc` table.

| Column | Type | Meaning | Unit |
|---|---|---|---|
| ticker | string | company | |
| fiscal_year | int | fiscal year | |
| variant | string | `reported` or `lease_adjusted` | |
| ebitda | float | operating profit plus D&A; on the Lease-adjusted variant less lease principal and interest proxy | PLN m |
| net_debt | float | interest-bearing debt less cash; negative means net cash | PLN m |
| fcf | float | operating cash flow less capex | PLN m |
| ebitda_margin | float | EBITDA / revenue | ratio |
| ebit_margin | float | EBIT / revenue | ratio |
| ros | float | total net income / revenue | ratio |
| roa | float | total net income / total assets | ratio |
| roe | float | net income to owners / equity to owners | ratio |
| current_ratio | float | current assets / current liabilities | x |
| quick_ratio | float | (current assets - inventories) / current liabilities | x |
| debt_ratio | float | total liabilities / total assets | ratio |
| net_debt_to_ebitda | float | net debt / EBITDA, empty when EBITDA is not positive | x |
| net_debt_to_equity | float | net debt / total equity | x |
| interest_cover | float | EBIT / finance costs | x |
| fcf_conversion | float | FCF / EBITDA, empty when EBITDA is not positive | ratio |
| dupont_tax_burden | float | net income / profit before tax | x |
| dupont_interest_burden | float | profit before tax / EBIT | x |
| dupont_ebit_margin | float | same as `ebit_margin` | ratio |
| dupont_asset_turnover | float | revenue / total assets | x |
| dupont_equity_multiplier | float | total assets / total equity | x |
| dupont_roe | float | total net income / total equity, the product of the five DuPont factors | ratio |
| invested_capital | float | total equity plus net debt | PLN m |
| roic | float | EBIT x (1 - 19% CIT) / invested capital, empty when invested capital is not positive | ratio |
| altman_z2 | float | Altman Z'' score, no constant | score |
| altman_zone | string | `safe` (above 2.6), `grey`, `distress` (below 1.1) or `n/a` | |
| roe_flag | string | `n/m` when equity is under 5% of assets or ROE is beyond 100% in absolute value, else `ok` | |
| lease_basis | string | how the row was built: `reported`, `ias17_period`, `no_lease_data`, `cf_lease_payments_proxy`, `missing_lease_payments`, `debt_includes_leases` | |
| wacc | float | WACC for the same ticker, year and variant | ratio |
| roic_minus_wacc | float | `roic` less `wacc` | ratio |

Contract: key unique, `variant` and `altman_zone` limited to the values above, `current_ratio` and `debt_ratio` not negative.

## financial_metrics

Grain: ticker, fiscal_year, for banks, the insurer (PZU) and the debt collector (KRUK). Statement-based columns come from `financials.bank_and_other_ratios`. The last eight columns come from the hand-typed regulatory seed (`data/seed/financials_regulatory.csv`, page-level sources) through `financials.regulatory_wide`, which converts percentages to decimals.

| Column | Type | Applies to | Meaning | Unit |
|---|---|---|---|---|
| ticker | string | all | company | |
| fiscal_year | int | all | fiscal year | |
| subtrack | string | all | `bank`, `insurer` or `debt_collector` | |
| roe | float | all | net income to owners / equity to owners | ratio |
| roa | float | all | total net income / total assets | ratio |
| equity_to_assets | float | all | total equity / total assets | ratio |
| nim | float | banks | net interest income / average total assets | ratio |
| cost_income | float | banks | operating expenses / core income (net interest plus net fees) | ratio |
| cost_of_risk | float | banks | credit impairment charge / average net loans | ratio |
| loans_to_deposits | float | banks | net loans / customer deposits | ratio |
| net_debt | float | KRUK | borrowings less cash | PLN m |
| net_debt_to_accounting_ebitda | float | KRUK | net debt / (operating profit + D&A), empty when EBITDA is not positive | x |
| avg_basis | string | all | `average` when the previous year-end was available, `year_end_first_year` when the first year fell back to the year-end balance | |
| cash_ebitda | float | KRUK | cash EBITDA as reported by the company | PLN m |
| combined_ratio | float | PZU | non-life combined ratio, IFRS 17 basis | ratio |
| combined_ratio_claims_basis | float | PZU | non-life combined ratio, claims plus expenses over net earned premium | ratio |
| cost_of_risk_reported | float | banks | cost of risk as published by the bank | ratio |
| net_debt_to_cash_ebitda | float | KRUK | interest-bearing net debt / cash EBITDA, as reported | x |
| solvency2_ratio | float | PZU | group Solvency II ratio | ratio |
| tier1_ratio | float | banks | Tier 1 capital ratio as published | ratio |
| total_capital_ratio | float | banks | total capital ratio | ratio |

Contract: key unique, `subtrack` limited to the three values, `nim` between -0.05 and 0.15, `cost_income` between 0 and 2.

## wacc

Grain: ticker, fiscal_year, variant, for the corporate track. The CAPM build-up behind `corporate_metrics.wacc`. This table is also how the beta is published: the price history behind it stays local, and each ticker carries one derived beta. Inputs and rules are in methodology section 6.

| Column | Type | Meaning | Unit |
|---|---|---|---|
| ticker | string | company | |
| fiscal_year | int | fiscal year | |
| variant | string | `reported` or `lease_adjusted` | |
| beta | float | one current 5-year weekly beta per ticker, the same in every year and variant | x |
| rf | float | mean Polish 10-year yield of the year, one value per year | ratio |
| erp | float | total equity risk premium for the year (mature market plus Poland country risk), one value per year | ratio |
| cost_of_equity | float | rf + beta x erp | ratio |
| cost_of_debt_pre_tax | float | yearly mean NBP reference rate plus 150 bps | ratio |
| weight_equity | float | total equity / (total equity + max(net debt, 0)) | ratio |
| wacc | float | weighted cost of capital, debt after 19% tax | ratio |

Contract: key unique, `wacc` between 0 and 0.30 when present.

## ltm

Grain: one row per ticker with interim data in `data/seed/quarterly_seed.csv`. Produced by `ltm.ltm`. Method in methodology section 11.

| Column | Type | Meaning | Unit |
|---|---|---|---|
| ticker | string | company | |
| period_end | date | end of the latest interim period | |
| revenue | float | last twelve months revenue | PLN m |
| ebitda | float | last twelve months operating profit plus D&A | PLN m |
| net_income_parent | float | last twelve months net income to owners | PLN m |
| net_debt | float | debt less cash at `period_end`, Reported basis | PLN m |
| method | string | `fy_plus_ytd_minus_prior_ytd`, or `full_fiscal_year` when the latest period is a full year | |

## macro

Grain: series, period. One long table for the macro series used by WACC, the report and the local Market page. `source` names the dataset. The refresh keeps the previous version of the table if a source is down.

| Column | Type | Meaning |
|---|---|---|
| series | string | series name, see below |
| period | string | period label; the format depends on the series |
| value | float | observation, in the unit shown below |
| source | string | `NBP`, `Eurostat <dataset code>` or `GUS BDL var <variable id>` |

| Series | Period format | Unit | Source dataset |
|---|---|---|---|
| nbp_reference_rate | `YYYY-MM-DD`, the effective date | % per year | NBP reference rate, one row per change |
| pl_10y_yield | `YYYY-MM` | % per year | Eurostat `irt_lt_mcby_m`, Poland |
| pl_hicp_yoy | `YYYY-MM` | % change on the same month a year earlier | Eurostat `prc_hicp_manr`, all items |
| pl_gdp_growth_yoy | `YYYY-Qn` | % change on the same quarter a year earlier, chain-linked volumes, seasonally and calendar adjusted | Eurostat `namq_10_gdp`, B1GQ |
| pl_registered_unemployment_rate_pct | `YYYY` | % | GUS BDL variable 60270 |
| pl_avg_monthly_gross_wage_pln | `YYYY` | PLN per month | GUS BDL variable 64428 |

Contract: key unique.

## fx_daily

Grain: date, currency. NBP table A mid rates, PLN per unit of foreign currency, for EUR, USD and CHF from 2016. Only EUR is used for translation today (Pepco). Produced by `nbp.fetch_fx_rates`.

| Column | Type | Meaning | Unit |
|---|---|---|---|
| date | date | NBP publication date | |
| currency | string | ISO code | |
| mid | float | mid rate | PLN per 1 unit |

Contract: key unique, `mid` between 0.5 and 10.

## data_quality

Grain: an event log with no key. One row per finding of the accounting checks and the pipeline. Rules and severities are in methodology section 12. The table is rebuilt on every refresh.

| Column | Type | Meaning |
|---|---|---|
| check | string | check name, for example `missing_fundamentals`, `unit_jump`, `tax_reconciliation`, `source_mix` |
| severity | string | `info`, `warning` or `error` |
| ticker | string | company, empty for table-wide findings |
| fiscal_year | float | fiscal year, empty when not applicable (float so that it can hold nulls) |
| detail | string | what was found, with amounts where relevant |

## meta_refresh

Grain: exactly one row, enforced by the contract. Drives the "Data Refreshed Through" label in Power BI and the report. Written by `pipeline.refresh`.

| Column | Type | Meaning |
|---|---|---|
| refreshed_at | timestamp | when the refresh ran, in the machine's local time |
| data_refreshed_through | date | latest trading date in the price data |
| label | string | `Data Refreshed Through: YYYY-MM-DD` |
| package_version | string | version of `wig20_analytics` that wrote the files |
| last_fiscal_year | int | latest fiscal year present in `fundamentals` |
| dq_errors | int | number of `error` rows in `data_quality` |
| dq_warnings | int | number of `warning` rows in `data_quality` |

`dq_errors` is what `scripts/refresh_guard.py` compares before a scheduled commit.

## prices_daily

> **Local only.** Not in the GitHub repository. Built from the Yahoo Finance chart API, whose terms do not allow redistribution. See [data sources](data_sources.md#what-the-repository-publishes-and-what-stays-local).

Grain: date, symbol. Daily bars from 2016 for the 20 constituents and for the market proxy `ETFBW20TR.WA`. Produced by `prices.fetch_daily_prices`.

| Column | Type | Meaning | Unit |
|---|---|---|---|
| date | date | exchange-local trading date | |
| symbol | string | Yahoo symbol (`<ticker>.WA`) | |
| open, high, low | float | session open, high and low | PLN per share |
| close | float | closing price | PLN per share |
| adj_close | float | close adjusted for dividends and splits, used for returns and beta | PLN per share |
| volume | int | shares traded, empty when the source gives none | shares |

Contract: key unique, `close` and `adj_close` above zero, `volume` not negative.

## market_summary

> **Local only.** Derived from `prices_daily`, so it follows the same restriction.

Grain: one row per symbol. Produced by `market.price_summary`. Feeds the Market page of the local full report (not in the published report).

| Column | Type | Meaning | Unit |
|---|---|---|---|
| symbol | string | Yahoo symbol | |
| last_date | date | latest trading date for the symbol | |
| last_close | float | latest closing price | PLN per share |
| return_ytd | float | adjusted-close return since the last close of the previous year | ratio |
| return_1y | float | adjusted-close return over the last year | ratio |
| high_52w | float | highest close over 52 weeks | PLN per share |
| low_52w | float | lowest close over 52 weeks | PLN per share |

Contract: `symbol` unique, `last_close` above zero.

## index_snapshots

> **Local only.** Index weights come from GPW Benchmark, and further distribution of delayed data needs a licence agreement. See [data sources](data_sources.md#what-the-repository-publishes-and-what-stays-local).

Grain: snapshot_date, isin. The WIG20 portfolio as published on the day of a refresh. Each refresh appends the current snapshot to the stored history and removes duplicates. Produced by `index.fetch_wig20_portfolio`. The refresh validates that a snapshot has 20 rows and weights summing to 100% within 0.1, and compares the latest one with `companies`.

| Column | Type | Meaning | Unit |
|---|---|---|---|
| snapshot_date | date | date printed on the GPW Benchmark portfolio page | |
| instrument | string | instrument name as shown by GPW Benchmark | |
| isin | string | ISIN | |
| shares_in_index | int | package of shares in the index portfolio | shares |
| package_pln | float | value of that package | PLN |
| weight_pct | float | weight in the index | % |

Contract: key unique, `weight_pct` between 0 and 100.
