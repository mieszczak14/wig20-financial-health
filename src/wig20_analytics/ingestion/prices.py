"""Daily prices from the Yahoo Finance chart API.

Stooq is intentionally not used: it now serves a JavaScript proof-of-work challenge to
non-browser clients, so it cannot be fetched with a plain HTTP client.
"""

from datetime import UTC, date, datetime, timedelta

import numpy as np
import pandas as pd

from wig20_analytics.ingestion._dates import to_date_ns
from wig20_analytics.ingestion.http import HttpClient

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
COLUMNS = ["date", "symbol", "open", "high", "low", "close", "adj_close", "volume"]
_PRICE_COLS = ["open", "high", "low", "close", "adj_close"]


def _epoch(day: date) -> int:
    return int(datetime(day.year, day.month, day.day, tzinfo=UTC).timestamp())


def fetch_daily_prices(client: HttpClient, symbol: str, start: date, end: date) -> pd.DataFrame:
    """Daily bars for `start..end` inclusive; `date` is the exchange-local trading date."""
    params: dict[str, str | int] = {
        "period1": _epoch(start),
        "period2": _epoch(end + timedelta(days=1)),
        "interval": "1d",
        "events": "div,split",
        "includeAdjustedClose": "true",
    }
    chart = client.get_json(URL.format(symbol=symbol), params=params)["chart"]
    if chart.get("error") or not chart.get("result"):
        raise ValueError(f"Yahoo returned no result for {symbol}: {chart.get('error')}")
    result = chart["result"][0]
    timestamps = result.get("timestamp") or []  # absent when the range holds no trading day
    quote = result["indicators"]["quote"][0] if timestamps else {}
    adj_close = (result["indicators"].get("adjclose") or [{}])[0].get("adjclose")
    local_time = pd.to_datetime(timestamps, unit="s", utc=True).tz_convert(
        result["meta"]["exchangeTimezoneName"]
    )
    df = pd.DataFrame(
        {
            "date": to_date_ns(local_time.tz_localize(None)),
            "symbol": symbol,
            "open": quote.get("open", []),
            "high": quote.get("high", []),
            "low": quote.get("low", []),
            "close": quote.get("close", []),
            "adj_close": adj_close if adj_close is not None else np.nan,
            "volume": quote.get("volume", []),
        },
        columns=COLUMNS,
    )
    df = df.dropna(subset=["close"]).reset_index(drop=True)
    return df.astype(dict.fromkeys(_PRICE_COLS, "float64") | {"volume": "Int64"})
