"""End-to-end `refresh()` offline: every HTTP source served from fixtures, real seed, Pandera on write."""

from pathlib import Path

import httpx
import pandas as pd
import pytest

from tests.ingestion.helpers import client_for, fixture_bytes
from wig20_analytics import pipeline, seed
from wig20_analytics.exporters.parquet import read_table

ROUTES = {
    "gpwbenchmark.pl": "gpw_portfolio.html",
    "query1.finance.yahoo.com": "yahoo_chart.json",
    "ec.europa.eu": "eurostat_jsonstat.json",
    "bdl.stat.gov.pl": "bdl_data.json",
}


def _handler(request: httpx.Request) -> httpx.Response:
    if request.url.host == "static.nbp.pl":
        name = "nbp_rates_archive.xml" if "archiwum" in request.url.path else "nbp_rates_current.xml"
    elif request.url.host == "api.nbp.pl":
        start, end = request.url.path.strip("/").split("/")[-2:]
        if not start <= "2023-01-02" <= end:  # fixture dates; other yearly chunks have no rates
            return httpx.Response(404)
        name = "nbp_fx.json"
    else:
        name = ROUTES[request.url.host]
    return httpx.Response(200, content=fixture_bytes(name))


def test_refresh_end_to_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pipeline, "HttpClient", lambda: client_for(tmp_path, _handler))
    real_sources = seed.esef_sources
    monkeypatch.setattr(seed, "esef_sources", lambda d: real_sources(d).iloc[:0])  # seed-only
    real_quarterly = seed.quarterly
    # FX fixture only covers early 2023; foreign-currency interim rows (PCO EUR) would have no NBP rate
    monkeypatch.setattr(seed, "quarterly", lambda d: real_quarterly(d).query("currency == 'PLN'"))

    out = tmp_path / "curated"
    counts = pipeline.refresh(as_of=pd.Timestamp("2025-01-31").date(), out_dir=out)

    assert len(counts) == 13 and all(n > 0 for n in counts.values())
    fund = read_table("fundamentals", out)
    assert fund is not None and set(fund["source"]) == {"seed"}
    meta = read_table("meta_refresh", out)
    assert meta is not None and meta["label"].iloc[0].startswith("Data Refreshed Through: ")
    # last Yahoo fixture bar: 2025-01-07 23:30 UTC = 2025-01-08 in Warsaw
    assert meta["data_refreshed_through"].iloc[0] == pd.Timestamp("2025-01-08")
