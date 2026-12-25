# WIG20 Financial Health

[![CI](https://github.com/mieszczak14/wig20-financial-health/actions/workflows/ci.yml/badge.svg)](https://github.com/mieszczak14/wig20-financial-health/actions/workflows/ci.yml)
[![Data refresh](https://github.com/mieszczak14/wig20-financial-health/actions/workflows/refresh.yml/badge.svg)](https://github.com/mieszczak14/wig20-financial-health/actions/workflows/refresh.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

How healthy are the twenty companies in Poland's WIG20 index, and how has that changed since 2016? This repo answers it from consolidated IFRS statements: a Python engine that pulls ESEF filings and macro data, an Excel workbook where every ratio is a live formula, a Power BI report, and an executive report in English and Polish.

![Health matrix, FY2025: eight ratios for the non-financial companies that have filed FY2025 figures, coloured by rank in the peer group](docs/img/health_matrix.png)

## What's inside

| Part | What it does | Where |
|---|---|---|
| Data engine | Downloads filings, FX and macro data, maps them to about 30 line items, computes the ratios, validates everything with Pandera, writes Parquet | `src/wig20_analytics/` |
| Excel Master | Live formulas over the same data, recalculated by Excel and checked cell by cell against the engine | `wig20 excel` |
| Power BI | TMDL model with a Reported / Lease-adjusted switch, five report pages with Deneb (Vega-Lite) charts | `powerbi/WIG20.pbip` |
| Reports | DOCX + PDF in English and Polish; every number in the text comes from the data, none is typed by hand | `wig20 report` |
| Automation | CI on pushes to main and pull requests (ruff, mypy --strict, pytest, data contracts, model check); data refresh every weekday after the session | `.github/workflows/` |

Every corporate metric comes in two versions: as reported, and with IFRS 16 leases taken out, so 2016-2018 can be compared with later years. Banks, insurers and KRUK get their own ratios (NIM, cost/income, cost of risk, capital ratios) instead of EBITDA and net debt.

## Quick start

**Just the report.** Open `powerbi/WIG20.pbip` in Power BI Desktop and click Refresh. The model reads the Parquet files from this repo's `data/curated/` over HTTPS; if Desktop asks for credentials, choose Anonymous. The published report has five pages and no price-based visuals, because the repo does not ship prices or index weights (see below). After a local `wig20 refresh`, `uv run python scripts/build_report.py --market --out <copy>\WIG20.Report` adds the Market page and the index-weight and YTD-return visuals to a copy of `powerbi/` whose `DataFolder` points at your `data\curated\`.

**The whole pipeline** (Python 3.12+, [uv](https://docs.astral.sh/uv/)):

```bash
uv sync --extra report
uv run wig20 refresh      # download, validate, write data/curated/*.parquet
uv run wig20 excel        # Excel Master (Windows with Excel; --no-recalc elsewhere)
uv run wig20 report       # DOCX reports (+ PDF on Windows with Word)
uv run pytest
```

To point Power BI at your local run, set the `DataFolder` parameter to your `data\curated\` folder (see `powerbi/MODEL_NOTES.md`).

## Data and licensing

Company figures come from public regulatory filings (ESEF packages and annual reports) and macro series from NBP, Eurostat and GUS, all of which can be republished with attribution. Daily share prices and index weights are a different matter. The exchange's market-data policy requires a licence for any further distribution, and the free price APIs forbid redistribution in their terms. So `wig20 refresh` still downloads prices for local use, and the repo publishes only figures that do not reproduce them: one beta and one WACC per company-year in `wacc.parquet`. `prices_daily`, `market_summary` and `index_snapshots` are git-ignored. The published Power BI report leaves out the Market page; the model still has the tables, which load empty from GitHub and in full from a local refresh. Details and sources are in [docs/data_sources.md](docs/data_sources.md).

WIG20 is a trademark of GPW Benchmark, used here only to name the index. This project is not affiliated with GPW, GPW Benchmark or any data provider, and nothing in it is investment advice.

## Documentation

- [docs/methodology.md](docs/methodology.md): how each metric is computed, IFRS 16 adjustment, WACC and DuPont
- [docs/data_dictionary.md](docs/data_dictionary.md): every curated table and column
- [docs/data_sources.md](docs/data_sources.md): sources, refresh cadence and terms
- [powerbi/MODEL_NOTES.md](powerbi/MODEL_NOTES.md): semantic model, relationships, measures

## Data engine

```bash
uv sync
uv run wig20 refresh     # download, validate, write data/curated/*.parquet
uv run wig20 validate    # re-check the curated files against their contracts
```

`refresh` pulls everything it needs, checks it, and only then writes the Parquet files Power BI reads. If any table breaks its Pandera contract, nothing is written and the previous refresh stays in place. If one source is down (say, the NBP API), that table keeps its last good version and the outage is logged in `data_quality`.

### Sources

| Data | Source | Notes |
|---|---|---|
| Index composition and weights | GPW Benchmark | composition check on every refresh; weights local only |
| Daily prices | Yahoo Finance chart API | local use only, not committed; Stooq blocks scripted clients |
| FX (EUR, USD, CHF), reference rate | NBP | rates API and the official rate archive XML |
| 10Y yield, HICP, GDP growth | Eurostat | JSON-stat API |
| Unemployment, gross wage | GUS BDL | annual, Poland |
| Annual statements FY2019+ | ESEF iXBRL packages | filings.xbrl.org and issuer sites, see `data/seed/esef_sources*.csv` |
| Statements FY2016-2018, regulatory ratios, LTM inputs, ERP | `data/seed/*.csv` | every number has a source URL and page |

### Pipeline

1. Ingestion (`ingestion/`): one small module per source, plus a stdlib iXBRL parser for ESEF packages.
2. Normalization (`normalization/`): facts are mapped to about 30 canonical line items (`canonical_items.csv`, with per-company overrides). When a year appears in two filings, the newer one wins, because it carries restated comparatives. EUR figures (Pepco) are translated at NBP rates.
3. IFRS 16 (`normalization/ifrs16.py`): every corporate metric comes in a Reported and a Lease-adjusted version. The adjusted version treats lease payments as operating costs and leaves lease liabilities out of debt, so 2016-2018 and 2019+ can be compared. EBITDA loses the lease principal repaid plus an interest proxy (lease liabilities times the year's cost of debt), EBIT loses the interest proxy, and finance costs drop by the same amount, so net income does not change.
4. Analytics (`analytics/`): margins, liquidity, leverage, 5-factor DuPont, FCF conversion, ROIC against a CAPM WACC, and Altman Z'' for corporates. NIM, cost/income, cost of risk, loans/deposits and regulatory ratios for banks, PZU and KRUK.
5. Validation (`validation/`): Pandera contracts for every table. Accounting checks: assets equal equity plus liabilities, year-on-year jumps that point to a unit error, and missing years.

### Known limits

- Analysis runs on today's index members, so the 10-year view has survivorship bias. Companies listed later start at their debut.
- WACC uses book-value weights and one current 5-year beta for every year. The beta is measured against the Beta ETF WIG20TR (ETFBW20TR), because Yahoo keeps no history for WSE indices.
- Lease-adjusted figures rest on two proxies, because ESEF notes rarely tag right-of-use depreciation or lease interest: the cash repayment of lease liabilities, and lease liabilities times the cost of debt.
- EBITDA is operating profit plus D&A as tagged, so a year with large impairments can show a high net debt / EBITDA. PGE is the exception: its filings give only a D&A line that includes impairment, so impairments are added back and its EBITDA is higher (the interim LTM uses the same basis). CD Projekt's D&A and capex include development projects (games).
- `roe` is net income to owners over equity to owners at year end; `dupont_roe` uses total net income and total equity so the five factors multiply out exactly. ROE is flagged `n/m` when equity is below 5% of assets or ROE is beyond 100%.
- Bank cost/income uses core income (net interest plus net fees), the one income definition every bank tags the same way. Hand-typed bank years use the same definition, computed from their interest and fee lines.
- Some issuers do not publish a consolidated ESEF package that a script can fetch. For most of those years the headline lines were typed in by hand from the annual-report PDF, with the page number next to each value (`data/seed/fundamentals_seed_gap_*.csv`). What could not be sourced (ALR 2016-2018 and 2023, BFT 2024-2025, MDV 2023-2025, PGE 2023, KRU 2016-2017, ALR 2022 net income, part of PEO 2022-2023) stays empty and is listed in the `data_quality` table. PGE 2024-2025 has no Lease-adjusted row, because its cash flow statement repays loans and leases on one line. Elsewhere the Lease-adjusted row is only partly filled. Where a filing does not tag right-of-use assets (ALE 2020-2025, BDX 2019-2022, CDR 2019-2022 and 2024-2025, KGH 2019-2023), ROA, asset turnover and Altman Z'' stay empty. Where loans and leases share one balance-sheet line (BDX, KGH, PGE and TPE in several years), so do lease-adjusted net debt, leverage and ROIC. Lease-adjusted EBITDA and margins are filled wherever lease payments are known.
- LPP changed its financial year in 2019, so its 2019 figures cover 13 months (January 2019 to January 2020).

### Scheduled refresh

`.github/workflows/refresh.yml` runs every weekday at 17:30 UTC, after the Warsaw session. It runs `wig20 refresh`, re-validates the tables, and commits the publishable Parquet files only if `scripts/refresh_guard.py` finds no lost rows and no new data-quality errors compared with the published version. Downloads and the last price history sit in the Actions cache, so a flaky source falls back to the previous run. On Windows, `scripts/register_refresh_task.ps1` sets up the same refresh as a local Task Scheduler job (18:30, off by default).

## Excel Master

`uv run wig20 excel` writes `excel/WIG20_Excel_Master.xlsx` from the curated tables and has Excel recalculate it (Windows with Excel only; `--no-recalc` skips that step). Every ratio in the workbook is a live formula over the Fundamentals sheet, and each Fundamentals row names its source filing. `uv run python scripts/audit_excel_master.py` compares each formula result with the Python engine and fails on any difference.

## Power BI model

`powerbi/WIG20.pbip` is the project (TMDL semantic model plus a PBIR report). The model reads `data/curated/*.parquet` through the `ReadFile` function and one Power Query parameter, `DataFolder`: by default the raw GitHub URL of this repo, or your checkout's `data\curated\` folder (trailing backslash) for local work. Tables, relationships, the Reported / Lease-adjusted switch and the measure list are in `powerbi/MODEL_NOTES.md`. `uv run python scripts/check_powerbi_model.py` checks the project offline.

### Report pages

The published report has five pages: Home (live FY medians and navigation), Overview, Corporates, DuPont & ROIC and Financials. The local full report (`--market`) adds a sixth, Market. Charts are Deneb (Vega-Lite) visuals; Deneb is a free certified AppSource visual that the report references, the spread column on the ROIC page is an SVG measure, and the theme is `StaticResources/RegisteredResources/WIG20Light.json`. Slicers sit in the top row: Fiscal year (default 2025) on the four fundamentals pages, Variant on Overview, Corporates and DuPont & ROIC, and a Company slicer on Corporates, DuPont & ROIC and Financials (limited to the page's track) and on the local Market page (all 20 companies). Don't edit the pages in Desktop: `uv run python scripts/build_report.py` rewrites `definition/pages/` on every run, so change the script and rerun it with Desktop closed. Adding `--validate` (with `uv run --with jsonschema`) checks every file against the published PBIR schemas. Banner photos are from Wikimedia Commons; authors and licences are in `powerbi/assets_src/LICENSE.md`.

## Executive reports (DOCX)

`uv sync --extra report` installs the report dependencies (Altair, vl-convert, python-docx). `uv run wig20 report` then writes `reports/Report_Premium_EN.docx` and `reports/Raport_Premium_PL.docx` from the curated tables. On Windows with Word it also refreshes the table of contents and saves a PDF of each; `--no-pdf` skips Word.

The text doesn't contain any typed numbers. `src/wig20_analytics/exporters/report_text/en.md` and `pl.md` refer to facts by key (`{roe_med}`), and `report_facts.py` computes each fact from the Parquet store and formats it for the language (decimal comma and Polish month names in the PL edition). Before building, the exporter compares every company-year metric it uses with the recalculated Excel Master and stops on any difference. Charts are Vega-Lite specs built with Altair and rendered at 300 DPI by vl-convert, with labels in each language. `uv run python -m wig20_analytics.exporters.report_text` checks that both texts use only known facts, contain no hand-typed figures, place every chart and table once and share the same outline.

## License and credits

Code and documentation: [MIT](LICENSE). The banner photos in the Power BI report come from Wikimedia Commons under CC0, CC BY and CC BY-SA; authors, licences and the changes made are listed in [powerbi/assets_src/LICENSE.md](powerbi/assets_src/LICENSE.md). Data keeps the terms of its sources ([docs/data_sources.md](docs/data_sources.md)).

Built by Igor Mieszczakowski, BI Developer & Data Analyst ([LinkedIn](https://www.linkedin.com/in/igor-mieszczakowski/)).
