import importlib.util
from pathlib import Path

import pandas as pd

spec = importlib.util.spec_from_file_location(
    "refresh_guard", Path(__file__).resolve().parents[1] / "scripts" / "refresh_guard.py"
)
assert spec and spec.loader
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def _write(d: Path, fund_rows: int, dq_errors: int) -> Path:
    d.mkdir()
    pd.DataFrame({"x": range(fund_rows)}).to_parquet(d / "fundamentals.parquet")
    meta = {"dq_errors": [dq_errors], "data_refreshed_through": [pd.Timestamp("2026-12-18")]}
    pd.DataFrame(meta).to_parquet(d / "meta_refresh.parquet")
    return d


def test_guard_passes_equal_or_richer_data(tmp_path: Path) -> None:
    today = pd.Timestamp("2026-12-21")
    assert guard.problems(_write(tmp_path / "a", 5, 1), _write(tmp_path / "b", 6, 0), today) == []


def test_guard_blocks_lost_rows_and_new_errors(tmp_path: Path) -> None:
    late = pd.Timestamp("2027-01-31")
    found = guard.problems(_write(tmp_path / "a", 5, 0), _write(tmp_path / "b", 4, 2), late)
    assert len(found) == 3  # lost rows, new errors, stale prices
