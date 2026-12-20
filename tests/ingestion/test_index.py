from pathlib import Path

import httpx
import pytest

from wig20_analytics.ingestion.http import HttpClient
from wig20_analytics.ingestion.index import COLUMNS, fetch_wig20_portfolio

from .helpers import client_for, fixture_bytes, serve


def test_parses_portfolio(tmp_path: Path) -> None:
    df = fetch_wig20_portfolio(client_for(tmp_path, serve("gpw_portfolio.html")))
    assert list(df.columns) == COLUMNS
    assert len(df) == 20
    assert df["snapshot_date"].dtype == "datetime64[ns]"
    assert df["snapshot_date"].eq(df["snapshot_date"].iloc[0]).all()
    assert str(df["snapshot_date"].iloc[0].date()) == "2025-01-31"
    first = df.iloc[0]
    assert (first["instrument"], first["isin"]) == ("FAKE01", "XS0000000001")
    assert first["shares_in_index"] == 1_000_000  # NBSP thousands separators
    assert first["package_pln"] == 1_234_567_890
    assert first["weight_pct"] == 6.0  # decimal comma
    assert df["weight_pct"].sum() == pytest.approx(100)


def test_request_carries_index_params(tmp_path: Path) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=fixture_bytes("gpw_portfolio.html"))

    fetch_wig20_portfolio(client_for(tmp_path, handler))
    params = seen[0].url.params
    assert (params["isin"], params["cmng_id"], params["start"]) == ("PL9999999987", "1010", "ajaxPortfolio")
    assert params["time"].isdigit()


def _client_with(tmp_path: Path, html: str) -> HttpClient:
    return client_for(tmp_path, lambda r: httpx.Response(200, text=html))


def test_rejects_wrong_row_count(tmp_path: Path) -> None:
    html = fixture_bytes("gpw_portfolio.html").decode()
    truncated = html.rsplit("<tr>", 1)[0] + "</table>"
    with pytest.raises(ValueError, match="19 rows"):
        fetch_wig20_portfolio(_client_with(tmp_path, truncated))


def test_rejects_weights_not_summing_to_100(tmp_path: Path) -> None:
    html = fixture_bytes("gpw_portfolio.html").decode().replace("6,000", "6,500", 1)
    with pytest.raises(ValueError, match="weights sum"):
        fetch_wig20_portfolio(_client_with(tmp_path, html))


def test_rejects_page_without_table(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not found"):
        fetch_wig20_portfolio(_client_with(tmp_path, "<div>maintenance</div>"))
