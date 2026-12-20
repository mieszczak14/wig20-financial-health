"""NBP data: table A exchange rates (REST API) and the reference rate (official XML files).

Reference rate sources (checked live): `stopy_procentowe_archiwum.xml` holds every change
since 1998 (it already contained the latest change effective 2026-03-05);
`stopy_procentowe.xml` holds only the rates currently in force and is merged in as a safety
net in case the archive lags behind a fresh decision.
"""

import xml.etree.ElementTree as ET
from datetime import date, timedelta

import httpx
import pandas as pd

from wig20_analytics.ingestion._dates import to_date_ns
from wig20_analytics.ingestion.http import HttpClient

FX_URL = "https://api.nbp.pl/api/exchangerates/rates/a/{code}/{start}/{end}/"
RATES_ARCHIVE_URL = "https://static.nbp.pl/dane/stopy/stopy_procentowe_archiwum.xml"
RATES_CURRENT_URL = "https://static.nbp.pl/dane/stopy/stopy_procentowe.xml"
_MAX_SPAN_DAYS = 366  # the API accepts at most 367 days per request (both ends inclusive)


def fetch_fx_rates(client: HttpClient, currency: str, start: date, end: date) -> pd.DataFrame:
    """Daily table A mid rates (PLN per unit of `currency`).

    The API answers 404 both for a range without publications (holidays) and for an
    unknown currency code, so a typo in `currency` yields an empty frame, not an error.
    """
    rows: list[tuple[str, float]] = []
    chunk_start = start
    while chunk_start <= end:
        chunk_end = min(chunk_start + timedelta(days=_MAX_SPAN_DAYS), end)
        url = FX_URL.format(code=currency.lower(), start=chunk_start, end=chunk_end)
        try:
            payload = client.get_json(url, params={"format": "json"})
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 404:
                raise
        else:
            rows += [(r["effectiveDate"], r["mid"]) for r in payload["rates"]]
        chunk_start = chunk_end + timedelta(days=1)
    return pd.DataFrame(
        {
            "date": to_date_ns([d for d, _ in rows]),
            "currency": currency.upper(),
            "mid": pd.Series([m for _, m in rows], dtype="float64"),
        }
    )


def _reference_rows(xml_text: str) -> list[tuple[str, float]]:
    """(effective date, rate %) of every `ref` item.

    The archive carries the date on the parent <pozycje>, the current file on <pozycja> itself.
    """
    rows = []
    for group in ET.fromstring(xml_text).iter():
        for item in group.findall("pozycja"):
            if item.get("id") == "ref":
                effective = item.get("obowiazuje_od") or group.get("obowiazuje_od") or ""
                rows.append((effective, float(item.get("oprocentowanie", "").replace(",", "."))))
    return rows


def fetch_reference_rate(client: HttpClient) -> pd.DataFrame:
    """Full history of the NBP reference rate: one row per change, with its effective date."""
    rows = _reference_rows(client.get_text(RATES_ARCHIVE_URL)) + _reference_rows(
        client.get_text(RATES_CURRENT_URL)
    )
    df = pd.DataFrame(
        {
            "effective_date": to_date_ns([d for d, _ in rows]),
            "reference_rate_pct": pd.Series([r for _, r in rows], dtype="float64"),
        }
    )
    return df.drop_duplicates("effective_date").sort_values("effective_date").reset_index(drop=True)
