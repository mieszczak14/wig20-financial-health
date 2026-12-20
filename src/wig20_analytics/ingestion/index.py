"""WIG20 index portfolio (constituents and weights) from GPW Benchmark."""

import re
import time
from html.parser import HTMLParser

import pandas as pd

from wig20_analytics.ingestion._dates import to_date_ns
from wig20_analytics.ingestion.http import HttpClient

URL = "https://gpwbenchmark.pl/ajaxindex.php"
COLUMNS = ["snapshot_date", "instrument", "isin", "shares_in_index", "package_pln", "weight_pct"]
_DATE_RE = re.compile(r"(\d{2})-(\d{2})-(\d{4})")


class _PortfolioParser(HTMLParser):
    """Collects the text before the `tab03` table (snapshot date) and the table cells row by row."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pre_table: list[str] = []
        self.rows: list[list[str]] = []
        self._seen_table = False
        self._in_table = False
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table" and "tab03" in (dict(attrs).get("class") or "").split():
            self._seen_table = self._in_table = True
        elif self._in_table and tag == "tr":
            self.rows.append([])
        elif self._in_table and tag in ("td", "th"):
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None:
            self.rows[-1].append("".join(self._cell).strip())
            self._cell = None
        elif tag == "table":
            self._in_table = False

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)
        elif not self._seen_table:
            self.pre_table.append(data)


def _number(text: str) -> float:
    """'73<nbsp>965<nbsp>046<nbsp>260' / '13,478' -> float."""
    return float(re.sub(r"\s", "", text).replace(",", "."))


def fetch_wig20_portfolio(client: HttpClient) -> pd.DataFrame:
    params: dict[str, str | int] = {
        "action": "GPWIndexes",
        "start": "ajaxPortfolio",
        "format": "html",
        "lang": "PL",
        "isin": "PL9999999987",
        "cmng_id": 1010,
        "time": int(time.time() * 1000),
    }
    parser = _PortfolioParser()
    parser.feed(client.get_text(URL, params=params))
    date_match = _DATE_RE.search(" ".join(parser.pre_table))
    if date_match is None or not parser.rows:
        raise ValueError("GPW portfolio: snapshot date or table not found")
    header, body = parser.rows[0], [r for r in parser.rows[1:] if r]
    col = {name: header.index(name) for name in ("Instrument", "Kod ISIN", "Pakiet", "Pakiet (PLN)")}
    col["weight"] = next(i for i, h in enumerate(header) if "portfelu" in h.lower())
    day, month, year = date_match.groups()
    df = pd.DataFrame(
        {
            "snapshot_date": to_date_ns([f"{year}-{month}-{day}"] * len(body)),
            "instrument": [r[col["Instrument"]] for r in body],
            "isin": [r[col["Kod ISIN"]] for r in body],
            "shares_in_index": [int(_number(r[col["Pakiet"]])) for r in body],
            "package_pln": [_number(r[col["Pakiet (PLN)"]]) for r in body],
            "weight_pct": [_number(r[col["weight"]]) for r in body],
        },
        columns=COLUMNS,
    )
    if len(df) != 20 or abs(df["weight_pct"].sum() - 100) > 0.1:
        raise ValueError(
            f"GPW portfolio failed validation: {len(df)} rows, weights sum {df['weight_pct'].sum():.3f}"
        )
    return df
