"""Pandera contracts for every curated table. A refresh writes nothing unless all of them pass."""

import pandera.pandas as pa
from pandera.pandas import Check, Column, DataFrameSchema

TICKER = Column(str, Check.str_matches(r"^[A-Z0-9]{3}$"))
YEAR = Column(int, Check.in_range(2010, 2100))

companies = DataFrameSchema(
    {
        "ticker": TICKER,
        "isin": Column(str, Check.str_matches(r"^[A-Z]{2}[A-Z0-9]{9}\d$")),
        "yahoo": Column(str, Check.str_endswith(".WA")),
        "track": Column(str, Check.isin(["corporate", "financial"])),
        "report_currency": Column(str, Check.isin(["PLN", "EUR"])),
        "fy_end_month": Column(int, Check.in_range(1, 12)),
    },
    unique=["ticker"],
)

index_snapshots = DataFrameSchema(
    {
        "snapshot_date": Column("datetime64[ns]"),
        "isin": Column(str),
        "weight_pct": Column(float, Check.in_range(0, 100)),
    },
    unique=["snapshot_date", "isin"],
)

prices_daily = DataFrameSchema(
    {
        "date": Column("datetime64[ns]"),
        "symbol": Column(str),
        "close": Column(float, Check.gt(0)),
        "adj_close": Column(float, Check.gt(0)),
        "volume": Column("Int64", Check.ge(0), nullable=True),
    },
    unique=["date", "symbol"],
)

fx_daily = DataFrameSchema(
    {
        "date": Column("datetime64[ns]"),
        "currency": Column(str),
        "mid": Column(float, Check.in_range(0.5, 10)),
    },
    unique=["date", "currency"],
)

macro = DataFrameSchema(
    {"series": Column(str), "period": Column(str), "value": Column(float), "source": Column(str)},
    unique=["series", "period"],
)

fundamentals = DataFrameSchema(
    {
        "ticker": TICKER,
        "fiscal_year": YEAR,
        "item": Column(str),
        "value_pln_m": Column(float),
        "source": Column(str, Check.isin(["esef", "seed"])),
        "source_ref": Column(str),
    },
    unique=["ticker", "fiscal_year", "item"],
)

corporate_metrics = DataFrameSchema(
    {
        "ticker": TICKER,
        "fiscal_year": YEAR,
        "variant": Column(str, Check.isin(["reported", "lease_adjusted"])),
        "lease_basis": Column(str),
        "altman_zone": Column(str, Check.isin(["safe", "grey", "distress", "n/a"])),
        "current_ratio": Column(float, Check.ge(0), nullable=True),
        "debt_ratio": Column(float, Check.ge(0), nullable=True),
        "roe": Column(float, nullable=True),
        "roic": Column(float, nullable=True),
    },
    unique=["ticker", "fiscal_year", "variant"],
)

financial_metrics = DataFrameSchema(
    {
        "ticker": TICKER,
        "fiscal_year": YEAR,
        "subtrack": Column(str, Check.isin(["bank", "insurer", "debt_collector"])),
        "nim": Column(float, Check.in_range(-0.05, 0.15), nullable=True),
        "cost_income": Column(float, Check.in_range(0, 2), nullable=True),
    },
    unique=["ticker", "fiscal_year"],
)

wacc = DataFrameSchema(
    {
        "ticker": TICKER,
        "fiscal_year": YEAR,
        "variant": Column(str),
        "wacc": Column(float, Check.in_range(0, 0.3), nullable=True),
    },
    unique=["ticker", "fiscal_year", "variant"],
)

market_summary = DataFrameSchema(
    {"symbol": Column(str), "last_close": Column(float, Check.gt(0))}, unique=["symbol"]
)

ltm = DataFrameSchema({"ticker": TICKER, "period_end": Column("datetime64[ns]")}, unique=["ticker"])

data_quality = DataFrameSchema(
    {
        "check": Column(str),
        "severity": Column(str, Check.isin(["info", "warning", "error"])),
        "ticker": Column(str, nullable=True),
        "fiscal_year": Column(float, nullable=True),
        "detail": Column(str),
    }
)

meta_refresh = DataFrameSchema(
    {
        "refreshed_at": Column("datetime64[ns]"),
        "data_refreshed_through": Column("datetime64[ns]"),
        "label": Column(str, Check.str_startswith("Data Refreshed Through: ")),
        "package_version": Column(str),
    },
    checks=Check(lambda df: len(df) == 1, element_wise=False),
)

SCHEMAS: dict[str, pa.DataFrameSchema] = {
    "companies": companies,
    "index_snapshots": index_snapshots,
    "prices_daily": prices_daily,
    "fx_daily": fx_daily,
    "macro": macro,
    "fundamentals": fundamentals,
    "corporate_metrics": corporate_metrics,
    "financial_metrics": financial_metrics,
    "wacc": wacc,
    "market_summary": market_summary,
    "ltm": ltm,
    "data_quality": data_quality,
    "meta_refresh": meta_refresh,
}
