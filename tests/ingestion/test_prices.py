from datetime import date
from pathlib import Path

import httpx
import pytest

from wig20_analytics.ingestion.prices import COLUMNS, fetch_daily_prices

from .helpers import client_for, fixture_bytes, serve


def test_parses_bars_with_local_dates_and_drops_null_close(tmp_path: Path) -> None:
    client = client_for(tmp_path, serve("yahoo_chart.json"))
    df = fetch_daily_prices(client, "FAKE.WA", date(2025, 1, 1), date(2025, 1, 31))
    assert list(df.columns) == COLUMNS
    assert df["date"].dtype == "datetime64[ns]"
    # 4 bars, one with a null close; the last timestamp is 23:30 UTC = 00:30 the next day in Warsaw
    assert [d.date().isoformat() for d in df["date"]] == ["2025-01-02", "2025-01-03", "2025-01-08"]
    assert df["symbol"].eq("FAKE.WA").all()
    assert df["close"].tolist() == [10.5, 11.0, 12.0]
    assert df["adj_close"].tolist() == [9.5, 10.0, 11.0]
    assert df["volume"].tolist() == [1000, 2000, 3000]


def test_request_window_is_inclusive_of_end_date(tmp_path: Path) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=fixture_bytes("yahoo_chart.json"))

    fetch_daily_prices(client_for(tmp_path, handler), "FAKE.WA", date(2025, 1, 1), date(2025, 1, 31))
    params = seen[0].url.params
    assert seen[0].url.path.endswith("/FAKE.WA")
    assert params["period1"] == "1735689600"  # 2025-01-01T00:00Z
    assert params["period2"] == "1738368000"  # 2025-02-01T00:00Z
    assert (params["interval"], params["includeAdjustedClose"]) == ("1d", "true")


def test_empty_range_returns_empty_typed_frame(tmp_path: Path) -> None:
    df = fetch_daily_prices(
        client_for(tmp_path, serve("yahoo_empty.json")), "FAKE.WA", date(2025, 1, 4), date(2025, 1, 5)
    )
    assert df.empty
    assert list(df.columns) == COLUMNS
    assert df["date"].dtype == "datetime64[ns]"


def test_api_error_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="delisted"):
        fetch_daily_prices(
            client_for(tmp_path, serve("yahoo_error.json")), "GONE.WA", date(2025, 1, 1), date(2025, 1, 2)
        )
