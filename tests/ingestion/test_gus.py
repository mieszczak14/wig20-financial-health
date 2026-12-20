from pathlib import Path

import httpx
import pytest

from wig20_analytics.ingestion import gus

from .helpers import client_for, fixture_bytes


def test_parses_annual_values_and_skips_nulls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gus, "_PAUSE_S", 0)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=fixture_bytes("bdl_data.json"))

    df = gus.fetch_bdl_variable(client_for(tmp_path, handler), 64428)
    assert list(df.columns) == ["year", "value"]
    assert df["year"].tolist() == [2022, 2023]
    assert df["value"].tolist() == [100.5, 110.25]
    assert seen[0].url.path.endswith("/data/by-unit/000000000000")
    assert seen[0].url.params["var-id"] == "64428"


def test_series_registry_holds_two_variables() -> None:
    assert sorted(gus.GUS_SERIES.values()) == [60270, 64428]
