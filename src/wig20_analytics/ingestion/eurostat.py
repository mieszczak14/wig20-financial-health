"""Eurostat dissemination API (JSON-stat 2.0)."""

import pandas as pd

from wig20_analytics.ingestion.http import HttpClient

BASE_URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"

# name -> (dataset, filters); every preset leaves a single series (verified live, all non-time
# dimensions have size 1). Periods: monthly "2025-10", quarterly "2025-Q3".
EUROSTAT_SERIES: dict[str, tuple[str, dict[str, str]]] = {
    "pl_10y_yield": ("irt_lt_mcby_m", {"geo": "PL"}),
    "pl_hicp_yoy": ("prc_hicp_manr", {"geo": "PL", "coicop": "CP00"}),
    "pl_gdp_growth_yoy": (
        "namq_10_gdp",
        {"geo": "PL", "na_item": "B1GQ", "unit": "CLV_PCH_SM", "s_adj": "SCA"},
    ),
}


def fetch_eurostat(client: HttpClient, dataset: str, filters: dict[str, str], since: str) -> pd.DataFrame:
    """One time series as [period, value]; `filters` must narrow every other dimension to one member."""
    params: dict[str, str | int] = {"format": "JSON", "lang": "EN", "sinceTimePeriod": since, **filters}
    data = client.get_json(f"{BASE_URL}/{dataset}", params=params)
    sizes = dict(zip(data["id"], data["size"], strict=True))
    extra = {k: n for k, n in sizes.items() if k != "time" and n != 1}
    if extra:
        raise ValueError(f"{dataset}: filters leave several series, add filters for {sorted(extra)}")
    index = data["dimension"]["time"]["category"]["index"]
    periods = index if isinstance(index, list) else sorted(index, key=index.__getitem__)
    values = data.get("value") or {}
    pairs = values.items() if isinstance(values, dict) else enumerate(values)
    by_position = {int(pos): val for pos, val in pairs if val is not None}
    rows = [(period, float(by_position[i])) for i, period in enumerate(periods) if i in by_position]
    return pd.DataFrame(
        {"period": pd.Series([p for p, _ in rows], dtype="str"), "value": [v for _, v in rows]}
    ).astype({"value": "float64"})
