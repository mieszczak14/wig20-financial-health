from pathlib import Path

import pandas as pd
import pandera.errors
import pytest

from wig20_analytics import seed
from wig20_analytics.exporters.parquet import read_table, write_tables


def test_seed_companies_pass_contract_and_write(tmp_path: Path) -> None:
    counts = write_tables({"companies": seed.companies()}, tmp_path)
    assert counts == {"companies": 20}
    back = read_table("companies", tmp_path)
    assert back is not None and len(back) == 20


def test_invalid_table_blocks_every_write(tmp_path: Path) -> None:
    meta = pd.DataFrame(
        {
            "refreshed_at": [pd.Timestamp("2026-12-19")],
            "data_refreshed_through": [pd.Timestamp("2026-12-18")],
            "label": ["wrong label"],
            "package_version": ["0.1.0"],
        }
    )
    with pytest.raises(pandera.errors.SchemaErrors):
        write_tables({"companies": seed.companies(), "meta_refresh": meta}, tmp_path)
    assert not list(tmp_path.glob("*.parquet"))  # nothing written, not even the valid table
