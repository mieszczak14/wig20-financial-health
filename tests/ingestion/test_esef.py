import logging
import zipfile
from pathlib import Path

import httpx
import pandas as pd
import pytest

from wig20_analytics.ingestion import esef

from .helpers import FIXTURES, client_for


@pytest.fixture
def package(tmp_path: Path) -> Path:
    """Synthetic ESEF package: two copies of the report plus the extension taxonomy."""
    path = tmp_path / "package.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.write(FIXTURES / "esef" / "report.xhtml", "pkg/reports/report.xhtml")
        zf.write(FIXTURES / "esef" / "report.xhtml", "pkg/reports/copy.xhtml")
        zf.write(FIXTURES / "esef" / "ext.xsd", "pkg/ext/ext.xsd")
        zf.write(FIXTURES / "esef" / "ext_def.xml", "pkg/ext/ext_def.xml")
        zf.write(FIXTURES / "esef" / "ext_lab-en.xml", "pkg/ext/ext_lab-en.xml")
    return path


def _fact(df: pd.DataFrame, concept: str, context_id: str) -> pd.Series:
    rows = df[(df["concept"] == concept) & (df["context_id"] == context_id)]
    assert len(rows) == 1, f"{concept}/{context_id}: {len(rows)} rows"
    return rows.iloc[0]


def test_facts_scale_sign_formats_and_periods(package: Path, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        df = esef.extract_facts(package)
    assert list(df.columns) == esef.FACT_COLUMNS
    assert df["period_start"].dtype == df["period_end"].dtype == "datetime64[ns]"

    assets = _fact(df, "ifrs-full:Assets", "c-inst-2024")
    assert assets["value"] == 1_234_000  # scale=3, dot-decimal thousands separator
    assert (assets["prefix"], assets["local_name"], assets["unit"]) == ("ifrs-full", "Assets", "iso4217:PLN")
    assert (assets["decimals"], assets["period_type"], assets["has_dimensions"]) == (-3, "instant", False)
    assert pd.isna(assets["period_start"]) and assets["period_end"] == pd.Timestamp("2024-12-31")
    assert _fact(df, "ifrs-full:Assets", "c-inst-2023")["value"] == 1_000_500  # NBSP + decimal comma

    loss = _fact(df, "ifrs-full:ProfitLoss", "c-dur-2024")
    assert loss["value"] == -250_000  # sign="-"
    assert (loss["period_type"], loss["period_start"], loss["period_end"]) == (
        "duration",
        pd.Timestamp("2024-01-01"),
        pd.Timestamp("2024-12-31"),
    )
    assert _fact(df, "ifrs-full:Revenue", "c-dur-2024")["value"] == 0  # fixed-zero
    assert _fact(df, "ifrs-full:CostOfSales", "c-dur-2024")["value"] == 0  # zerodash
    assert _fact(df, "ifrs-full:CashAndCashEquivalents", "c-inst-2024")["value"] == 2500.75
    eps = _fact(df, "ifrs-full:BasicEarningsLossPerShare", "c-dur-2024")
    assert (eps["value"], eps["unit"]) == (0.15, "iso4217:PLN/xbrli:shares")
    assert _fact(df, "ext:UnitDecimal", "c-inst-2024")["value"] == 5.2  # num-unit-decimal
    assert _fact(df, "ext:CustomMetric", "c-inst-2024")["unit"] == "xbrli:pure"
    assert pd.isna(_fact(df, "ext:Exact", "c-inst-2024")["decimals"])  # INF has no integer representation


def test_nil_nocontent_and_non_numeric_facts_are_dropped(package: Path) -> None:
    concepts = set(esef.extract_facts(package)["concept"])
    assert not concepts & {
        "ifrs-full:Liabilities",
        "ifrs-full:Inventories",
        "ifrs-full:NameOfReportingEntity",
    }


def test_dimensional_contexts_are_flagged(package: Path) -> None:
    df = esef.extract_facts(package)
    assert _fact(df, "ifrs-full:Equity", "c-dim-2024")["has_dimensions"]  # explicitMember
    assert _fact(df, "ifrs-full:Equity", "c-typed-2024")["has_dimensions"]  # typedMember
    assert df.loc[df["context_id"] == "c-inst-2024", "has_dimensions"].eq(False).all()


def test_nested_non_fraction_facts(package: Path) -> None:
    df = esef.extract_facts(package)
    assert (
        _fact(df, "ifrs-full:OtherExpenseByNature", "c-dur-2024")["value"] == 42
    )  # text of the whole subtree
    assert _fact(df, "ext:Inner", "c-dur-2024")["value"] == 2


def test_duplicates_collapse_across_documents_and_conflicts_warn(
    package: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger=esef.logger.name):
        df = esef.extract_facts(package)
    key = ["concept", "context_id", "unit"]
    assert not df.duplicated(key).any()
    assert _fact(df, "ext:CustomMetric", "c-inst-2024")["value"] == 100  # first one wins
    conflicts = [r.getMessage() for r in caplog.records if "conflicting duplicate" in r.getMessage()]
    assert conflicts and all(
        "ext:CustomMetric" in m for m in conflicts
    )  # the consistent Assets duplicate is silent


def test_bare_xhtml_is_read_directly() -> None:
    df = esef.extract_facts(FIXTURES / "esef" / "report.xhtml")
    assert _fact(df, "ifrs-full:Assets", "c-inst-2024")["value"] == 1_234_000


def test_document_without_numeric_facts_gives_empty_typed_frame(tmp_path: Path) -> None:
    path = tmp_path / "text_only.xhtml"
    path.write_text('<html xmlns="http://www.w3.org/1999/xhtml"><body><p>No numbers.</p></body></html>')
    df = esef.extract_facts(path)
    assert df.empty
    assert list(df.columns) == esef.FACT_COLUMNS
    assert df["period_end"].dtype == "datetime64[ns]"


def test_zip_without_reports_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "empty.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("pkg/readme.txt", "no report here")
    with pytest.raises(ValueError, match="no iXBRL"):
        esef.extract_facts(path)


def test_unsupported_format_fails_loudly(tmp_path: Path) -> None:
    doc = (FIXTURES / "esef" / "report.xhtml").read_text(encoding="utf-8")
    path = tmp_path / "odd.xhtml"
    path.write_text(doc.replace("ixt4:fixed-zero", "ixt4:num-word-en"), encoding="utf-8")
    with pytest.raises(ValueError, match="unsupported iXBRL format"):
        esef.extract_facts(path)


def test_anchors_resolve_wider_narrower_arcs(package: Path) -> None:
    df = esef.extract_anchors(package)
    assert list(df.columns) == ["extension_concept", "anchor_concept"]
    # my_ext_Foo has an underscore in its prefix: resolved exactly through the schema, not by splitting
    assert sorted(df.itertuples(index=False, name=None)) == [
        ("ext:CustomMetric", "ifrs-full:Assets"),
        ("my_ext:Foo", "ifrs-full:Revenue"),
    ]


def test_labels_cover_extension_concepts_standard_role_only(package: Path) -> None:
    df = esef.extract_labels(package)
    assert list(df.columns) == ["concept", "lang", "label"]
    assert sorted(df.itertuples(index=False, name=None)) == [
        ("ext:CustomMetric", "en", "Custom metric"),
        ("my_ext:Foo", "en", "Foo item"),
    ]


def test_anchors_and_labels_are_empty_for_bare_xhtml() -> None:
    path = FIXTURES / "esef" / "report.xhtml"
    assert esef.extract_anchors(path).empty
    assert esef.extract_labels(path).empty
    assert list(esef.extract_anchors(path).columns) == ["extension_concept", "anchor_concept"]


def test_load_package_downloads_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(esef, "RAW_DIR", tmp_path / "raw")
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, content=b"PK-fake")

    client = client_for(tmp_path, handler)
    url = "https://filings.example.invalid/x/report-pl.zip"
    path = esef.load_package(client, url)
    assert path.parent == tmp_path / "raw" / "esef" and path.suffix == ".zip"
    assert path.read_bytes() == b"PK-fake"
    assert esef.load_package(client, url) == path
    assert calls == 1
    assert esef.load_package(client, "https://filings.example.invalid/x/report.xhtml").suffix == ".xhtml"


