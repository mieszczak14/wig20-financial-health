"""Date helper shared by the ingestion modules."""

from typing import Any

import pandas as pd


def to_date_ns(values: Any) -> pd.Series:
    """Parse to midnight-normalized, tz-naive datetime64[ns] (pandas 3 would otherwise infer s/us)."""
    return pd.to_datetime(pd.Series(values)).dt.normalize().astype("datetime64[ns]")
