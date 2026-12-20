from datetime import date
from pathlib import Path

import httpx
import pytest

from wig20_analytics.ingestion.nbp import fetch_fx_rates, fetch_reference_rate

from .helpers import client_for, fixture_bytes


def test_fx_rates_are_chunked_and_404_means_empty_chunk(tmp_path: Path) -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if len(paths) == 1:
            return httpx.Response(200, content=fixture_bytes("nbp_fx.json"))
        return httpx.Response(404, text="404 NotFound - Not Found - Brak danych")

    df = fetch_fx_rates(client_for(tmp_path, handler), "EUR", date(2023, 1, 1), date(2025, 6, 30))
    assert paths == [
        "/api/exchangerates/rates/a/eur/2023-01-01/2024-01-02/",  # 367 days, the API maximum
        "/api/exchangerates/rates/a/eur/2024-01-03/2025-01-03/",
        "/api/exchangerates/rates/a/eur/2025-01-04/2025-06-30/",
    ]
    assert list(df.columns) == ["date", "currency", "mid"]
    assert df["date"].dtype == "datetime64[ns]"
    assert df["date"].dt.strftime("%Y-%m-%d").tolist() == ["2023-01-02", "2023-01-03"]
    assert df["currency"].tolist() == ["EUR", "EUR"]
    assert df["mid"].tolist() == [4.5, 4.6]


def test_fx_rates_all_chunks_empty(tmp_path: Path) -> None:
    client = client_for(tmp_path, lambda r: httpx.Response(404))
    df = fetch_fx_rates(client, "eur", date(2025, 1, 4), date(2025, 1, 5))
    assert df.empty
    assert list(df.columns) == ["date", "currency", "mid"]
    assert df["date"].dtype == "datetime64[ns]"


def test_fx_rates_other_http_errors_propagate(tmp_path: Path) -> None:
    client = client_for(tmp_path, lambda r: httpx.Response(400))
    with pytest.raises(httpx.HTTPStatusError):
        fetch_fx_rates(client, "EUR", date(2025, 1, 1), date(2025, 1, 5))


def test_reference_rate_merges_archive_and_current(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        name = "nbp_rates_archive.xml" if "archiwum" in request.url.path else "nbp_rates_current.xml"
        return httpx.Response(200, content=fixture_bytes(name))

    df = fetch_reference_rate(client_for(tmp_path, handler))
    assert list(df.columns) == ["effective_date", "reference_rate_pct"]
    assert df["effective_date"].dtype == "datetime64[ns]"
    # archive: date on <pozycje> (with BOM); current file: on <pozycja>; 2025-03-05 is in both
    assert df["effective_date"].dt.strftime("%Y-%m-%d").tolist() == ["2024-01-10", "2024-06-12", "2025-03-05"]
    assert df["reference_rate_pct"].tolist() == [5.75, 5.5, 5.25]
