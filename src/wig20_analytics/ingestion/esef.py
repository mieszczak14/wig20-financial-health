"""ESEF (inline XBRL) report packages: numeric facts, extension anchoring and extension labels."""

import hashlib
import io
import logging
import re
import xml.etree.ElementTree as ET
import zipfile
from decimal import Decimal
from pathlib import Path, PurePosixPath
from typing import IO, Any, NamedTuple
from urllib.parse import urlparse

import pandas as pd

from wig20_analytics.config import RAW_DIR
from wig20_analytics.ingestion._dates import to_date_ns
from wig20_analytics.ingestion.http import HttpClient

logger = logging.getLogger(__name__)

FACT_COLUMNS = [
    "concept",
    "prefix",
    "local_name",
    "value",
    "unit",
    "decimals",
    "period_type",
    "period_start",
    "period_end",
    "has_dimensions",
    "context_id",
]
_IX = "{http://www.xbrl.org/2013/inlineXBRL}"
_XBRLI = "{http://www.xbrl.org/2003/instance}"
_XBRLDI = "{http://xbrl.org/2006/xbrldi}"
_LINK = "{http://www.xbrl.org/2003/linkbase}"
_XLINK = "{http://www.w3.org/1999/xlink}"
_XSD = "{http://www.w3.org/2001/XMLSchema}"
_XSI_NIL = "{http://www.w3.org/2001/XMLSchema-instance}nil"
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
_WIDER_NARROWER = "http://www.esma.europa.eu/xbrl/esef/arcrole/wider-narrower"
_STANDARD_LABEL = "http://www.xbrl.org/2003/role/label"
_REPORT_SUFFIXES = (".xhtml", ".html", ".htm")


class _Context(NamedTuple):
    period_type: str
    start: str | None
    end: str | None
    has_dimensions: bool


def load_package(client: HttpClient, url: str) -> Path:
    """Download a report package (zip) or bare iXBRL document once; later calls reuse the file."""
    suffix = PurePosixPath(urlparse(url).path).suffix.lower() or ".zip"
    dest = RAW_DIR / "esef" / (hashlib.sha256(url.encode()).hexdigest() + suffix)
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(suffix + ".part")
        tmp.write_bytes(client.get_bytes(url, cache=False))
        tmp.replace(dest)
    return dest


# --- facts -----------------------------------------------------------------------------------


def _parse_number(text: str, fmt: str | None) -> Decimal | None:
    """Apply an ixt:/ixt4: transformation; None means 'no value' (nil-like content)."""
    name = fmt.split(":")[-1].replace("-", "").lower() if fmt else None
    if name == "fixedzero":
        return Decimal(0)
    if name == "nocontent":
        return None
    squeezed = re.sub(r"\s+", "", text)  # \s also covers NBSP and narrow NBSP thousands separators
    if name == "zerodash":
        return Decimal(0)
    if name == "numdotdecimal":
        squeezed = squeezed.replace(",", "")
    elif name == "numcommadecimal":
        squeezed = squeezed.replace(".", "").replace(",", ".")
    elif name == "numunitdecimal":
        # shortcut: reads '<whole> <unit word> <fraction digits>' (e.g. '5 euro 20')
        match = re.match(r"\s*(\d[\d.,\s]*?)\s*[^\d\s.,]+\s*(\d+)?", text)
        if match is None:
            raise ValueError(f"cannot parse num-unit-decimal value {text!r}")
        whole = re.sub(r"[\s.,]", "", match.group(1))
        squeezed = f"{whole}.{match.group(2) or 0}"
    elif name is not None:
        raise ValueError(f"unsupported iXBRL format {fmt!r}")
    return Decimal(squeezed) if squeezed else None


def _fact_value(el: ET.Element) -> float | None:
    if el.get(_XSI_NIL) == "true":
        return None
    number = _parse_number("".join(el.itertext()), el.get("format"))
    if number is None:
        return None
    number *= Decimal(10) ** int(el.get("scale", 0))
    return float(-number if el.get("sign") == "-" else number)


def _parse_context(el: ET.Element) -> _Context:
    period = el.find(f"{_XBRLI}period")
    assert period is not None  # mandatory child per XBRL 2.1
    instant = period.findtext(f"{_XBRLI}instant")
    start, end = period.findtext(f"{_XBRLI}startDate"), period.findtext(f"{_XBRLI}endDate")
    has_dims = any(e.tag in (f"{_XBRLDI}explicitMember", f"{_XBRLDI}typedMember") for e in el.iter())
    if instant:
        return _Context("instant", None, instant.strip()[:10], has_dims)
    if start and end:
        return _Context("duration", start.strip()[:10], end.strip()[:10], has_dims)
    return _Context("forever", None, None, has_dims)


