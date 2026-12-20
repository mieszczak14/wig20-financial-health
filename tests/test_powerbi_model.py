import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
script = ROOT / "scripts" / "check_powerbi_model.py"
spec = importlib.util.spec_from_file_location("check_powerbi_model", script)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

DEF = "WIG20.SemanticModel/definition"
CURATED = ROOT / "data" / "curated"


def test_project_is_consistent() -> None:
    # Parquet comparison runs only where a refresh has produced the files (CI has none)
    assert checker.check(curated=CURATED if CURATED.exists() else None) == []


@pytest.mark.parametrize(
    ("file", "old", "new", "finding"),
    [
        (f"{DEF}/tables/_Measures.tmdl", "CorporateMetrics[ebitda_margin]", "CorporateMetrics[nope]", "nope"),
        (f"{DEF}/tables/_Measures.tmdl", "[Selected Variant Key]", "[Missing Measure]", "Missing Measure"),
        (f"{DEF}/tables/_Measures.tmdl", "SUM(CorporateMetrics[fcf])", "SUM(CorporateMetrics[fcf]", "unbal"),
        (f"{DEF}/relationships.tmdl", "toColumn: Years.fiscal_year", "toColumn: Years.yr", "does not exist"),
        (f"{DEF}/relationships.tmdl", "toColumn: Date.Date", "toColumn: Companies.name", "types"),
        (f"{DEF}/tables/Companies.tmdl", '{"track", type text}', '{"trackx", type text}', "differ"),
        ("WIG20.Report/definition/pages/pages.json", '"pg01Overview"', '"pg01Overview",', "invalid JSON"),
    ],
)
def test_checker_catches_breakage(tmp_path: Path, file: str, old: str, new: str, finding: str) -> None:
    copy = tmp_path / "powerbi"
    shutil.copytree(ROOT / "powerbi", copy)
    target = copy / file
    text = target.read_text(encoding="utf-8")
    assert old in text
    target.write_text(text.replace(old, new, 1), encoding="utf-8")
    assert any(finding in e for e in checker.check(powerbi=copy, curated=None))


def test_checker_catches_unknown_visual_field(tmp_path: Path) -> None:
    copy = tmp_path / "powerbi"
    shutil.copytree(ROOT / "powerbi", copy)
    target = next(
        f for f in copy.rglob("visual.json") if '"Property": "ROE WIG20 Median"' in f.read_text("utf-8")
    )
    target.write_text(
        target.read_text("utf-8").replace('"Property": "ROE WIG20 Median"', '"Property": "Nope"'), "utf-8"
    )
    assert any(
        "Nope" in e and "does not exist in the model" in e for e in checker.check(powerbi=copy, curated=None)
    )
