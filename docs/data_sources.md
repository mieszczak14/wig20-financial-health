# Data sources

This page lists every external source the project reads, what is taken from it, how, how often, and on what terms the repository republishes it. The terms column records the project author's decisions about each source. It is not legal advice, and each provider's current terms should be checked before the data is reused.

## Overview

| Source | What is taken | How | Refresh | Republished in this repo |
|---|---|---|---|---|
| ESEF annual reports (filings.xbrl.org and issuer sites) | consolidated statement lines, as canonical items | iXBRL package download, parsed with the standard library (`ingestion/esef.py`) | when a new annual report is added to the registry | yes, as `fundamentals`, with the package URL on every row |
| Annual and interim reports (PDF) | headline lines and sector ratios the packages do not give | typed by hand into `data/seed/*.csv`, with page numbers | when a report is published | yes, with the document URL and page |
| NBP | table A exchange rates (EUR, USD, CHF), reference rate history | REST API and official XML files | every refresh | yes, attributed to NBP |
| Eurostat | Poland 10-year bond yield, HICP inflation, GDP growth | dissemination API (JSON-stat) | every refresh | yes, attributed to Eurostat |
| GUS Local Data Bank (BDL) | registered unemployment rate, average gross wage | BDL API, anonymous access | every refresh | yes, attributed to GUS |
| Yahoo Finance chart API | daily prices, adjusted close, volume | HTTP download (`ingestion/prices.py`) | every local refresh | no |
| GPW Benchmark | WIG20 constituents and weights | portfolio page of the index (`ingestion/index.py`) | every local refresh | no |

