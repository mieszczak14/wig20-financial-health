import copy
import json
from pathlib import Path

import httpx
import pytest

from wig20_analytics.ingestion.eurostat import EUROSTAT_SERIES, fetch_eurostat

from .helpers import client_for, fixture_bytes, serve


def test_parses_sparse_jsonstat_values(tmp_path: Path) -> None:
    df = fetch_eurostat(client_for(tmp_path, serve("eurostat_jsonstat.json")), "ds", {"geo": "PL"}, "2025-01")
    assert list(df.columns) == ["period", "value"]
    assert df["period"].tolist() == ["2025-01", "2025-02", "2025-04"]  # 2025-03 has no value
    assert df["value"].tolist() == [1.5, 2.5, 3.5]


def test_request_carries_filters_and_since(tmp_path: Path) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=fixture_bytes("eurostat_jsonstat.json"))

    fetch_eurostat(client_for(tmp_path, handler), "prc_hicp_manr", {"geo": "PL", "coicop": "CP00"}, "2024-01")
    params = seen[0].url.params
    assert seen[0].url.path.endswith("/data/prc_hicp_manr")
    assert (params["format"], params["sinceTimePeriod"], params["geo"], params["coicop"]) == (
        "JSON",
        "2024-01",
        "PL",
        "CP00",
    )


def test_dense_list_values_and_quarterly_periods(tmp_path: Path) -> None:
    payload = {
        "id": ["geo", "time"],
        "size": [1, 2],
        "dimension": {"time": {"category": {"index": ["2025-Q1", "2025-Q2"]}}},
        "value": [3.0, None],
    }
    client = client_for(tmp_path, lambda r: httpx.Response(200, content=json.dumps(payload).encode()))
    df = fetch_eurostat(client, "ds", {}, "2025-Q1")
    assert df.to_dict("list") == {"period": ["2025-Q1"], "value": [3.0]}


def test_several_series_are_rejected(tmp_path: Path) -> None:
    payload = copy.deepcopy(json.loads(fixture_bytes("eurostat_jsonstat.json")))
    payload["size"] = [1, 2, 4]
    client = client_for(tmp_path, lambda r: httpx.Response(200, content=json.dumps(payload).encode()))
    with pytest.raises(ValueError, match=r"\['geo'\]"):
        fetch_eurostat(client, "ds", {}, "2025-01")


def test_presets_are_well_formed() -> None:
    assert set(EUROSTAT_SERIES) == {"pl_10y_yield", "pl_hicp_yoy", "pl_gdp_growth_yoy"}
    assert all(filters["geo"] == "PL" for _, filters in EUROSTAT_SERIES.values())
