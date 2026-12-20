"""`wig20 refresh`: ingest -> normalize -> analyze -> validate -> write curated Parquet."""

import logging
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pandas as pd

from wig20_analytics import __version__, seed
from wig20_analytics.analytics import corporates, financials, ltm, market
from wig20_analytics.config import CURATED_DIR, HISTORY_START_YEAR, SEED_DIR
from wig20_analytics.exporters.parquet import read_table, write_tables
from wig20_analytics.ingestion import esef, eurostat, gus, index, nbp, prices
from wig20_analytics.ingestion.http import HttpClient
from wig20_analytics.normalization import canonical, ifrs16, statements
from wig20_analytics.validation.checks import DQ_COLUMNS, run_checks

log = logging.getLogger(__name__)

# Yahoo keeps no history for WSE indices (WIG.WA, WIG20.WA return one row); the Beta ETF WIG20TR
# (listed 2019-01) tracks the total-return index and covers the 5-year beta window.
MARKET_INDEX = "ETFBW20TR.WA"
INDEX_SYMBOLS = [MARKET_INDEX]
FX_CURRENCIES = ["EUR", "USD", "CHF"]
KEYS = ["ticker", "fiscal_year"]


class _Issues:
    """Collects non-fatal problems for the data_quality table."""

    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str | None, float | None, str]] = []

    def add(
        self, check: str, severity: str, detail: str, ticker: str | None = None, year: float | None = None
    ) -> None:
        log.log(
            logging.ERROR if severity == "error" else logging.WARNING,
            "%s %s %s: %s",
            check,
            ticker,
            year,
            detail,
        )
        self.rows.append((check, severity, ticker, year, detail))

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows, columns=DQ_COLUMNS).astype({"fiscal_year": float})


def _with_fallback(
    name: str, fetch: Callable[[], pd.DataFrame], issues: _Issues, out_dir: Path
) -> pd.DataFrame:
    """A failed source keeps the last validated table, so a flaky API never empties the dashboard."""
    try:
        return fetch()
    except Exception as exc:
        previous = read_table(name, out_dir)
        if previous is None:
            raise
        issues.add("source_unavailable", "warning", f"{name}: {exc!s:.200}; kept previous refresh")
        return previous


def _year_mean(periods: pd.Series, values: pd.Series) -> pd.Series:
    return values.groupby(periods.str[:4].astype(int)).mean()


def _rate_by_year(effective: pd.DataFrame, last_year: int) -> pd.Series:
    """Average of the NBP reference rate in force at each month end, per calendar year."""
    s = effective.sort_values("effective_date").set_index("effective_date")["reference_rate_pct"]
    months = pd.date_range(f"{HISTORY_START_YEAR}-01-31", f"{last_year}-12-31", freq="ME")
    in_force = s.reindex(s.index.union(months)).ffill().reindex(months)
    return in_force.groupby(pd.DatetimeIndex(in_force.index).year).mean()


def fetch_fundamentals(
    client: HttpClient, companies: pd.DataFrame, issues: _Issues, seed_dir: Path
) -> pd.DataFrame:
    items = seed.canonical_items(seed_dir)
    overrides = seed.concept_overrides(seed_dir)
    track = companies.set_index("ticker")["track"]
    parts = []
    src = seed.esef_sources(seed_dir)
    for ticker, fy, url in zip(
        src["ticker"].astype(str), src["fiscal_year"].astype(int), src["url"].astype(str), strict=True
    ):
        relevant = items[items["track"].isin(["all", track.get(ticker, "corporate")])]
        try:
            facts = esef.extract_facts(esef.load_package(client, url))
            mapped = canonical.map_facts(facts, relevant, overrides[overrides["ticker"] == ticker])
        except Exception as exc:  # one broken package must not stop the others
            issues.add("esef_package", "error", f"{url}: {exc!s:.200}", ticker, fy)
            continue
        if mapped.empty:
            issues.add("esef_package", "warning", f"no canonical facts in {url}", ticker, fy)
            continue
        parts.append(mapped.assign(ticker=ticker, filing_year=fy, url=url))
    esef_rows = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    return statements.combine(esef_rows, seed.fundamentals(seed_dir))


