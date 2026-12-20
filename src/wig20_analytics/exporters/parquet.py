"""Curated Parquet store read by Power BI and the Excel Master generator."""

import os
from pathlib import Path

import pandas as pd
import pandera.errors

from wig20_analytics.config import CURATED_DIR
from wig20_analytics.validation.schemas import SCHEMAS


def validate_all(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Validate every table (lazy: all failures reported at once). Raises pandera SchemaErrors."""
    unknown = set(tables) - set(SCHEMAS)
    if unknown:
        raise KeyError(f"no schema for tables: {sorted(unknown)}")
    valid, failed = {}, {}
    for name, df in tables.items():
        try:
            valid[name] = SCHEMAS[name].validate(df, lazy=True)
        except pandera.errors.SchemaErrors as exc:
            failed[name] = exc
    if failed:
        summary = {
            n: e.failure_cases[["column", "check"]].drop_duplicates().values.tolist()
            for n, e in failed.items()
        }
        raise next(iter(failed.values())) from ValueError(f"tables failing their contracts: {summary}")
    return valid


def write_tables(tables: dict[str, pd.DataFrame], out_dir: Path = CURATED_DIR) -> dict[str, int]:
    """Validate first, then replace each file atomically, so Power BI never reads a half-written set."""
    valid = validate_all(tables)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, df in valid.items():
        tmp = out_dir / f".{name}.parquet.tmp"
        df.to_parquet(tmp, index=False)
        os.replace(tmp, out_dir / f"{name}.parquet")
    return {name: len(df) for name, df in valid.items()}


def read_table(name: str, out_dir: Path = CURATED_DIR) -> pd.DataFrame | None:
    path = out_dir / f"{name}.parquet"
    return pd.read_parquet(path) if path.exists() else None