def _parse_unit(el: ET.Element) -> str:
    measures = [(m.text or "").strip() for m in el.iter(f"{_XBRLI}measure")]
    return ("/" if el.find(f"{_XBRLI}divide") is not None else "*").join(measures)


def _read_document(source: str | IO[bytes]) -> list[dict[str, Any]]:
    contexts: dict[str, _Context] = {}
    units: dict[str, str] = {}
    raw: list[tuple[dict[str, str], float]] = []
    protected = 0  # open nonFraction/header elements: their subtree must stay intact until processed
    for event, el in ET.iterparse(source, events=("start", "end")):
        keep = el.tag in (f"{_IX}nonFraction", f"{_IX}header")
        if event == "start":
            protected += keep
            continue
        protected -= keep
        if el.tag == f"{_IX}nonFraction":
            value = _fact_value(el)
            if value is not None:
                raw.append((dict(el.attrib), value))  # copy: clear() below wipes the attributes
        elif el.tag == f"{_XBRLI}context":
            contexts[el.get("id", "")] = _parse_context(el)
        elif el.tag == f"{_XBRLI}unit":
            units[el.get("id", "")] = _parse_unit(el)
        if not protected:
            el.clear()  # keeps memory flat on 20+ MB documents
    rows = []
    for attrs, value in raw:
        concept = attrs.get("name", "")
        ctx = contexts[attrs.get("contextRef", "")]
        decimals = attrs.get("decimals", "")
        prefix, _, local = concept.rpartition(":")
        rows.append(
            {
                "concept": concept,
                "prefix": prefix,
                "local_name": local,
                "value": value,
                "unit": units.get(attrs.get("unitRef", ""), attrs.get("unitRef", "")),
                "decimals": int(decimals) if re.fullmatch(r"-?\d+", decimals) else None,
                "period_type": ctx.period_type,
                "period_start": ctx.start,
                "period_end": ctx.end,
                "has_dimensions": ctx.has_dimensions,
                "context_id": attrs.get("contextRef", ""),
            }
        )
    return rows


def extract_facts(path: Path) -> pd.DataFrame:
    """Numeric inline-XBRL facts of a package (all documents in `reports/`) or a bare xhtml.

    Values are fully scaled and signed; `decimals` is <NA> for INF. Nil facts are dropped.
    Duplicate facts (same concept, context, unit) collapse to the first; if they disagree
    beyond the less precise `decimals` a warning is logged.
    """
    rows: list[dict[str, Any]] = []
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            rows = _zip_rows(zf, path.name)
    else:
        rows = _read_document(str(path))
    df = pd.DataFrame(rows, columns=FACT_COLUMNS)
    df["period_start"] = to_date_ns(df["period_start"])
    df["period_end"] = to_date_ns(df["period_end"])
    df = df.astype({"value": "float64", "decimals": "Int64", "has_dimensions": "bool"})
    return _drop_duplicates(df)


def _zip_rows(zf: zipfile.ZipFile, label: str) -> list[dict[str, Any]]:
    """Facts from reports/*.xhtml. Issuers often wrap the ESEF package in further zips (Allegro: three
    levels), so descend into every nested zip and require exactly one of them to hold a package."""
    names = [
        n
        for n in zf.namelist()
        # some packages were zipped with "\" separators, which zipfile normalizes on Windows only
        if n.lower().endswith(_REPORT_SUFFIXES)
        and "reports" in PurePosixPath(n.replace("\\", "/")).parts[:-1]
    ]
    if names:
        rows: list[dict[str, Any]] = []
        for name in names:
            with zf.open(name) as fh:
                rows += _read_document(fh)
        return rows
    found: list[list[dict[str, Any]]] = []
    for name in (n for n in zf.namelist() if n.lower().endswith((".zip", ".xbri"))):
        with zipfile.ZipFile(io.BytesIO(zf.read(name))) as nested:
            try:
                found.append(_zip_rows(nested, f"{label}/{name}"))
            except ValueError:
                continue
    if len(found) == 1:
        return found[0]
    raise ValueError(f"{label}: {'several' if found else 'no'} iXBRL packages under reports/")


