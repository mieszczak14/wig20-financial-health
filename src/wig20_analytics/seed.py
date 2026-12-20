"""Readers for the hand-curated seed CSVs in data/seed (every number carries its source)."""

from pathlib import Path

import pandas as pd

from wig20_analytics.config import SEED_DIR

FUNDAMENTAL_COLUMNS = [
    "ticker",
    "fiscal_year",
    "period_end",
    "item",
    "value",
    "unit",
    "currency",
    "source_url",
    "source_doc",
    "page",
    "note",
]


def _read(name: str, seed_dir: Path) -> pd.DataFrame:
    return pd.read_csv(seed_dir / name, dtype={"lei": "string", "page": "string", "note": "string"})


def companies(seed_dir: Path = SEED_DIR) -> pd.DataFrame:
    df = _read("companies.csv", seed_dir)
    df["listed_since"] = pd.to_datetime(df["listed_since"])
    return df


def canonical_items(seed_dir: Path = SEED_DIR) -> pd.DataFrame:
    return _read("canonical_items.csv", seed_dir).fillna({"concepts": ""})


def esef_sources(seed_dir: Path = SEED_DIR) -> pd.DataFrame:
    """All esef_sources*.csv registries; one working package per ticker and fiscal year."""
    df = pd.concat([pd.read_csv(p) for p in sorted(seed_dir.glob("esef_sources*.csv"))], ignore_index=True)
    df["period_end"] = pd.to_datetime(df["period_end"])
    status = df["http_status"].astype(str).str.extract(r"^(\d{3})", expand=False)
    df = df[
        df["url"].notna() & status.isin(["200", "206"]) & ~df["http_status"].astype(str).str.contains("html")
    ]
    return df.drop_duplicates(["ticker", "fiscal_year"], keep="first").reset_index(drop=True)


def concept_overrides(seed_dir: Path = SEED_DIR) -> pd.DataFrame:
    path = seed_dir / "concept_overrides.csv"
    if not path.exists():
        return pd.DataFrame(columns=["ticker", "item", "concepts", "note"])
    return pd.read_csv(path)


def fundamentals(seed_dir: Path = SEED_DIR) -> pd.DataFrame:
    """All fundamentals_seed*.csv files stacked; value scaled to millions of the report currency."""
    frames = [
        pd.read_csv(p, dtype={"page": "string", "note": "string"})
        for p in sorted(seed_dir.glob("fundamentals_seed*.csv"))
    ]
    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame(columns=[*FUNDAMENTAL_COLUMNS, "value_m"])
    df = pd.concat(frames, ignore_index=True)
    missing = set(FUNDAMENTAL_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"seed fundamentals missing columns: {sorted(missing)}")
    df["period_end"] = pd.to_datetime(df["period_end"])
    df["value_m"] = pd.to_numeric(df["value"]) * pd.to_numeric(df["unit"]) / 1e6
    dup = df.duplicated(["ticker", "fiscal_year", "item"], keep=False)
    if dup.any():
        raise ValueError(f"duplicate seed rows: {df.loc[dup, ['ticker', 'fiscal_year', 'item']].values[:5]}")
    return df


def regulatory(seed_dir: Path = SEED_DIR) -> pd.DataFrame:
    return _read("financials_regulatory.csv", seed_dir)


def quarterly(seed_dir: Path = SEED_DIR) -> pd.DataFrame:
    df = _read("quarterly_seed.csv", seed_dir)
    df["period_end"] = pd.to_datetime(df["period_end"])
    df["value_m"] = pd.to_numeric(df["value"]) * pd.to_numeric(df["unit"]) / 1e6
    return df


def assumptions(seed_dir: Path = SEED_DIR) -> dict[str, float]:
    df = _read("assumptions.csv", seed_dir)
    return {str(k): float(v) for k, v in zip(df["key"], df["value"], strict=True)}


def erp_history(seed_dir: Path = SEED_DIR) -> pd.DataFrame:
    path = seed_dir / "erp_history.csv"
    if not path.exists():
        return pd.DataFrame(columns=["year", "total_erp"])
    return pd.read_csv(path)
