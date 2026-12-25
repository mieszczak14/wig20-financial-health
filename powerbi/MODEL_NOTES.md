# WIG20 semantic model notes
Open `WIG20.pbip` in Power BI Desktop. Model: TMDL in `WIG20.SemanticModel/definition/`. Report: PBIR in
`WIG20.Report/definition/`, five pages (six with `--market`, local only) written by `scripts/build_report.py` (Deneb Vega-Lite specs live inside that script).

## Source and DataFolder
Every fact table is one M partition: `Parquet.Document(ReadFile("<file>.parquet"))` plus explicit column types. `ReadFile`
(`expressions.tmdl`) reads from the text parameter `DataFolder`: an `http...` value goes through `Web.Contents(DataFolder,
[RelativePath = file])`, anything else through `File.Contents`. The default is the `data/curated/` folder of the public GitHub
repo (raw URL), which a scheduled workflow updates, so Refresh in Desktop is all a reader needs (credentials: Anonymous). To
work on local files, set `DataFolder` to your checkout's `data\curated\` folder with a trailing backslash: Home > Transform data
> Edit parameters, or the single line in `expressions.tmdl` (close Desktop first).

PricesDaily, MarketSummary and IndexSnapshots come from exchange data that the repo does not redistribute. Their partitions
fall back to an empty table when DataFolder is a URL, so from GitHub they load empty (Beta and WACC still filled from `wacc.parquet`), and with a local folder after
`wig20 refresh` they load in full. The tracked report therefore has five pages and no price visuals;
`build_report.py --market --out DIR` writes the full six-page report (Market page, Index Weight and YTD Return on
Overview) for a local copy.

## Tables (17)
| Table | Kind | Key / role |
|---|---|---|
| Companies | dim | ticker (key), yahoo (price symbol), isin; track corporate/financial, subtrack |
| Years | dim, M | fiscal_year, min to max of fundamentals.parquet |
| Date | dim, M, date table | Date, Year, Quarter, Month, Year Month; spans first to last NBP FX year |
| Variant | static M table | Variant (Reported, Lease-adjusted), hidden Variant Key and Sort Order; disconnected |
| CorporateMetrics, WACC | fact | ticker, fiscal_year, variant (reported or lease_adjusted) |
| FinancialMetrics, Fundamentals, DataQuality | fact | ticker, fiscal_year |
| LTM | fact | ticker (one row per company) |
| PricesDaily, MarketSummary | fact | symbol = Companies[yahoo]; PricesDaily also date |
| FxDaily | fact | date, currency |
| IndexSnapshots | fact | isin |
| Macro, MetaRefresh | standalone | none |
| _Measures | calculated, measures only | 100 measures in display folders |

## Relationships (16, all single direction, many to one)
Companies 1:* CorporateMetrics, FinancialMetrics, WACC, Fundamentals, LTM, DataQuality (ticker); PricesDaily, MarketSummary
(yahoo to symbol); IndexSnapshots (isin). Years 1:* CorporateMetrics, FinancialMetrics, WACC, Fundamentals, DataQuality
(fiscal_year). Date 1:* PricesDaily, FxDaily (date). The benchmark symbol ETFBW20TR.WA is in PricesDaily and MarketSummary but
not in Companies: it shows under (Blank) company and is reachable only with no company filter.

## Variant logic
`[Selected Variant Key]` = SELECTEDVALUE(Variant[Variant Key], "reported"); every CorporateMetrics and WACC measure wraps its
aggregation in CALCULATE(..., Table[variant] = that key), so one variant is read at a time, Reported when nothing or several are
selected, and the two variants are never summed. Variant is disconnected on purpose: a slicer and a visual axis on Variant[Variant]
both work. FinancialMetrics, Fundamentals, LTM have no variant.

## Aggregation rules
- Ratios: stored value for exactly one company-year (IF(COUNTROWS(...) = 1, SUM(...))), blank otherwise; never averaged or summed.
- Flows (EBITDA, FCF, Revenue, Net Income, LTM items): SUM over the selection. Stocks (Net Debt, Invested Capital, Total Assets,
  Total Equity): need a single fiscal year in context, else blank.
- `... WIG20 Median`: MEDIANX over all companies of the same track (corporate or financial) with REMOVEFILTERS(Companies); needs
  one fiscal year; ROE median skips rows flagged n/m. Financial medians mix banks, insurers and KRUK, so NIM and similar are
  bank-only by data.
- `ROE YoY Change`, `EBITDA Margin YoY Change`, `Financials ROE YoY Change`: percentage points (value times 100).

## Measures (100) by display folder
Corporates 20 (+12 WIG20 Median): EBITDA, Net Debt, FCF, margins, ROS, ROA, ROE (+ROE Flag), liquidity, Debt Ratio, Net Debt to
EBITDA/Equity, Interest Cover, FCF Conversion, Altman Z2 and Zone, two YoY. DuPont 6. Returns vs WACC 7 (+3 median): Invested
Capital, ROIC, WACC, ROIC minus WACC, Beta, Cost of Equity. Fundamentals 4: Revenue, Net Income, Total Assets, Total Equity.
Financials 14 (+9 median): ROE, ROA, Equity to Assets, NIM, Cost to Income, Cost of Risk, Loans to Deposits, Tier 1, Total
Capital, Solvency II, Combined Ratio, Cash EBITDA, Net Debt to Cash EBITDA, ROE YoY. Market 11: Last Close, YTD/1Y Return, 52W
High/Low, Close Price, FX Mid Rate, Macro Value, Index Weight and more. LTM 5. Data quality 3. Meta 6 (Data Refreshed Label,
Selected Variant, ...). Formats: % one decimal (NIM, cost of risk two), x two decimals, PLN m `#,0.0`, YoY in `pp`.

## Checks
`uv run python scripts/check_powerbi_model.py` (also `tests/test_powerbi_model.py`) checks TMDL structure, every column and measure
reference in DAX, relationship columns and types, M column lists against the Parquet files, variant keys, PBIR JSON.
It cannot run the DAX engine: validate measures in Desktop or through the Power BI Modeling MCP.

Years and Date are Power Query, not DAX calculated tables: a calculated table built from a table that relates back to it
made Desktop's Refresh fail with a cyclic reference. After changing a partition type, delete `.pbi/cache.abf` once.
