"""GUS Local Data Bank (BDL) API, anonymous access.

Anonymous limits are 5 requests/s, 100/15 min, 1000/12 h and 10000/7 days; a pause after
every request keeps bursts below the per-second cap, and the quotas are ample for the
handful of series used here.
"""

import time

import pandas as pd

from wig20_analytics.ingestion.http import HttpClient

BASE_URL = "https://bdl.stat.gov.pl/api/v1/data/by-unit"
_PAUSE_S = 0.25

# Discovered via /variables/search and /subjects (unit: Poland, annual, category "ogolem" = total).
GUS_SERIES: dict[str, int] = {
    "pl_registered_unemployment_rate_pct": 60270,  # subject P2392, registered unemployment rate, %
    "pl_avg_monthly_gross_wage_pln": 64428,  # subject P2497, average monthly gross wage, PLN
}


def fetch_bdl_variable(client: HttpClient, variable_id: int, unit_id: str = "000000000000") -> pd.DataFrame:
    """Annual values of one BDL variable for one territorial unit (default: Poland) as [year, value]."""
    payload = client.get_json(f"{BASE_URL}/{unit_id}", params={"var-id": variable_id, "format": "json"})
    time.sleep(_PAUSE_S)
    rows = [
        (int(v["year"]), float(v["val"]))
        for result in payload.get("results", [])
        for v in result["values"]
        if v.get("val") is not None
    ]
    return pd.DataFrame(
        {"year": pd.Series([y for y, _ in rows], dtype="int64"), "value": [v for _, v in rows]}
    ).astype({"value": "float64"})