def test_package_wrapped_in_outer_zip_is_unwrapped(package: Path, tmp_path: Path) -> None:
    outer = tmp_path / "wrapper.zip"
    with zipfile.ZipFile(outer, "w") as zf:
        zf.write(package, "issuer-2025-12-31-pl.zip")
        zf.writestr("readme.txt", "cover note")
    assert esef.extract_facts(outer).equals(esef.extract_facts(package))


def test_package_two_levels_deep_beside_a_non_package_zip(package: Path, tmp_path: Path) -> None:
    middle = tmp_path / "middle.zip"
    with zipfile.ZipFile(middle, "w") as zf:
        zf.write(package, "group/issuer-2025-12-31.zip")
        zf.writestr("group/annual_report.xhtml", "<html/>")
    noise = tmp_path / "noise.zip"
    with zipfile.ZipFile(noise, "w") as zf:
        zf.writestr("doc/report.xhtml", "<html/>")  # not under reports/
    outer = tmp_path / "outer.zip"
    with zipfile.ZipFile(outer, "w") as zf:
        zf.write(middle, "a/middle.zip")
        zf.write(noise, "a/noise.zip")
    assert esef.extract_facts(outer).equals(esef.extract_facts(package))


def test_backslash_separators_in_zip_are_read(tmp_path: Path) -> None:
    # some 2020 packages store "pkg\reports\x.xhtml"; zipfile normalizes it on Windows only (fails in CI)
    path = tmp_path / "backslash.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.write(FIXTURES / "esef" / "report.xhtml", "pkg/reports/report.xhtml")
    path.write_bytes(path.read_bytes().replace(b"pkg/reports/report.xhtml", rb"pkg\reports\report.xhtml"))
    df = esef.extract_facts(path)
    assert _fact(df, "ifrs-full:Assets", "c-inst-2024")["value"] == 1_234_000