def refresh(
    as_of: date | None = None, out_dir: Path = CURATED_DIR, seed_dir: Path = SEED_DIR
) -> dict[str, int]:
    as_of_ts = pd.Timestamp(as_of or date.today())
    start = date(HISTORY_START_YEAR, 1, 1)
    issues = _Issues()
    companies = seed.companies(seed_dir)
    items = seed.canonical_items(seed_dir)
    assume = seed.assumptions(seed_dir)

    with HttpClient() as client:
        snap = _with_fallback("index_snapshots", lambda: index.fetch_wig20_portfolio(client), issues, out_dir)
        history = read_table("index_snapshots", out_dir)
        snapshots = pd.concat([history, snap]) if history is not None else snap
        snapshots = snapshots.drop_duplicates(["snapshot_date", "isin"], keep="last").reset_index(drop=True)
        latest = set(snapshots.loc[snapshots["snapshot_date"] == snapshots["snapshot_date"].max(), "isin"])
        if latest != set(companies["isin"]):
            issues.add(
                "index_composition",
                "error",
                f"WIG20 changed; update companies.csv: in={sorted(latest - set(companies['isin']))} "
                f"out={sorted(set(companies['isin']) - latest)}",
            )

        symbols = [*companies["yahoo"], *INDEX_SYMBOLS]
        px = _with_fallback(
            "prices_daily",
            lambda: pd.concat(
                [prices.fetch_daily_prices(client, s, start, as_of_ts.date()) for s in symbols]
            ),
            issues,
            out_dir,
        )
        fx = _with_fallback(
            "fx_daily",
            lambda: pd.concat([nbp.fetch_fx_rates(client, c, start, as_of_ts.date()) for c in FX_CURRENCIES]),
            issues,
            out_dir,
        )

        def _macro() -> pd.DataFrame:
            ref = nbp.fetch_reference_rate(client)
            frames = [
                pd.DataFrame(
                    {
                        "series": "nbp_reference_rate",
                        "period": ref["effective_date"].dt.strftime("%Y-%m-%d"),
                        "value": ref["reference_rate_pct"],
                        "source": "NBP",
                    }
                )
            ]
            for name, (dataset, filters) in eurostat.EUROSTAT_SERIES.items():
                e = eurostat.fetch_eurostat(client, dataset, filters, since=str(HISTORY_START_YEAR))
                frames.append(e.assign(series=name, source=f"Eurostat {dataset}"))
            for name, var_id in gus.GUS_SERIES.items():
                g = gus.fetch_bdl_variable(client, var_id)
                frames.append(
                    pd.DataFrame(
                        {
                            "series": name,
                            "period": g["year"].astype(str),
                            "value": g["value"],
                            "source": f"GUS BDL var {var_id}",
                        }
                    )
                )
            return pd.concat(frames, ignore_index=True)[["series", "period", "value", "source"]]

        macro = _with_fallback("macro", _macro, issues, out_dir)
        fund = fetch_fundamentals(client, companies, issues, seed_dir)

    fund = statements.convert_to_pln(fund, items, fx)
    fund = fund.merge(companies[["ticker"]], on="ticker")  # drop anything outside the current index
    last_fy = int(fund["fiscal_year"].max()) if not fund.empty else as_of_ts.year - 1

    wide = fund.pivot_table(index=KEYS, columns="item", values="value_pln_m")
    track_of = dict(zip(companies["ticker"], companies["track"], strict=True))
    row_track = wide.index.get_level_values("ticker").map(track_of)
    corp_wide = wide[row_track == "corporate"]
    fin_wide = wide[row_track == "financial"]

    ref = macro[macro["series"] == "nbp_reference_rate"].assign(
        effective_date=lambda d: pd.to_datetime(d["period"]), reference_rate_pct=lambda d: d["value"]
    )
    ref_by_year = _rate_by_year(ref, as_of_ts.year)
    kd = ref_by_year / 100 + assume["credit_spread_bps"] / 10_000  # also the lease interest proxy rate
    bases = ifrs16.lease_bases(corp_wide, companies.set_index("ticker")["ifrs16_from"], kd)
    corp = corporates.ratios(bases, assume["tax_rate_pl"])
    betas = market.weekly_beta(px, MARKET_INDEX, as_of_ts)
    betas.index = betas.index.map(dict(zip(companies["yahoo"], companies["ticker"], strict=True)))
    y10 = macro[macro["series"] == "pl_10y_yield"]
    rf = _year_mean(y10["period"], y10["value"])
    erp = seed.erp_history(seed_dir).set_index("year")["total_erp"]
    w = corporates.wacc(
        bases, betas, rf, erp, ref_by_year, assume["credit_spread_bps"], assume["tax_rate_pl"]
    )
    corp = corp.join(w[["wacc"]])
    corp["roic_minus_wacc"] = corp["roic"] - corp["wacc"]

    fin = financials.bank_and_other_ratios(fin_wide, companies.set_index("ticker")["subtrack"])
    fin = fin.join(financials.regulatory_wide(seed.regulatory(seed_dir)), how="left")

    quarterly = seed.quarterly(seed_dir)
    if not quarterly.empty:
        quarterly = statements.convert_to_pln(
            quarterly.assign(value_pln_m=quarterly["value_m"]), items, fx
        )  # flows at 12-month average rate: an approximation for 9-month periods
    ltm_table = ltm.ltm(fund, quarterly)
    for ticker, track in zip(companies["ticker"], companies["track"], strict=True):
        needed = (
            ["revenue", "ebitda", "net_income_parent", "net_debt"]
            if track == "corporate"
            else ["net_income_parent"]
        )
        row = ltm_table[ltm_table["ticker"] == ticker]
        missing = needed if row.empty else [c for c in needed if pd.isna(row[c].iloc[0])]
        if missing:
            issues.add("ltm_incomplete", "warning", "missing: " + ", ".join(missing), ticker)

    dq = pd.concat(
        [issues.frame(), run_checks(fund, companies, HISTORY_START_YEAR, last_fy)], ignore_index=True
    )
    through = pd.Timestamp(px["date"].max()).normalize()
    tables = {
        "companies": companies,
        "index_snapshots": snapshots,
        "prices_daily": px.reset_index(drop=True),
        "fx_daily": fx.reset_index(drop=True),
        "macro": macro,
        "fundamentals": fund,
        "corporate_metrics": corp.reset_index(),
        "financial_metrics": fin.reset_index(),
        "wacc": w.reset_index(),
        "market_summary": market.price_summary(px, as_of_ts),
        "ltm": ltm_table,
        "data_quality": dq,
        "meta_refresh": pd.DataFrame(
            {
                "refreshed_at": [pd.Timestamp.now().floor("s")],
                "data_refreshed_through": [through],
                "label": [f"Data Refreshed Through: {through:%Y-%m-%d}"],
                "package_version": [__version__],
                "last_fiscal_year": [last_fy],
                "dq_errors": [int((dq["severity"] == "error").sum())],
                "dq_warnings": [int((dq["severity"] == "warning").sum())],
            }
        ),
    }
    return write_tables(tables, out_dir)