Supporting references (equity risk premium, LEI lookups, tax rate) are covered under [Seed files](#seed-files-and-their-provenance).

All downloads go through one HTTP client (`ingestion/http.py`) that sends a generic user agent without personal data, caches downloaded ESEF packages under `data/raw/` (git-ignored; JSON and text API calls are not cached) and retries server errors three times with exponential backoff.

## Sources in detail

### ESEF filings and annual reports

Listed companies in the EU publish their annual consolidated statements as ESEF packages: an XHTML report with inline XBRL tags. They are public regulatory disclosures. The project reads the tagged monetary facts, maps them to canonical items and stores the result with its source.

- Registry: `data/seed/esef_sources.csv`, `esef_sources_add_a.csv` and `esef_sources_add_b.csv` list, per ticker and fiscal year, the package URL, the page where it was found, the package type and the HTTP status of the last check. The loader ignores rows without a working download and keeps one package per ticker and year.
- Most packages come from filings.xbrl.org. The rest are links on issuer investor pages.
- If two packages cover the same year, the newer filing wins because it carries restated comparatives (methodology section 2.3).
- For years where no consolidated package could be fetched by a script, headline lines were typed by hand from the annual-report PDF. Each typed value keeps its page number. What could not be sourced stays empty and appears in `data_quality`.

### NBP

- Exchange rates: table A mid rates for EUR, USD and CHF from `api.nbp.pl`, fetched in chunks of at most 366 days. Only EUR is used in calculations today, for Pepco's statements.
- Reference rate: the full history from the official `stopy_procentowe_archiwum.xml` file, merged with `stopy_procentowe.xml` (the rates currently in force) as a safeguard when the archive lags a fresh decision.
- Use: EUR translation, the cost of debt, the lease-interest proxy.
- NBP data are published with attribution, which the `source` column of `macro` and this page provide.

### Eurostat

Series come from the dissemination API, 2016 onward:

| Series in `macro` | Dataset |
|---|---|
| `pl_10y_yield` | `irt_lt_mcby_m`, Poland |
| `pl_hicp_yoy` | `prc_hicp_manr`, all items |
| `pl_gdp_growth_yoy` | `namq_10_gdp`, B1GQ, chain-linked volumes, annual change, seasonally and calendar adjusted |

Eurostat reuse is covered by its copyright notice, which permits reuse under CC BY 4.0 with attribution. Source: Eurostat. The 10-year yield is the risk-free rate in the WACC.

### GUS Local Data Bank (BDL)

Two annual series for Poland through the anonymous BDL API: registered unemployment rate (variable 60270) and average monthly gross wage (variable 64428). The client pauses 0.25 s after each request to stay below the anonymous per-second limit. The data are published by Statistics Poland (GUS) and are credited to it.

### Yahoo Finance chart API

Daily open, high, low, close, adjusted close and volume for the 20 constituents and for the Beta ETF WIG20TR (`ETFBW20TR.WA`), the market proxy for beta. Stooq now answers scripted clients with a browser challenge, so it is not used.

The prices are downloaded to the machine that runs the refresh and are not redistributed. Yahoo's terms do not permit it. Derived outputs that are not a price series, such as the betas in `wacc.parquet`, are published.

### GPW Benchmark

The WIG20 portfolio page gives the constituents, the package of shares and the weight of each. The refresh stores a snapshot on every run, checks that it has 20 rows with weights summing to 100%, and compares it with `companies.csv`. If the index composition changes, the refresh logs an error until the company list is updated.

The weights are not redistributed. Point 6.2 of the GPW market-data policy states that further distribution of delayed data requires a licence agreement.

## What the repository publishes and what stays local

Three curated tables are built from the Yahoo and GPW Benchmark data:

- `prices_daily`
- `market_summary`
- `index_snapshots`

They are listed in `.gitignore`, so `data/curated/` in the repository does not contain them. The consequences:

- Power BI reads `data/curated/` through the `DataFolder` parameter. With the GitHub URL, these three tables load empty and the pages that depend on them (for example Market) stay blank. After `uv run wig20 refresh` on your own machine, set `DataFolder` to your local `data\curated\` folder and Refresh: all tables load in full.
- Beta and WACC stay available to every user. They are published as derived single figures in `wacc.parquet`, one beta per ticker, and not as price series.
- `uv run wig20 excel` reads `market_summary`, and `uv run wig20 report` reads all three tables. A fresh clone needs one local refresh before it can build the Excel Master or the DOCX reports.
- `uv run wig20 validate`, and the CI run, check the tables that exist and skip the missing ones.

Everything else in `data/curated/` is republished: the statement data and metrics, FX rates, the macro series and the data-quality log.

## Seed files and their provenance

`data/seed/` holds everything that is not downloaded by a script. Typed values carry their source in the same row.

| File | Content | Provenance fields |
|---|---|---|
| `companies.csv` | the 20 constituents: ISIN, LEI, track, reporting currency, fiscal-year end, listing date, IFRS 16 start | |
| `canonical_items.csv`, `concept_overrides.csv` | mapping of taxonomy concepts to canonical items, and per-company replacements | `note` per override |
| `esef_sources*.csv` | registry of ESEF packages | `url`, `source_page`, `http_status` |
| `fundamentals_seed*.csv` | statement lines typed from annual reports, including gap-filling and lease-line files | `source_url`, `source_doc`, `page`, `note` |
| `quarterly_seed.csv` | interim periods for LTM | `source_url`, `source_doc`, `page`, `note` |
| `financials_regulatory.csv` | capital ratios, cost of risk, Solvency II, combined ratio, cash EBITDA | `source_url`, `source_doc`, `page`, `note` |
| `erp_history.csv` | equity risk premium by year (mature market plus country risk), from Aswath Damodaran's published country risk premium files | `source_url` and `note` per year |
| `company_facts_check.csv` | LEI cross-checks against GLEIF records | `source_url`, `note` |
| `assumptions.csv` | CIT rate (CIT Act), beta window, credit spread (author assumption) | `source`, `as_of`, `note` |
| `data_provenance.json` | per-number provenance of the sector ratios: source, page, download date, accounting frame, whether the figure was transformed | per record |
| `data_provenance_corp_b.json` | the same for the FY2016-2018 statement lines typed for five companies | per record |

Seeds are edited by hand when a new report is published.

## Scheduled refresh

`.github/workflows/refresh.yml` keeps the published Parquet files current. It runs on weekdays at 17:30 UTC, after the Warsaw session, and can be started manually. One run:

1. Restores the Actions cache (`data/raw` and the three local-only tables from the previous run) and installs the package with `uv sync`.
2. Copies the published `data/curated` aside.
3. Runs `uv run wig20 refresh`, which downloads, validates against the Pandera contracts and writes the files.
4. Runs `uv run wig20 validate`, then `scripts/refresh_guard.py` against the copy from step 2. The guard fails the job if the new `fundamentals`, `corporate_metrics`, `financial_metrics`, `wacc`, `macro` or `fx_daily` have fewer rows than the published ones, or if the `data_quality` error count grew. A cloud runner can fail to fetch a filing that a local machine had, so this stops a thinner dataset from replacing a fuller one.
5. Commits `data/curated` as `data: refresh <date>`. Because the three restricted tables are git-ignored, they are not part of the commit. They live in the Actions cache only.

Only one refresh runs at a time (`concurrency` group `refresh`). A separate workflow, `.github/workflows/ci.yml`, runs lint, type checks, tests, the contract validation and the Power BI project check on pushes to `main` and on pull requests, and skips pushes that only change `data/curated`.

On a local machine, `scripts/register_refresh_task.ps1` can register a Windows Task Scheduler job that runs the same refresh at 18:30. It is optional and not registered by default.

## Other material

- Code: MIT licence, see `LICENSE`.
- Banner photos in the Power BI report are from Wikimedia Commons. Authors and licences are in `powerbi/assets_src/LICENSE.md`.
- Deneb, the Vega-Lite custom visual used in the report, is a free certified AppSource visual that the report references.

## Trademarks and affiliation

"WIG20" is a trademark of GPW Benchmark. It is used here only to name the index whose constituents are analysed. Company, bank and product names identify the issuers. This project is not affiliated with, endorsed by or sponsored by GPW, GPW Benchmark or Yahoo.
