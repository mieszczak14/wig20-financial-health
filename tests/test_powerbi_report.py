import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))  # build_report imports its sibling check_powerbi_model
spec = importlib.util.spec_from_file_location("build_report", ROOT / "scripts" / "build_report.py")
assert spec and spec.loader
build_report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_report)

REPORT = ROOT / "powerbi" / "WIG20.Report"


def test_report_on_disk_is_what_the_generator_writes(tmp_path: Path) -> None:
    # build() runs the generator's self-check (every field in the model, every Vega-Lite field projected)
    build_report.build(tmp_path)
    generated = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*.json"))
    on_disk = [REPORT / "definition", REPORT / "StaticResources" / "RegisteredResources"]
    assert generated == sorted(p.relative_to(REPORT) for d in on_disk for p in d.rglob("*.json"))
    for rel in generated:
        assert (tmp_path / rel).read_bytes() == (REPORT / rel).read_bytes(), (
            f"{rel} is stale: rerun build_report.py"
        )
