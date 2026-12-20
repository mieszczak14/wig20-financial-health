"""Independent audit of the recalculated Excel Master against the engine's curated Parquet files.

Deliberately imports nothing from wig20_analytics: it reads the xlsx (cached values, data_only) and the
Parquet tables, compares every overlapping metric cell and exits non-zero on any mismatch, any Excel error
value, or a Checks sheet that does not read OVERALL = OK.

    uv run python scripts/audit_excel_master.py [xlsx] [curated_dir]
"""

import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
ERRORS = {
    "#REF!",
    "#DIV/0!",
    "#NAME?",
    "#VALUE!",
    "#N/A",
    "#NUM!",
    "#NULL!",
    "#SPILL!",
    "#CALC!",
    "#GETTING_DATA",
}
REL_TOL, ABS_TOL = 1e-6, 1e-9
# (Excel sheet, parquet table, key columns)
COMPARISONS = [
    ("Corp_Metrics", "corporate_metrics", ["ticker", "fiscal_year", "variant"]),
    ("Corp_Metrics", "wacc", ["ticker", "fiscal_year", "variant"]),
    ("Fin_Metrics", "financial_metrics", ["ticker", "fiscal_year"]),
]


def read_sheet(wb: Any, name: str) -> tuple[pd.DataFrame, list[str]]:
    """Header row 1 -> DataFrame (empty string and None become NaN); also returns the error cells found."""
    rows = list(wb[name].iter_rows(values_only=True))
    header = [h for h in rows[0] if h is not None]
    errors = [
        f"{name}!R{r}C{c}={v}" for r, row in enumerate(rows, 1) for c, v in enumerate(row, 1) if v in ERRORS
    ]
    df = pd.DataFrame([row[: len(header)] for row in rows[1:]], columns=header)
    return df.replace("", float("nan")), errors


def same(a: object, b: object) -> bool:
    if pd.isna(a) or pd.isna(b):
        return bool(pd.isna(a) and pd.isna(b))
    if isinstance(a, str) or isinstance(b, str):
        return str(a) == str(b)
    x, y = float(a), float(b)  # type: ignore[arg-type]  # numeric cells once strings are handled
    return math.isclose(x, y, rel_tol=REL_TOL, abs_tol=ABS_TOL)


def compare(sheet: pd.DataFrame, ref: pd.DataFrame, keys: list[str]) -> tuple[int, Counter[str], list[str]]:
    """Cells compared, mismatches per column, and a few readable examples."""
    x, r = sheet.set_index(keys), ref.set_index(keys)
    bad: Counter[str] = Counter()
    examples: list[str] = []
    if x.index.duplicated().any() or set(x.index) != set(r.index):
        diff = set(x.index) ^ set(r.index)
        bad["<row keys>"] = max(len(diff), 1)
        examples.append(f"row keys differ, e.g. {sorted(map(str, diff))[:3]}")
        return 0, bad, examples
    x = x.loc[r.index]
    cells = 0
    for col in r.columns:
        if col not in x.columns:
            bad[col] += len(r)
            examples.append(f"{col}: column missing in the sheet")
            continue
        for key, want in r[col].items():
            cells += 1
            got = x.at[key, col]
            if not same(got, want):
                bad[col] += 1
                if bad[col] <= 2:
                    examples.append(f"{col} {key}: excel={got!r} engine={want!r}")
    return cells, bad, examples


def main(xlsx: Path, curated: Path) -> int:
    wb = load_workbook(xlsx, data_only=True, read_only=True)
    failures = 0
    all_errors: list[str] = []
    frames: dict[str, pd.DataFrame] = {}
    for name in wb.sheetnames:
        frames[name], errs = read_sheet(wb, name)
        all_errors += errs
    # the About/Control/Market blocks are not tables; only error values matter there
    for sheet, table, keys in COMPARISONS:
        ref = pd.read_parquet(curated / f"{table}.parquet")
        cells, bad, examples = compare(frames[sheet], ref, keys)
        print(f"{sheet:<13} vs {table:<18} cells compared: {cells:>6}  mismatches: {sum(bad.values())}")
        for col, n in sorted(bad.items()):
            print(f"    {col}: {n}")
        for line in examples[:12]:
            print("      e.g.", line)
        failures += sum(bad.values())

    for sheet, table in (("Fundamentals", "fundamentals"), ("Companies", "companies")):
        n_ref = len(pd.read_parquet(curated / f"{table}.parquet"))
        ok = len(frames[sheet]) == n_ref
        print(f"{sheet:<13} rows {len(frames[sheet])} vs {table} {n_ref}: {'OK' if ok else 'MISMATCH'}")
        failures += 0 if ok else 1

    print(f"Excel error values: {len(all_errors)}")
    for e in all_errors[:10]:
        print("   ", e)
    failures += len(all_errors)

    checks = frames["Checks"]
    overall = [row for row in wb["Checks"].iter_rows(values_only=True) if row and row[0] == "OVERALL"]
    status = overall[0][1] if overall else None
    print(f"Checks OVERALL: {status}")
    if status != "OK":
        failures += 1
        print(checks.to_string(index=False, max_colwidth=60))

    print("AUDIT", "PASSED" if failures == 0 else f"FAILED ({failures} problems)")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "excel" / "WIG20_Excel_Master.xlsx"
    curated_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "data" / "curated"
    sys.exit(main(path, curated_dir))
