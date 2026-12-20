"""Stops the scheduled refresh from publishing data that lost rows, gained data-quality errors or went stale.

Usage: python scripts/refresh_guard.py <before_dir> <after_dir>   (exit 1 = keep the published data)
A cloud runner can fail to download a filing that the author's machine had, and `wig20 refresh` then
writes a valid but thinner table; this compares the new curated files with the committed ones.
"""

import sys
from pathlib import Path

import pandas as pd

MAX_PRICE_AGE_DAYS = 7  # a blocked price source would otherwise freeze beta and WACC without notice

GUARDED = ["fundamentals", "corporate_metrics", "financial_metrics", "wacc", "macro", "fx_daily"]


def problems(before: Path, after: Path, today: pd.Timestamp | None = None) -> list[str]:
    out = []
    for name in GUARDED:
        old, new = before / f"{name}.parquet", after / f"{name}.parquet"
        if old.exists() and (not new.exists() or len(pd.read_parquet(new)) < len(pd.read_parquet(old))):
            out.append(f"{name}: fewer rows than the published version")
    old_meta, new_meta = before / "meta_refresh.parquet", after / "meta_refresh.parquet"
    if old_meta.exists() and new_meta.exists():
        was, now = (int(pd.read_parquet(p)["dq_errors"].iloc[0]) for p in (old_meta, new_meta))
        if now > was:
            out.append(f"data_quality: {now} errors, published version has {was}")
    if new_meta.exists():
        through = pd.Timestamp(pd.read_parquet(new_meta)["data_refreshed_through"].iloc[0])
        if (today or pd.Timestamp.today()).normalize() - through > pd.Timedelta(days=MAX_PRICE_AGE_DAYS):
            out.append(f"prices end on {through:%Y-%m-%d}: the price source failed and the cache was reused")
    return out


if __name__ == "__main__":
    found = problems(Path(sys.argv[1]), Path(sys.argv[2]))
    for line in found:
        print(f"refresh_guard: {line}", file=sys.stderr)
    sys.exit(1 if found else 0)