def _drop_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    key = ["concept", "context_id", "unit", "period_start", "period_end"]
    group = df.groupby(key, dropna=False)
    # tolerance: half a unit of the least precise `decimals` in the group (exact when all are INF)
    tolerance = 0.5 * 10.0 ** (-group["decimals"].transform("min").astype("float64").fillna(float("inf")))
    bad = df[(df["value"] - group["value"].transform("first")).abs() > tolerance]
    for _, fact in bad.iterrows():
        logger.warning(
            "conflicting duplicate fact %s in %s: %s", fact["concept"], fact["context_id"], fact["value"]
        )
    return df.drop_duplicates(key).reset_index(drop=True)


# --- extension taxonomy: anchors and labels ------------------------------------------------------


def _extension_ids(zf: zipfile.ZipFile) -> dict[str, str]:
    """Element id -> element name for every schema in the package (id is '<prefix>_<name>')."""
    ids: dict[str, str] = {}
    for name in zf.namelist():
        if name.lower().endswith(".xsd"):
            for el in ET.fromstring(zf.read(name)).iter(f"{_XSD}element"):
                if el.get("id") and el.get("name"):
                    ids[el.get("id", "")] = el.get("name", "")
    return ids


def _qname(href: str, ids: dict[str, str]) -> str:
    """'ext.xsd#pkn_FooBar' -> 'pkn:FooBar'; the prefix is exact for extension elements (known names)."""
    fragment = href.rsplit("#", 1)[-1]
    name = ids.get(fragment)
    if name is not None:
        return f"{fragment[: -len(name) - 1]}:{name}"
    prefix, _, local = fragment.partition("_")  # external taxonomies: prefixes such as ifrs-full have no '_'
    return f"{prefix}:{local}"


def _linkbases(zf: zipfile.ZipFile, kind: str) -> list[ET.Element]:
    pattern = re.compile(rf"[_-]{kind}(?:[_-][\w-]+)?\.xml$", re.IGNORECASE)
    return [ET.fromstring(zf.read(n)) for n in zf.namelist() if pattern.search(n)]


def _locators(link: ET.Element) -> dict[str, str]:
    return {
        loc.get(f"{_XLINK}label", ""): loc.get(f"{_XLINK}href", "") for loc in link.findall(f"{_LINK}loc")
    }


def extract_anchors(path: Path) -> pd.DataFrame:
    """ESEF anchoring: [extension_concept, anchor_concept] from the `*_def.xml` wider-narrower arcs."""
    rows: list[tuple[str, str]] = []
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            ids = _extension_ids(zf)
            for root in _linkbases(zf, "def"):
                for link in root.iter(f"{_LINK}definitionLink"):
                    locs = _locators(link)
                    for arc in link.findall(f"{_LINK}definitionArc"):
                        if arc.get(f"{_XLINK}arcrole") == _WIDER_NARROWER:
                            wider = locs[arc.get(f"{_XLINK}from", "")]
                            narrower = locs[arc.get(f"{_XLINK}to", "")]
                            rows.append((_qname(narrower, ids), _qname(wider, ids)))
    df = pd.DataFrame(rows, columns=["extension_concept", "anchor_concept"], dtype="str")
    return df.drop_duplicates().reset_index(drop=True)


def extract_labels(path: Path) -> pd.DataFrame:
    """Standard-role labels of extension concepts: [concept, lang, label]."""
    rows: list[tuple[str, str, str]] = []
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            ids = _extension_ids(zf)
            for root in _linkbases(zf, "lab"):
                for link in root.iter(f"{_LINK}labelLink"):
                    locs = _locators(link)
                    texts: dict[str, list[tuple[str, str]]] = {}
                    for lab in link.findall(f"{_LINK}label"):
                        if lab.get(f"{_XLINK}role") == _STANDARD_LABEL:
                            texts.setdefault(lab.get(f"{_XLINK}label", ""), []).append(
                                (lab.get(_XML_LANG, ""), (lab.text or "").strip())
                            )
                    for arc in link.findall(f"{_LINK}labelArc"):
                        href = locs.get(arc.get(f"{_XLINK}from", ""), "")
                        if href.rsplit("#", 1)[-1] in ids:  # extension concepts only
                            rows += [
                                (_qname(href, ids), lang, text)
                                for lang, text in texts.get(arc.get(f"{_XLINK}to", ""), [])
                            ]
    df = pd.DataFrame(rows, columns=["concept", "lang", "label"], dtype="str")
    return df.drop_duplicates().reset_index(drop=True)
