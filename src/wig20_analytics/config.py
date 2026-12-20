"""Paths and constants shared by all layers."""

import os
from pathlib import Path

from wig20_analytics import __version__

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("WIG20_DATA_DIR", REPO_ROOT / "data"))
SEED_DIR = DATA_DIR / "seed"
RAW_DIR = DATA_DIR / "raw"  # HTTP cache and downloaded ESEF packages (git-ignored)
CURATED_DIR = DATA_DIR / "curated"  # validated Parquet read by Power BI (published, except price tables)

# Generic client id: no personal data in outgoing requests.
USER_AGENT = f"Mozilla/5.0 (compatible; wig20-analytics/{__version__})"

HISTORY_START_YEAR = 2016
