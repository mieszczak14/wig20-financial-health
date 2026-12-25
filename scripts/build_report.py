"""Generates the PBIR report of powerbi/WIG20.Report (pages, visuals, report.json, theme, images). Stdlib.

    uv run python scripts/build_report.py
    uv run --with jsonschema python scripts/build_report.py --validate

Close Power BI Desktop first: it rewrites the report folder on save. Each run rewrites definition/pages/.
Hero photos come from powerbi/assets/ (scripts/make_heroes.py; credits in powerbi/assets_src/LICENSE.md).
"""

import json
import re
import shutil
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from check_powerbi_model import field_refs, load_tables

ROOT = Path(__file__).resolve().parents[1]
POWERBI = ROOT / "powerbi"
REPORT = POWERBI / "WIG20.Report"
ASSETS = POWERBI / "assets"
SCHEMAS = POWERBI / ".schemas"
FABRIC = "https://developer.microsoft.com/json-schemas/fabric/"
RAW = "https://raw.githubusercontent.com/microsoft/json-schemas/main/fabric/"
DEF = "item/report/definition/"
VERSIONS = {"report": "3.5.0", "page": "2.2.0", "visualContainer": "2.16.0", "pagesMetadata": "1.1.0"}
DENEB = "deneb7E15AEF80B9E4D4F8E12924291ECE89A"
VEGA_LITE = "https://vega.github.io/schema/vega-lite/v5.json"

INDIGO, ORANGE, GREEN, GREY, INK, LINE, MUTED = (
    "#4F46E5",
    "#EB6834",
    "#1BAF7A",
    "#6B7280",
    "#1F2937",
    "#E5E7EB",
    "#9CA3AF",
)
INDIGO_L, INDIGO_XL, ORANGE_L, SLATE, PAPER, RED = (
    "#A5B4FC",
    "#EEF2FF",
    "#FBD5C5",
    "#CBD5E1",
    "#F8FAFC",
    "#DC2626",
)
PALETTE = [INDIGO, ORANGE, GREEN, "#0EA5E9", "#A855F7", "#F59E0B", GREY, "#EC4899"]
SEMIBOLD, REGULAR = "Segoe UI Semibold", "Segoe UI"
DEFAULT_YEAR = 2025  # last full fiscal year in data/curated/meta_refresh.parquet
PRICE_YEAR = DEFAULT_YEAR + 1  # current calendar year of prices (rebased YTD chart)
DEFAULT_COMPANY = {"corporate": "ORLEN S.A.", "financial": "PKO Bank Polski S.A.", "all": "ORLEN S.A."}
NEWER_THAN_PUBLISHED = (
    "linguisticSchemaSyncVersion",
)  # written by Desktop (report 3.5.0), absent in published 3.3.0
WINDOW_MS = 94_672_800_000  # three years of history, counted back from the last price in the data
FIVE_YEARS_MS = 157_788_000_000
W, X0, CW = 1280, 24, 1232  # page width, left margin, content width
HERO_H, GAP = 230, 16
HEROES = ["cover", "overview", "corporates", "returns", "financials", "market"]

# Labels shared by many visuals; page wording lives in the page functions below.
T = {
    "variant": "Variant",
    "year": "Fiscal year",
    "company": "Company",
    "series.company": "Company",
    "series.median": "WIG20 median",
    "col.ticker": "Ticker",
    "col.name": "Company",
    "col.subtrack": "Subtrack",
    "col.fiscal_year": "Fiscal year",
    "col.ROIC Spread Bar SVG": "Spread bar",
    "col.DuPont Tax Burden": "Tax burden",
    "col.DuPont Interest Burden": "Interest burden",
    "col.DuPont EBIT Margin": "EBIT margin",
    "col.DuPont Asset Turnover": "Asset turnover",
    "col.DuPont Equity Multiplier": "Equity multiplier",
    "col.DuPont ROE": "ROE",
    "col.EBITDA Margin": "EBITDA margin",
    "col.Net Debt to EBITDA": "ND / EBITDA",
    "col.Current Ratio": "Current ratio",
    "col.Interest Cover": "Interest cover",
    "col.FCF Conversion": "FCF conversion",
    "col.Altman Z2": "Altman Z''",
    "col.Altman Zone": "Altman zone",
    "col.Index Weight": "Weight",
    "col.Last Close": "Close",
    "col.YTD Return": "YTD",
    "col.1Y Return": "1Y",
    "col.Last Price Date": "Date",
}

SLICER_W = {"variant": 300, "year": 150, "company": 320}
SLICER_H = 76  # title + dropdown or tiles without clipping (52 cut the box off)
CONFIG = {
    "font": REGULAR,
    "view": {"stroke": None},
    "axis": {
        "labelFontSize": 10,
        "titleFontSize": 10,
        "labelColor": INK,
        "titleColor": GREY,
        "gridColor": LINE,
        "domainColor": MUTED,
        "tickColor": MUTED,
        "titleFontWeight": "normal",
    },
    "legend": {
        "orient": "top",
        "labelFontSize": 10,
        "titleFontSize": 10,
        "labelColor": INK,
        "symbolSize": 60,
    },
    "header": {"labelFontSize": 11, "labelFontWeight": "bold", "labelColor": INK, "title": None},
}

Json = dict[str, Any]
Field = tuple[str, str, str]  # (Column | Measure, table, name)
Box = tuple[float, float, float, float]  # x, y, width, height
MODEL = load_tables(POWERBI)


def M(name: str) -> Field:
    return ("Measure", "_Measures", name)


def C(table: str, name: str) -> Field:
    return ("Column", table, name)


def lit(v: str | bool | float) -> Json:
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, str):
        s = "'" + v.replace("'", "''") + "'"
    else:
        s = f"{v}D"
    return {"expr": {"Literal": {"Value": s}}}


def color(hex_: str) -> Json:
    return {"solid": {"color": lit(hex_)}}


def fld(f: Field, source: str | None = None) -> Json:
    ref = {"Source": source} if source else {"Entity": f[1]}
    return {f[0]: {"Expression": {"SourceRef": ref}, "Property": f[2]}}


def proj(f: Field, labels: bool) -> Json:
    p: Json = {"field": fld(f), "queryRef": f"{f[1]}.{f[2]}", "nativeQueryRef": f[2]}
    if labels and f"col.{f[2]}" in T:
        p["displayName"] = T[f"col.{f[2]}"]
    return p


def _where(f: Field, condition: Json) -> Json:
    return {
        "Version": 2,
        "From": [{"Name": "c", "Entity": f[1], "Type": 0}],
        "Where": [{"Condition": condition}],
    }


def one_of(f: Field, *values: str | int) -> Json:
    """Filter body: field is one of values (strings quoted, ints as int64 literals)."""
    vs = [f"{v}L" if isinstance(v, int) else "'" + v.replace("'", "''") + "'" for v in values]
    cond = {"In": {"Expressions": [fld(f, "c")], "Values": [[{"Literal": {"Value": v}}] for v in vs]}}
    return _where(f, cond)


def not_blank(f: Field) -> Json:
    cmp = {"ComparisonKind": 0, "Left": fld(f, "c"), "Right": {"Literal": {"Value": "null"}}}
    return {
        "type": "Advanced",
        "field": fld(f),
        "filter": _where(f, {"Not": {"Expression": {"Comparison": cmp}}}),
    }


def in_filter(f: Field, *values: str | int) -> Json:
    return {"type": "Categorical", "field": fld(f), "filter": one_of(f, *values)}


def para(text: str, size: str, font: str, hex_: str) -> Json:
    style = {"fontFamily": font, "fontSize": size, "color": hex_}
    return {"textRuns": [{"value": text, "textStyle": style}]}


SMALL_TITLE = {"fontSize": lit(9), "fontColor": color(GREY)}
TILE_TITLE = {"fontSize": lit(10), "fontColor": color(GREY), "fontFamily": lit(SEMIBOLD)}
NO_BOX = {k: [{"properties": {"show": lit(False)}}] for k in ("background", "border", "dropShadow")} | {
    "padding": [{"properties": {s: lit(0) for s in ("top", "bottom", "left", "right")}}]
}


class Page:
    def __init__(self, name: str, display: str) -> None:
        self.name, self.display = name, display
        self.visuals: list[tuple[str, Json]] = []
        self.interactions: list[Json] = []
        self.tables: list[str] = []

    def add(
        self,
        slug: str,
        vtype: str,
        box: Box,
        roles: dict[str, list[Field]] | None = None,
        objects: Json | None = None,
        title: str | None = None,
        title_style: Json | None = None,
        container: Json | None = None,
        filters: list[Json] | None = None,
        sort: Field | None = None,
    ) -> str:
        n = len(self.visuals)
        name = f"v{n + 1:03d}{slug}"
        assert len(name) <= 50, name
        x, y, w, h = box
        visual: Json = {"visualType": vtype}
        if roles:
            query: Json = {
                "queryState": {
                    r: {"projections": [proj(f, vtype == "tableEx") for f in fs]} for r, fs in roles.items()
                }
            }
            if sort:
                query["sortDefinition"] = {"sort": [{"field": fld(sort), "direction": "Ascending"}]}
            visual["query"] = query
        if objects:
            visual["objects"] = objects
        cont: Json = dict(container or {})
        if title:
            title_props = {"show": lit(True), "text": lit(title), **(title_style or {})}
            cont |= {
                "title": [{"properties": title_props}],
                "general": [{"properties": {"altText": lit(title)}}],
            }
        if cont:
            visual["visualContainerObjects"] = cont
        visual["drillFilterOtherVisuals"] = True
        doc: Json = {
            "$schema": f"{FABRIC}{DEF}visualContainer/{VERSIONS['visualContainer']}/schema.json",
            "name": name,
            "position": {"x": x, "y": y, "z": n, "height": h, "width": w, "tabOrder": n},
            "visual": visual,
        }
        if filters:
            seed = f"{self.name}/{name}"
            doc["filterConfig"] = {
                "filters": [
                    {
                        "name": uuid.uuid5(uuid.NAMESPACE_URL, f"{seed}/{i}").hex[:20],
                        **f,
                        "howCreated": "User",
                    }
                    for i, f in enumerate(filters)
                ]
            }
        for kind, table, column in field_refs(doc):  # self-check: every field exists in the TMDL model
            assert column in MODEL[table][kind.lower()], (
                f"{name}: {kind} {table}[{column}] is not in the model"
            )
        self.visuals.append((name, doc))
        return name

    def no_filter(self, source: str, *targets: str) -> None:
        self.interactions += [{"source": source, "target": t, "type": "NoFilter"} for t in targets]

    def height(self) -> int:
        bottom = max(v["position"]["y"] + v["position"]["height"] for _, v in self.visuals)
        return int(bottom) + 40

    def write(self, pages: Path) -> None:
        # a click on a table row only highlights the row: the cards and charts keep following the slicers
        others = [n for n, _ in self.visuals]
        for t in self.tables:
            self.no_filter(t, *(o for o in others if o != t))
        doc: Json = {
            "$schema": f"{FABRIC}{DEF}page/{VERSIONS['page']}/schema.json",
            "name": self.name,
            "displayName": self.display,
            "displayOption": "FitToWidth",
            "width": W,
            "height": self.height(),
        }
        if self.interactions:
            doc["visualInteractions"] = self.interactions
        dump(pages / self.name / "page.json", doc)
        for name, visual in self.visuals:
            dump(pages / self.name / "visuals" / name / "visual.json", visual)


def dump(path: Path, doc: Json) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def cols(n: int, x: float = X0, width: float = CW, gap: float = 12) -> list[tuple[float, float]]:
    w = round((width - gap * (n - 1)) / n, 2)
    return [(round(x + i * (w + gap), 2), w) for i in range(n)]


def split(*weights: float, gap: float = 12) -> list[tuple[float, float]]:
    """Columns of the content width in proportion to weights."""
    free = CW - gap * (len(weights) - 1)
    out, x = [], float(X0)
    for wt in weights:
        w = round(free * wt / sum(weights), 2)
        out.append((round(x, 2), w))
        x += w + gap
    return out


# ---- building blocks ------------------------------------------------------------------------------


def _text(paragraphs: list[Json]) -> Json:
    return {"general": [{"properties": {"paragraphs": paragraphs}}]}


def _card(size: int, hex_: str, font: str = SEMIBOLD) -> Json:
    return {
        "labels": [{"properties": {"fontSize": lit(size), "color": color(hex_), "fontFamily": lit(font)}}],
        "categoryLabels": [{"properties": {"show": lit(False)}}],
    }


def image(p: Page, slug: str, box: Box, file: str) -> str:
    assert file in {f"hero_{h}.jpg" for h in HEROES}, file
    img = {
        "expr": {
            "ResourcePackageItem": {"PackageName": "RegisteredResources", "PackageType": 1, "ItemName": file}
        }
    }
    objects = {
        "general": [{"properties": {"imageUrl": img}}],
        "imageScaling": [{"properties": {"imageScalingType": lit("Fill")}}],
    }
    return p.add(slug, "image", box, objects=objects, container=NO_BOX)


def hero(p: Page, key: str, eyebrow: str, title: str, subtitle: str) -> float:
    """Full-width photo banner with the page title on its dark left side; returns the next free y."""
    image(p, "Hero", (0, 0, W, HERO_H), f"hero_{key}.jpg")
    text = [
        para(eyebrow.upper(), "9pt", SEMIBOLD, INDIGO_L),
        para(title, "26pt", SEMIBOLD, "#FFFFFF"),
        para(subtitle, "11pt", REGULAR, "#E0E7FF"),
    ]
    p.add("HeroText", "textbox", (40, 58, 760, 140), objects=_text(text), container=NO_BOX)
    p.add(
        "Refreshed",
        "card",
        (996, 22, 260, 28),
        {"Values": [M("Data Refreshed Label")]},
        _card(10, "#E0E7FF", REGULAR),
        container=NO_BOX,
    )
    return HERO_H + GAP


def section(p: Page, y: float, eyebrow: str, title: str, text: str) -> float:
    paras = [
        para(eyebrow.upper(), "8pt", SEMIBOLD, INDIGO),
        para(title, "15pt", SEMIBOLD, INK),
    ] + ([para(text, "10pt", REGULAR, GREY)] if text else [])
    h = 78 if text else 54
    p.add("Section", "textbox", (X0, y, CW, h), objects=_text(paras), container=NO_BOX)
    return y + h + 6


def slicers(p: Page, y: float, *, variant: bool, years: bool, company: str | None) -> dict[str, str]:
    """Slicer row; company is the track the Company slicer lists (corporate, financial, all) or None."""

    x = float(X0)

    def one(key: str, field: Field, value: str | int, dropdown: bool, extra: list[Json]) -> str:
        nonlocal x
        box = (x, y, SLICER_W[key.lower()], SLICER_H)
        x += box[2] + 12
        general: Json = {"filter": {"filter": one_of(field, value)}}
        if not dropdown:
            general["orientation"] = lit(1)  # horizontal tiles
            general["responsive"] = lit(False)  # keep both tiles visible, no scroll arrow
        objects = {
            "data": [{"properties": {"mode": lit("Dropdown" if dropdown else "Basic")}}],
            "selection": [
                {
                    "properties": {
                        "singleSelect": lit(True),
                        "strictSingleSelect": lit(True),
                        "selectAllCheckboxEnabled": lit(False),
                    }
                }
            ],
            "general": [{"properties": general}],
            "header": [{"properties": {"show": lit(False)}}],
        }
        return p.add(
            f"Slicer{key}",
            "slicer",
            box,
            {"Values": [field]},
            objects,
            T[key.lower()],
            SMALL_TITLE,
            filters=extra,
        )

    out = {}
    if variant:
        out["variant"] = one("Variant", C("Variant", "Variant"), "Reported", False, [])
    if years:  # DataQuality rows without a fiscal year would add a (Blank) item
        out["year"] = one(
            "Year", C("Years", "fiscal_year"), DEFAULT_YEAR, True, [not_blank(C("Years", "fiscal_year"))]
        )
    if company:
        track = [] if company == "all" else [in_filter(C("Companies", "track"), company)]
        out["company"] = one("Company", C("Companies", "name"), DEFAULT_COMPANY[company], True, track)
    return out


def table(
    p: Page,
    slug: str,
    box: Box,
    title: str,
    fields: list[Field],
    filters: list[Json] | None = None,
    sort: Field | None = None,
    objects: Json | None = None,
) -> str:
    # explicit widths so the columns fill the visual (auto-size left half of it empty); names get more room
    wide = {"name": 2.6, "Last Price Date": 1.5}
    weights = [wide.get(f[2], 1.0) for f in fields]
    unit = (box[2] - 64) / sum(weights)  # 64: padding plus the vertical scrollbar, so no horizontal one
    widths = [
        {"properties": {"value": lit(round(wt * unit, 1))}, "selector": {"metadata": f"{f[1]}.{f[2]}"}}
        for f, wt in zip(fields, weights, strict=True)
    ]
    objs = {
        "total": [{"properties": {"totals": lit(False)}}],
        "columnWidth": widths,
        "columnHeaders": [{"properties": {"wordWrap": lit(True)}}],
        **(objects or {}),
    }
    name = p.add(slug, "tableEx", box, {"Values": fields}, objs, title, filters=filters, sort=sort)
    p.tables.append(name)
    return name


def chart(
    p: Page,
    slug: str,
    box: Box,
    title: str | None,
    fields: list[Field],
    spec: Json,
    filters: list[Json] | None = None,
    *,
    bare: bool = False,
    title_style: Json | None = None,
    many_rows: bool = False,
) -> str:
    names = {f[2] for f in fields}
    text = json.dumps(spec, separators=(",", ":"), ensure_ascii=False)
    _check_spec(json.loads(text), names)
    props = {
        "provider": lit("vegaLite"),
        "renderMode": lit("canvas"),  # canvas draws thousands of marks much faster than SVG DOM nodes
        "enableTooltips": lit(True),
        "jsonSpec": lit(text),
        "jsonConfig": lit(json.dumps(CONFIG, separators=(",", ":"))),
    }
    objects: Json = {"vega": [{"properties": props}], "developer": [{"properties": {"locale": lit("en-US")}}]}
    if many_rows:  # daily prices exceed Deneb's default row limit
        objects["dataLimit"] = [{"properties": {"override": lit(True)}}]
    return p.add(
        slug,
        DENEB,
        box,
        {"dataset": fields},
        objects,
        title,
        title_style,
        container=NO_BOX if bare else None,
        filters=filters,
    )


def native(
    p: Page,
    slug: str,
    vtype: str,
    box: Box,
    title: str,
    roles: dict[str, list[Field]],
    objects: Json,
    **kw: Any,
) -> str:
    return p.add(slug, vtype, box, roles, objects, title, **kw)


def _check_spec(spec: Json, projected: set[str]) -> None:
    """Every field a Vega-Lite spec reads is projected by the visual or produced by one of its transforms."""
    used: set[str] = set()
    made: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if "values" in node.get("data", {}):  # inline data brings its own fields
                for row in node["data"]["values"]:
                    made.update(row)
            for key, value in node.items():
                if key == "field" and isinstance(value, str):
                    used.add(value)
                elif key in ("fold", "fields", "groupby") and isinstance(value, list):
                    used.update(v for v in value if isinstance(v, str))
                elif key == "as":
                    made.update(value if isinstance(value, list) else [value])
                elif key in ("calculate", "filter", "test") and isinstance(value, str):
                    used.update(re.findall(r"datum\['([^']+)'\]", value))
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(spec)
    missing = used - made - projected
    assert not missing, f"Vega-Lite spec reads fields that are not projected: {sorted(missing)}"


# ---- formats --------------------------------------------------------------------------------------

D3 = {"pct": ".1%", "x": ".2f", "ratio": ".2f", "num": ",.0f", "pln": ",.2f", "int": ",d", "pp": ".1%"}
SUFFIX = {"x": "x", "pln": " PLN"}
AXIS = {"pct": ".0%", "x": ".1f", "ratio": ".1f", "num": ",.0f", "pln": ",.0f", "int": ",d", "pp": ".0%"}


def vfmt(expr: str, kind: str) -> str:
    """Vega expression that formats expr as text."""
    if kind == "text":
        return f"'' + {expr}"
    if kind == "datetime":
        return f"timeFormat(toDate({expr}), '%Y-%m-%d %H:%M')"
    out = f"format({expr}, '{D3[kind]}')"
    return out + (f" + '{SUFFIX[kind]}'" if kind in SUFFIX else "")


def tip(field: str, title: str | None = None, fmt: str | None = None, typ: str = "quantitative") -> Json:
    d: Json = {"field": field, "type": typ, "title": title or field}
    if fmt:
        d["format"] = fmt
    return d


def _base(**extra: Any) -> Json:
    return {"$schema": VEGA_LITE, "data": {"name": "dataset"}, **extra}


def _fit(**extra: Any) -> Json:
    return _base(width="container", height="container", **extra)


def _chain(key: str, mapping: dict[str, str], default: str) -> str:
    """Vega expression: datum[key] mapped through a dict of string literals."""
    parts = [f"datum['{key}'] === '{k}' ? {v}" for k, v in mapping.items()]
    return " : ".join([*parts, default])


YEAR_X = {"field": "fiscal_year", "type": "ordinal", "axis": {"title": None, "labelAngle": 0}}


# ---- Vega-Lite specs: tiles -----------------------------------------------------------------------


def spec_kpi(value: str, kind: str, median: str | None = None, better: str = "high", note: str = "") -> Json:
    """Big number for the selected context, with the gap to the WIG20 median (green when favourable)."""
    v = f"datum['{value}']"
    calc: list[Json] = [{"calculate": f"{v} == null ? 'n/a' : {vfmt(v, kind)}", "as": "vtxt"}]
    if median:
        m = f"datum['{median}']"
        d = f"({v} - {m})"
        gap = (
            f"format({d} * 100, '+.1f') + ' pp'"
            if kind in ("pct", "pp")
            else f"format({d}, '+.2f') + '{SUFFIX.get(kind, '')}'"
        )
        op = ">=" if better == "high" else "<="
        calc += [
            {
                "calculate": f"{v} == null || {m} == null ? '' : {gap} + ' vs median'",
                "as": "dtxt",
            },
            {
                "calculate": f"{v} == null || {m} == null ? '{GREY}' : {d} {op} 0 ? '{GREEN}' : '{ORANGE}'",
                "as": "tone",
            },
        ]
    else:
        calc += [{"calculate": f"'{note}'", "as": "dtxt"}, {"calculate": f"'{GREY}'", "as": "tone"}]
    big = {"type": "text", "align": "left", "baseline": "top", "fontSize": 26, "font": SEMIBOLD, "color": INK}
    small = {"type": "text", "align": "left", "baseline": "top", "fontSize": 10}
    return _fit(
        transform=calc,
        layer=[
            {"mark": big, "encoding": {"x": {"value": 2}, "y": {"value": 0}, "text": {"field": "vtxt"}}},
            {
                "mark": small,
                "encoding": {
                    "x": {"value": 2},
                    "y": {"value": 36},
                    "text": {"field": "dtxt"},
                    "color": {"field": "tone", "type": "nominal", "scale": None},
                },
            },
        ],
    )


def spec_spark(value: str, kind: str, median: str | None = None) -> Json:
    """Ten-year sparkline: gradient area and line for the value, dashed orange line for the median."""
    x = {
        "field": "fiscal_year",
        "type": "quantitative",
        "axis": None,
        "scale": {"zero": False, "nice": False},
    }
    y = {"field": value, "type": "quantitative", "axis": None, "scale": {"zero": False}}
    fill = {
        "x1": 1,
        "y1": 1,
        "x2": 1,
        "y2": 0,
        "gradient": "linear",
        "stops": [{"offset": 0, "color": "#FFFFFF"}, {"offset": 1, "color": INDIGO_L}],
    }
    tips = [tip("fiscal_year", "Fiscal year", "d"), tip(value, "Value", D3[kind])]
    layers: list[Json] = [
        {"mark": {"type": "area", "color": fill, "opacity": 0.7}, "encoding": {"x": x, "y": y}},
        {"mark": {"type": "line", "color": INDIGO, "strokeWidth": 1.8}, "encoding": {"x": x, "y": y}},
        {
            "transform": [
                {
                    "window": [{"op": "rank", "as": "r"}],
                    "sort": [{"field": "fiscal_year", "order": "descending"}],
                },
                {"filter": "datum.r == 1"},
            ],
            "mark": {"type": "point", "filled": True, "size": 34, "color": INDIGO},
            "encoding": {"x": x, "y": y},
        },
        {
            "mark": {"type": "point", "opacity": 0, "size": 120},
            "encoding": {
                "x": x,
                "y": y,
                "tooltip": tips + ([tip(median, "WIG20 median", D3[kind])] if median else []),
            },
        },
    ]
    if median:
        ym = {**y, "field": median}
        layers.insert(
            2,
            {
                "mark": {"type": "line", "color": ORANGE, "strokeDash": [3, 3], "strokeWidth": 1.2},
                "encoding": {"x": x, "y": ym},
            },
        )
    return _fit(transform=[{"filter": f"datum['{value}'] != null"}], layer=layers)


def spec_profile() -> Json:
    """Company name, profile line and an Altman zone badge."""
    zone_color = _chain(
        "Altman Zone", {"Safe": f"'{GREEN}'", "Grey": f"'{GREY}'", "Distress": f"'{RED}'"}, f"'{MUTED}'"
    )
    return _fit(
        transform=[
            {"calculate": zone_color, "as": "zc"},
            {
                "calculate": "datum['Altman Zone'] == null ? 'Altman zone n/a' : 'Altman Z\\'\\' zone: ' + datum['Altman Zone'] + (datum['Altman Z2'] == null ? '' : '  (' + format(datum['Altman Z2'], '.2f') + ')')",
                "as": "ztxt",
            },
        ],
        layer=[
            {
                "mark": {
                    "type": "text",
                    "align": "left",
                    "baseline": "top",
                    "fontSize": 22,
                    "font": SEMIBOLD,
                    "color": INK,
                },
                "encoding": {"x": {"value": 4}, "y": {"value": 4}, "text": {"field": "Selected Company"}},
            },
            {
                "mark": {"type": "text", "align": "left", "baseline": "top", "fontSize": 11, "color": GREY},
                "encoding": {"x": {"value": 4}, "y": {"value": 38}, "text": {"field": "Company Profile"}},
            },
            {
                "mark": {
                    "type": "text",
                    "align": "right",
                    "baseline": "top",
                    "fontSize": 13,
                    "font": SEMIBOLD,
                },
                "encoding": {
                    "x": {"value": {"expr": "width - 6"}},
                    "y": {"value": 10},
                    "text": {"field": "ztxt"},
                    "color": {"field": "zc", "type": "nominal", "scale": None},
                },
            },
        ],
    )


# ---- Vega-Lite specs: charts ----------------------------------------------------------------------


def spec_scatter(
    x: str,
    y: str,
    kx: str,
    ky: str,
    x_title: str,
    y_title: str,
    xm: str | None = None,
    ym: str | None = None,
    size: str | None = None,
    diagonal: bool = False,
) -> Json:
    """Labelled scatter with optional median cross-hairs, bubble size and a y = x diagonal."""
    ax = {"axis": {"title": x_title, "format": AXIS[kx]}, "scale": {"zero": False}}
    ay = {"axis": {"title": y_title, "format": AXIS[ky]}, "scale": {"zero": False}}
    pos = {"x": {"field": x, "type": "quantitative", **ax}, "y": {"field": y, "type": "quantitative", **ay}}
    rule = {"type": "rule", "color": ORANGE, "strokeDash": [4, 3], "strokeWidth": 1.5}
    layers: list[Json] = []
    if xm:
        layers.append(
            {"mark": rule, "encoding": {"x": {"field": xm, "aggregate": "max", "type": "quantitative", **ax}}}
        )
    if ym:
        layers.append(
            {"mark": rule, "encoding": {"y": {"field": ym, "aggregate": "max", "type": "quantitative", **ay}}}
        )
    if diagonal:
        layers.append(
            {
                "transform": [
                    {
                        "aggregate": [
                            {"op": "min", "field": x, "as": "lo"},
                            {"op": "max", "field": x, "as": "hi"},
                        ]
                    },
                ],
                "mark": {"type": "rule", "color": MUTED, "strokeDash": [6, 4]},
                "encoding": {
                    "x": {"field": "lo", "type": "quantitative", **ax},
                    "y": {"field": "lo", "type": "quantitative", **ay},
                    "x2": {"field": "hi"},
                    "y2": {"field": "hi"},
                },
            }
        )
    point: Json = {
        **pos,
        "color": {
            "condition": {
                "test": f"datum['{y}'] >= {('datum[' + repr(x) + ']') if diagonal else '-1e9'}",
                "value": INDIGO,
            },
            "value": ORANGE,
        },
        "tooltip": [
            tip("ticker", "Company", typ="nominal"),
            tip(x, x_title, D3[kx]),
            tip(y, y_title, D3[ky]),
        ],
    }
    if size:
        point["size"] = {"field": size, "type": "quantitative", "legend": None, "scale": {"range": [60, 900]}}
        point["tooltip"].append(tip(size, size, ",.0f"))
    layers += [
        {
            "mark": {"type": "circle", "opacity": 0.8, "size": 110, "stroke": "#FFFFFF", "strokeWidth": 1},
            "encoding": point,
        },
        {
            "mark": {"type": "text", "align": "left", "dx": 8, "dy": -8, "fontSize": 10, "color": INK},
            "encoding": {**pos, "text": {"field": "ticker", "type": "nominal"}},
        },
    ]
    return _fit(transform=[{"filter": f"datum['{x}'] != null && datum['{y}'] != null"}], layer=layers)


def spec_bars(
    measure: str, x_title: str, kind: str = "pct", rule: float | None = None, highlight: bool = False
) -> Json:
    """Horizontal bars per company, sorted descending, indigo from zero up and orange below, value labels."""
    v = f"datum['{measure}']"
    enc_y = {
        "field": "ticker",
        "type": "nominal",
        "sort": "-x",
        "axis": {"title": None, "ticks": False, "domain": False, "labelPadding": 6},
    }
    enc_x = {"field": measure, "type": "quantitative", "axis": {"title": x_title, "format": AXIS[kind]}}
    layers: list[Json] = [
        {
            "mark": {"type": "bar", "cornerRadiusEnd": 4, "height": {"band": 0.62}},
            "encoding": {
                "y": enc_y,
                "x": enc_x,
                "color": {
                    "condition": {
                        "test": f"{v} >= {rule if (rule is not None and highlight) else 0}",
                        "value": INDIGO,
                    },
                    "value": ORANGE,
                },
                "tooltip": [tip("ticker", "Company", typ="nominal"), tip(measure, fmt=D3[kind])],
            },
        },
        {
            "transform": [{"calculate": vfmt(v, kind), "as": "lbl"}],
            "mark": {"type": "text", "align": "left", "dx": 4, "fontSize": 9, "color": GREY},
            "encoding": {"y": enc_y, "x": enc_x, "text": {"field": "lbl"}},
        },
        {"mark": {"type": "rule", "color": MUTED}, "encoding": {"x": {"datum": 0, "type": "quantitative"}}},
    ]
    if rule is not None:
        layers.append(
            {
                "mark": {"type": "rule", "color": ORANGE, "strokeDash": [4, 3]},
                "encoding": {"x": {"datum": rule, "type": "quantitative"}},
            }
        )
    return _fit(transform=[{"filter": f"{v} != null"}], layer=layers)


def _lines(
    names: list[str],
    colors: list[str],
    dashed: list[bool],
    field: str,
    y_title: str | None,
    tips: list[Json],
    kind: str = "pct",
) -> Json:
    """Line with points over fiscal years, one series per value of `field`; dashed series are medians."""
    legend = {"title": None}
    scale = {"domain": names}
    return {
        "mark": {
            "type": "line",
            "strokeWidth": 2.2,
            "point": {"filled": True, "size": 50},
            "interpolate": "monotone",
        },
        "encoding": {
            "x": YEAR_X,
            "y": {"field": "value", "type": "quantitative", "axis": {"title": y_title, "format": AXIS[kind]}},
            "color": {
                "field": field,
                "type": "nominal",
                "scale": {**scale, "range": colors},
                "legend": legend,
            },
            "strokeDash": {
                "field": field,
                "type": "nominal",
                "scale": {**scale, "range": [[4, 3] if d else [1, 0] for d in dashed]},
                "legend": legend,
            },
            "tooltip": [
                tip("fiscal_year", "Fiscal year", typ="ordinal"),
                *tips,
                tip("value", "Value", D3[kind]),
            ],
        },
    }


def spec_trend(
    series: list[tuple[str, str, bool]],
    y_title: str | None,
    labels: list[str] | None = None,
    kind: str = "pct",
    rule: float | None = None,
) -> Json:
    """series: (measure, colour, dashed); one y axis; labels rename the measures in the legend."""
    names = [s[0] for s in series]
    transform: list[Json] = [{"fold": names, "as": ["series", "value"]}, {"filter": "datum.value != null"}]
    if labels:
        expr = " : ".join(f"datum.series === '{n}' ? '{lb}'" for n, lb in zip(names, labels, strict=True))
        transform.append({"calculate": f"{expr} : datum.series", "as": "series"})
    lines = _lines(
        labels or names,
        [s[1] for s in series],
        [s[2] for s in series],
        "series",
        y_title,
        [tip("series", "Series", typ="nominal")],
        kind,
    )
    if rule is None:
        return _fit(transform=transform, **lines)
    ref = {
        "mark": {"type": "rule", "color": RED, "strokeDash": [2, 3], "opacity": 0.7},
        "encoding": {"y": {"datum": rule, "type": "quantitative"}},
    }
    return _fit(transform=transform, layer=[ref, lines])


def spec_multiples(pairs: list[tuple[str, str]], width: int = 330, kind: str = "pct") -> Json:
    """Small multiples: a panel per metric, company (solid) vs WIG20 median (dashed)."""
    keys = [k for pair in pairs for k in pair]
    co, med = T["series.company"], T["series.median"]
    lines = _lines(
        [co, med],
        [INDIGO, ORANGE],
        [False, True],
        "series",
        None,
        [tip("metric", "Metric", typ="nominal"), tip("series", "Series", typ="nominal")],
        kind,
    )
    return _base(
        transform=[
            {"fold": keys, "as": ["key", "value"]},
            {"filter": "datum.value != null"},
            {"calculate": f"indexof(datum.key, ' WIG20 Median') > 0 ? '{med}' : '{co}'", "as": "series"},
            {"calculate": "replace(datum.key, ' WIG20 Median', '')", "as": "metric"},
        ],
        facet={
            "column": {
                "field": "metric",
                "type": "nominal",
                "sort": [p[0] for p in pairs],
                "header": {"title": None},
            }
        },
        spec={"width": width, "height": 150, **lines},  # facets cannot size to the container
        resolve={"scale": {"y": "independent"}},
    )


def spec_heatmap(
    measure: str, kind: str, lo: float, hi: float, diverging: bool = True, y: str = "ticker"
) -> Json:
    """Company x fiscal year grid coloured by the measure (orange below zero, indigo above); blank cells are gaps."""
    v = f"datum['{measure}']"
    scale = (
        {"domain": [lo, 0, hi], "range": [ORANGE, PAPER, INDIGO], "clamp": True}
        if diverging
        else {"domain": [lo, hi], "range": [INDIGO_XL, INDIGO], "clamp": True}
    )
    dark = f"abs({v}) > {0.55 * hi}" if diverging else f"{v} > {lo + 0.6 * (hi - lo)}"
    enc = {
        "x": {
            "field": "fiscal_year",
            "type": "ordinal",
            "axis": {"title": None, "orient": "top", "labelAngle": 0, "domain": False, "ticks": False},
        },
        "y": {
            "field": y,
            "type": "nominal",
            "axis": {"title": None, "domain": False, "ticks": False, "labelPadding": 6},
        },
    }
    return _fit(
        transform=[{"filter": f"{v} != null"}, {"calculate": vfmt(v, kind), "as": "lbl"}],
        encoding=enc,
        layer=[
            {
                "mark": {"type": "rect", "cornerRadius": 4, "stroke": "#FFFFFF", "strokeWidth": 2},
                "encoding": {
                    "color": {"field": measure, "type": "quantitative", "scale": scale, "legend": None},
                    "tooltip": [
                        tip(y, "Company", typ="nominal"),
                        tip("fiscal_year", "Fiscal year", typ="ordinal"),
                        tip(measure, fmt=D3[kind]),
                    ],
                },
            },
            {
                "mark": {"type": "text", "fontSize": 9},
                "encoding": {
                    "text": {"field": "lbl"},
                    "color": {"condition": {"test": dark, "value": "#FFFFFF"}, "value": INK},
                },
            },
        ],
    )


def spec_scorecard(metrics: list[tuple[str, str, str, str]]) -> Json:
    """Peer scorecard: rows are companies, columns metrics; colour is the percentile rank within the metric
    (indigo = best of the peer group, orange = worst; lower is better for leverage)."""
    names = [m[0] for m in metrics]
    # labels go into a Vega string literal: escape quotes (Altman Z'' broke the whole spec)
    label = _chain("key", {m[0]: "'" + m[1].replace("'", "\\'") + "'" for m in metrics}, "datum.key")
    fmt = " : ".join(f"datum.key === '{m[0]}' ? {vfmt('datum.value', m[2])}" for m in metrics) + " : ''"
    low = " || ".join(f"datum.key === '{m[0]}'" for m in metrics if m[3] == "low") or "false"
    return _fit(
        transform=[
            {"fold": names, "as": ["key", "value"]},
            {"filter": "datum.value != null"},
            {
                "window": [{"op": "percent_rank", "as": "pr"}],
                "groupby": ["key"],
                "sort": [{"field": "value", "order": "ascending"}],
            },
            {"calculate": f"({low}) ? 1 - datum.pr : datum.pr", "as": "score"},
            {"calculate": label, "as": "metric"},
            {"calculate": fmt, "as": "lbl"},
        ],
        encoding={
            "x": {
                "field": "metric",
                "type": "nominal",
                "sort": [m[1] for m in metrics],
                "axis": {
                    "title": None,
                    "orient": "top",
                    "labelAngle": 0,
                    "labelLimit": 120,
                    "domain": False,
                    "ticks": False,
                },
            },
            "y": {
                "field": "ticker",
                "type": "nominal",
                "axis": {"title": None, "domain": False, "ticks": False, "labelPadding": 6},
            },
        },
        layer=[
            {
                "mark": {"type": "rect", "cornerRadius": 4, "stroke": "#FFFFFF", "strokeWidth": 2},
                "encoding": {
                    "color": {
                        "field": "score",
                        "type": "quantitative",
                        "scale": {"domain": [0, 0.5, 1], "range": [ORANGE_L, PAPER, INDIGO]},
                        "legend": None,
                    },
                    "tooltip": [
                        tip("ticker", "Company", typ="nominal"),
                        tip("metric", "Metric", typ="nominal"),
                        tip("lbl", "Value", typ="nominal"),
                        tip("score", "Percentile in peer group", ".0%"),
                    ],
                },
            },
            {
                "mark": {"type": "text", "fontSize": 9.5},
                "encoding": {
                    "text": {"field": "lbl"},
                    "color": {"condition": {"test": "datum.score > 0.8", "value": "#FFFFFF"}, "value": INK},
                },
            },
        ],
    )


def spec_grouped(
    measures: list[str],
    labels: list[str],
    colors: list[str],
    y_title: str,
    kind: str = "num",
    stacked: bool = False,
) -> Json:
    """Bars per fiscal year, one bar per measure side by side (or stacked)."""
    expr = (
        " : ".join(f"datum.key === '{m}' ? '{lb}'" for m, lb in zip(measures, labels, strict=True))
        + " : datum.key"
    )
    enc: Json = {
        "x": YEAR_X,
        "y": {
            "field": "value",
            "type": "quantitative",
            "axis": {"title": y_title, "format": AXIS[kind]},
            **({"stack": "zero"} if stacked else {}),
        },
        "color": {
            "field": "series",
            "type": "nominal",
            "scale": {"domain": labels, "range": colors},
            "legend": {"title": None},
        },
        "tooltip": [
            tip("fiscal_year", "Fiscal year", typ="ordinal"),
            tip("series", "Series", typ="nominal"),
            tip("value", "PLN m", D3[kind]),
        ],
    }
    if not stacked:
        enc["xOffset"] = {"field": "series", "type": "nominal", "sort": labels}
    return _fit(
        transform=[
            {"fold": measures, "as": ["key", "value"]},
            {"filter": "datum.value != null"},
            {"calculate": expr, "as": "series"},
        ],
        layer=[
            {"mark": {"type": "bar", "cornerRadiusTopLeft": 3, "cornerRadiusTopRight": 3}, "encoding": enc},
            {
                "mark": {"type": "rule", "color": MUTED},
                "encoding": {"y": {"datum": 0, "type": "quantitative"}},
            },
        ],
    )


def spec_bar_median(measure: str, median: str, kind: str, y_title: str) -> Json:
    """Company bars over fiscal years with the WIG20 median as a dashed step line."""
    y = {"type": "quantitative", "axis": {"title": y_title, "format": AXIS[kind]}}
    return _fit(
        layer=[
            {
                "transform": [{"filter": f"datum['{measure}'] != null"}],
                "mark": {
                    "type": "bar",
                    "cornerRadiusTopLeft": 3,
                    "cornerRadiusTopRight": 3,
                    "width": {"band": 0.6},
                },
                "encoding": {
                    "x": YEAR_X,
                    "y": {"field": measure, **y},
                    "color": {
                        "condition": {"test": f"datum['{measure}'] <= datum['{median}']", "value": INDIGO},
                        "value": ORANGE,
                    },
                    "tooltip": [
                        tip("fiscal_year", "Fiscal year", typ="ordinal"),
                        tip(measure, fmt=D3[kind]),
                        tip(median, "WIG20 median", D3[kind]),
                    ],
                },
            },
            {
                "transform": [{"filter": f"datum['{median}'] != null"}],
                "mark": {
                    "type": "line",
                    "color": ORANGE,
                    "strokeDash": [4, 3],
                    "point": {"filled": True, "size": 30, "color": ORANGE},
                },
                "encoding": {"x": YEAR_X, "y": {"field": median, **y}},
            },
        ]
    )


def spec_altman() -> Json:
    """Altman Z'' over fiscal years on top of the distress (below 1.1), grey and safe (above 2.6) bands."""
    z = "Altman Z2"

    def band(lo: str, hi: str, fill: str, name: str) -> Json:
        return {
            "transform": [
                {
                    "aggregate": [
                        {"op": "min", "field": z, "as": "zmin"},
                        {"op": "max", "field": z, "as": "zmax"},
                    ]
                },
                {"calculate": lo, "as": "lo"},
                {"calculate": hi, "as": "hi"},
                {"calculate": f"'{name}'", "as": "zone"},
            ],
            "layer": [
                {
                    "mark": {"type": "rect", "color": fill, "opacity": 0.55},
                    "encoding": {"y": {"field": "lo", "type": "quantitative"}, "y2": {"field": "hi"}},
                },
                {
                    "mark": {
                        "type": "text",
                        "align": "right",
                        "baseline": "top",
                        "dx": -6,
                        "dy": 4,
                        "fontSize": 9,
                        "color": GREY,
                    },
                    "encoding": {
                        "x": {"value": {"expr": "width"}},
                        "y": {"field": "hi", "type": "quantitative"},
                        "text": {"field": "zone"},
                    },
                },
            ],
        }

    y = {"field": z, "type": "quantitative", "axis": {"title": "Altman Z''", "format": ".1f"}}
    return _fit(
        transform=[{"filter": f"datum['{z}'] != null"}],
        layer=[
            band("min(datum.zmin, 0) - 0.3", "1.1", "#FEE2E2", "Distress"),
            band("1.1", "2.6", "#F3F4F6", "Grey zone"),
            band("2.6", "max(datum.zmax, 3.2) + 0.3", "#DCFCE7", "Safe"),
            {
                "mark": {
                    "type": "line",
                    "color": INDIGO,
                    "strokeWidth": 2.4,
                    "point": {"filled": True, "size": 60, "color": INDIGO},
                },
                "encoding": {
                    "x": YEAR_X,
                    "y": y,
                    "tooltip": [
                        tip("fiscal_year", "Fiscal year", typ="ordinal"),
                        tip(z, "Altman Z''", ".2f"),
                    ],
                },
            },
            {
                "transform": [{"calculate": "format(datum['Altman Z2'], '.1f')", "as": "lbl"}],
                "mark": {"type": "text", "dy": -12, "fontSize": 9, "color": INK},
                "encoding": {"x": YEAR_X, "y": y, "text": {"field": "lbl"}},
            },
        ],
    )


DUPONT = [
    ("DuPont Tax Burden", "Tax burden", "ratio", "Net income / pre-tax profit"),
    ("DuPont Interest Burden", "Interest burden", "ratio", "Pre-tax profit / EBIT"),
    ("DuPont EBIT Margin", "EBIT margin", "pct", "EBIT / revenue"),
    ("DuPont Asset Turnover", "Asset turnover", "x", "Revenue / total assets"),
    ("DuPont Equity Multiplier", "Equity multiplier", "x", "Total assets / equity"),
]


def spec_dupont_tree() -> Json:
    """ROE box on top, the five DuPont factors below it, joined by connector lines."""
    names = [d[0] for d in DUPONT]
    label = _chain("key", {d[0]: f"'{d[1]}'" for d in DUPONT}, "datum.key")
    note = _chain("key", {d[0]: f"'{d[3]}'" for d in DUPONT}, "''")
    fmt = (
        " : ".join(
            f"datum.key === '{d[0]}' ? (datum.value == null ? 'n/a' : {vfmt('datum.value', d[2])})"
            for d in DUPONT
        )
        + " : ''"
    )
    x = {
        "field": "factor",
        "type": "nominal",
        "sort": [d[1] for d in DUPONT],
        "axis": None,
        "scale": {"paddingInner": 0.18, "paddingOuter": 0.02},
    }
    roe = "datum['DuPont ROE'] == null ? 'n/a' : format(datum['DuPont ROE'], '.1%')"
    return _fit(
        transform=[{"calculate": roe, "as": "roe"}],
        layer=[
            {
                "mark": {"type": "rect", "color": INDIGO, "cornerRadius": 10},
                "encoding": {
                    "x": {"value": {"expr": "width / 2 - 110"}},
                    "x2": {"value": {"expr": "width / 2 + 110"}},
                    "y": {"value": 4},
                    "y2": {"value": 78},
                },
            },
            {
                "mark": {"type": "text", "color": "#E0E7FF", "fontSize": 11},
                "encoding": {
                    "x": {"value": {"expr": "width / 2"}},
                    "y": {"value": 22},
                    "text": {"value": "Return on equity"},
                },
            },
            {
                "mark": {"type": "text", "color": "#FFFFFF", "fontSize": 26, "font": SEMIBOLD},
                "encoding": {
                    "x": {"value": {"expr": "width / 2"}},
                    "y": {"value": 54},
                    "text": {"field": "roe"},
                },
            },
            {
                "transform": [
                    {"fold": names, "as": ["key", "value"]},
                    {"calculate": label, "as": "factor"},
                    {"calculate": fmt, "as": "lbl"},
                    {"calculate": note, "as": "note"},
                ],
                "layer": [
                    {
                        "mark": {"type": "rule", "color": SLATE, "strokeWidth": 1.5},
                        "encoding": {
                            "x": {**x, "bandPosition": 0.5},
                            "x2": {"value": {"expr": "width / 2"}},
                            "y": {"value": 124},
                            "y2": {"value": 78},
                        },
                    },
                    {
                        "mark": {"type": "bar", "color": INDIGO_XL, "cornerRadius": 10, "stroke": INDIGO_L},
                        "encoding": {"x": x, "y": {"value": 124}, "y2": {"value": 214}},
                    },
                    {
                        "mark": {"type": "text", "fontSize": 11, "color": GREY},
                        "encoding": {
                            "x": {**x, "bandPosition": 0.5},
                            "y": {"value": 144},
                            "text": {"field": "factor"},
                        },
                    },
                    {
                        "mark": {"type": "text", "fontSize": 22, "font": SEMIBOLD, "color": INK},
                        "encoding": {
                            "x": {**x, "bandPosition": 0.5},
                            "y": {"value": 174},
                            "text": {"field": "lbl"},
                        },
                    },
                    {
                        "mark": {"type": "text", "fontSize": 9, "color": MUTED},
                        "encoding": {
                            "x": {**x, "bandPosition": 0.5},
                            "y": {"value": 200},
                            "text": {"field": "note"},
                        },
                    },
                ],
            },
        ],
    )


def spec_dupont_multiples() -> Json:
    names = [d[0] for d in DUPONT]
    label = _chain("key", {d[0]: f"'{d[1]}'" for d in DUPONT}, "datum.key")
    return _base(
        transform=[
            {"fold": names, "as": ["key", "value"]},
            {"filter": "datum.value != null"},
            {"calculate": label, "as": "factor"},
        ],
        facet={
            "column": {
                "field": "factor",
                "type": "nominal",
                "sort": [d[1] for d in DUPONT],
                "header": {"title": None},
            }
        },
        spec={
            "width": 196,
            "height": 130,
            "layer": [
                {
                    "mark": {"type": "area", "color": INDIGO_XL, "interpolate": "monotone"},
                    "encoding": {
                        "x": YEAR_X,
                        "y": {
                            "field": "value",
                            "type": "quantitative",
                            "scale": {"zero": False},
                            "axis": {"title": None, "format": ".2f"},
                        },
                    },
                },
                {
                    "mark": {
                        "type": "line",
                        "color": INDIGO,
                        "strokeWidth": 2,
                        "interpolate": "monotone",
                        "point": {"filled": True, "size": 30},
                    },
                    "encoding": {
                        "x": YEAR_X,
                        "y": {"field": "value", "type": "quantitative", "scale": {"zero": False}},
                        "tooltip": [
                            tip("fiscal_year", "Fiscal year", typ="ordinal"),
                            tip("factor", "Factor", typ="nominal"),
                            tip("value", "Value", ".3f"),
                        ],
                    },
                },
            ],
        },
        resolve={"scale": {"y": "independent"}},
    )


def spec_dumbbell() -> Json:
    """Per company: cost of equity, WACC and ROIC on one line; green link when ROIC beats WACC."""
    keys = ["Cost of Equity", "WACC", "ROIC"]
    y = {
        "field": "ticker",
        "type": "nominal",
        "sort": {"field": "spread", "op": "max", "order": "descending"},
        "axis": {"title": None, "domain": False, "ticks": False},
    }
    xa = {"type": "quantitative", "axis": {"title": "Rate", "format": ".0%"}}
    return _fit(
        transform=[
            {"filter": "datum['WACC'] != null && datum['ROIC'] != null"},
            {"calculate": "datum['ROIC'] - datum['WACC']", "as": "spread"},
        ],
        layer=[
            {
                "mark": {"type": "rule", "strokeWidth": 3, "opacity": 0.6},
                "encoding": {
                    "y": y,
                    "x": {"field": "WACC", **xa},
                    "x2": {"field": "ROIC"},
                    "color": {"condition": {"test": "datum.spread >= 0", "value": GREEN}, "value": ORANGE},
                },
            },
            {
                "transform": [{"fold": keys, "as": ["key", "value"]}],
                "mark": {"type": "point", "filled": True, "size": 90, "opacity": 1},
                "encoding": {
                    "y": y,
                    "x": {"field": "value", **xa},
                    "color": {
                        "field": "key",
                        "type": "nominal",
                        "scale": {"domain": keys, "range": [INDIGO_L, GREY, INDIGO]},
                        "legend": {"title": None},
                    },
                    "shape": {
                        "field": "key",
                        "type": "nominal",
                        "scale": {"domain": keys, "range": ["circle", "diamond", "circle"]},
                        "legend": {"title": None},
                    },
                    "tooltip": [
                        tip("ticker", "Company", typ="nominal"),
                        tip("key", "Rate", typ="nominal"),
                        tip("value", "Value", ".1%"),
                    ],
                },
            },
        ],
    )


def spec_lollipop(measure: str, kind: str, median: str, x_title: str) -> Json:
    """Ranking of all companies: stick from zero to the value, dot at the value, dashed median."""
    y = {
        "field": "ticker",
        "type": "nominal",
        "sort": "-x",
        "axis": {"title": None, "domain": False, "ticks": False},
    }
    x = {"field": measure, "type": "quantitative", "axis": {"title": x_title, "format": AXIS[kind]}}
    return _fit(
        transform=[
            {"filter": f"datum['{measure}'] != null"},
            {"calculate": vfmt(f"datum['{measure}']", kind), "as": "lbl"},
        ],
        layer=[
            {
                "mark": {"type": "rule", "color": SLATE, "strokeWidth": 2},
                "encoding": {"y": y, "x": {**x, "field": measure}, "x2": {"datum": 0}},
            },
            {
                "mark": {"type": "circle", "size": 120, "opacity": 1},
                "encoding": {
                    "y": y,
                    "x": x,
                    "color": {
                        "condition": {"test": f"datum['{measure}'] >= datum['{median}']", "value": INDIGO},
                        "value": ORANGE,
                    },
                    "tooltip": [
                        tip("ticker", "Company", typ="nominal"),
                        tip(measure, fmt=D3[kind]),
                        tip(median, "WIG20 median", D3[kind]),
                    ],
                },
            },
            {
                "mark": {"type": "text", "align": "left", "dx": 9, "fontSize": 9, "color": GREY},
                "encoding": {"y": y, "x": x, "text": {"field": "lbl"}},
            },
            {
                "mark": {"type": "rule", "color": ORANGE, "strokeDash": [4, 3]},
                "encoding": {"x": {"field": median, "aggregate": "max", "type": "quantitative"}},
            },
        ],
    )


def spec_lines_by(measure: str, kind: str, y_title: str, rule: float | None = None) -> Json:
    """One line per company over fiscal years, end labels."""
    layers: list[Json] = [
        {
            "mark": {
                "type": "line",
                "strokeWidth": 2,
                "interpolate": "monotone",
                "point": {"filled": True, "size": 28},
            },
            "encoding": {
                "x": YEAR_X,
                "y": {
                    "field": measure,
                    "type": "quantitative",
                    "axis": {"title": y_title, "format": AXIS[kind]},
                },
                "color": {
                    "field": "ticker",
                    "type": "nominal",
                    "scale": {"range": PALETTE},
                    "legend": {"title": None},
                },
                "tooltip": [
                    tip("ticker", "Company", typ="nominal"),
                    tip("fiscal_year", "Fiscal year", typ="ordinal"),
                    tip(measure, fmt=D3[kind]),
                ],
            },
        }
    ]
    if rule is not None:
        layers.insert(
            0,
            {
                "mark": {"type": "rule", "color": RED, "strokeDash": [2, 3]},
                "encoding": {"y": {"datum": rule, "type": "quantitative"}},
            },
        )
    return _fit(transform=[{"filter": f"datum['{measure}'] != null"}], layer=layers)


def spec_capital() -> Json:
    """Tier 1 and total capital ratio per bank against the Pillar 1 minima (6% Tier 1, 8% total)."""
    keys, labels = ["Tier 1 Ratio", "Total Capital Ratio"], ["Tier 1", "Total capital"]
    x = {"field": "value", "type": "quantitative", "axis": {"title": "Ratio", "format": ".0%"}}
    return _fit(
        transform=[
            {"fold": keys, "as": ["key", "value"]},
            {"filter": "datum.value != null"},
            {"calculate": "datum.key === 'Tier 1 Ratio' ? 'Tier 1' : 'Total capital'", "as": "series"},
        ],
        layer=[
            {
                "mark": {"type": "bar", "cornerRadiusEnd": 4},
                "encoding": {
                    "y": {
                        "field": "ticker",
                        "type": "nominal",
                        "axis": {"title": None, "domain": False, "ticks": False},
                    },
                    "yOffset": {"field": "series", "type": "nominal", "sort": labels},
                    "x": x,
                    "color": {
                        "field": "series",
                        "type": "nominal",
                        "scale": {"domain": labels, "range": [INDIGO, INDIGO_L]},
                        "legend": {"title": None},
                    },
                    "tooltip": [
                        tip("ticker", "Bank", typ="nominal"),
                        tip("series", "Ratio", typ="nominal"),
                        tip("value", "Value", ".2%"),
                    ],
                },
            },
            {
                "mark": {"type": "rule", "color": RED, "strokeDash": [3, 3]},
                "encoding": {"x": {"datum": 0.06, "type": "quantitative"}},
            },
            {
                "mark": {"type": "rule", "color": ORANGE, "strokeDash": [3, 3]},
                "encoding": {"x": {"datum": 0.08, "type": "quantitative"}},
            },
            {
                "mark": {
                    "type": "text",
                    "align": "left",
                    "dx": 3,
                    "baseline": "top",
                    "fontSize": 9,
                    "color": RED,
                },
                "encoding": {
                    "x": {"datum": 0.06, "type": "quantitative"},
                    "y": {"value": 2},
                    "text": {"value": "T1 min 6%"},
                },
            },
            {
                "mark": {
                    "type": "text",
                    "align": "left",
                    "dx": 3,
                    "baseline": "top",
                    "fontSize": 9,
                    "color": ORANGE,
                },
                "encoding": {
                    "x": {"datum": 0.08, "type": "quantitative"},
                    "y": {"value": 14},
                    "text": {"value": "Total min 8%"},
                },
            },
        ],
    )


def spec_single(measure: str, kind: str, y_title: str, rule: float | None = None, bars: bool = False) -> Json:
    """One measure over fiscal years: gradient area with line (or bars), optional red reference line."""
    y = {
        "field": measure,
        "type": "quantitative",
        "axis": {"title": y_title, "format": AXIS[kind]},
        "scale": {"zero": bars},
    }
    fill = {
        "x1": 1,
        "y1": 1,
        "x2": 1,
        "y2": 0,
        "gradient": "linear",
        "stops": [{"offset": 0, "color": "#FFFFFF"}, {"offset": 1, "color": INDIGO_L}],
    }
    tips = [tip("fiscal_year", "Fiscal year", typ="ordinal"), tip(measure, fmt=D3[kind])]
    layers: list[Json] = (
        [
            {
                "mark": {
                    "type": "bar",
                    "color": INDIGO,
                    "cornerRadiusTopLeft": 4,
                    "cornerRadiusTopRight": 4,
                    "width": {"band": 0.55},
                },
                "encoding": {"x": YEAR_X, "y": y, "tooltip": tips},
            }
        ]
        if bars
        else [
            {
                "mark": {"type": "area", "color": fill, "opacity": 0.8, "interpolate": "monotone"},
                "encoding": {"x": YEAR_X, "y": y},
            },
            {
                "mark": {
                    "type": "line",
                    "color": INDIGO,
                    "strokeWidth": 2.4,
                    "interpolate": "monotone",
                    "point": {"filled": True, "size": 50},
                },
                "encoding": {"x": YEAR_X, "y": y, "tooltip": tips},
            },
        ]
    )
    layers.append(
        {
            "transform": [{"calculate": vfmt(f"datum['{measure}']", kind), "as": "lbl"}],
            "mark": {"type": "text", "dy": -12, "fontSize": 9, "color": GREY},
            "encoding": {"x": YEAR_X, "y": y, "text": {"field": "lbl"}},
        }
    )
    if rule is not None:
        layers.append(
            {
                "mark": {"type": "rule", "color": RED, "strokeDash": [3, 3]},
                "encoding": {"y": {"datum": rule, "type": "quantitative"}},
            }
        )
    return _fit(transform=[{"filter": f"datum['{measure}'] != null"}], layer=layers)


# ---- Vega-Lite specs: prices, FX, macro -----------------------------------------------------------

DAY = [{"calculate": "toDate(datum['Date'])", "as": "day"}, {"calculate": "time(datum.day)", "as": "ts"}]


def _recent(ms: int) -> list[Json]:
    return [
        {"joinaggregate": [{"op": "max", "field": "ts", "as": "last_ts"}]},
        {"filter": f"datum.ts >= datum.last_ts - {ms}"},
    ]


def _daily_returns(price: str) -> list[Json]:
    return [
        *DAY,
        {"filter": f"datum['{price}'] != null"},
        {"window": [{"op": "lag", "field": price, "as": "prev"}], "sort": [{"field": "ts"}]},
        {"filter": "datum.prev != null"},
        {"calculate": f"datum['{price}'] / datum.prev - 1", "as": "ret"},
    ]


def spec_price() -> Json:
    """Close price with 50- and 200-session moving averages, last three years; drag to zoom, double-click to reset."""
    p = "Close Price"
    x = {"field": "day", "type": "temporal", "axis": {"title": None, "format": "%b %Y", "grid": False}}
    y = {"type": "quantitative", "scale": {"zero": False}, "axis": {"title": "PLN", "format": ",.0f"}}
    fill = {
        "x1": 1,
        "y1": 1,
        "x2": 1,
        "y2": 0,
        "gradient": "linear",
        "stops": [{"offset": 0, "color": "#FFFFFF"}, {"offset": 1, "color": INDIGO_L}],
    }
    legend = ["Close", "50-session average", "200-session average"]
    hover = {"param": "hover", "value": 1, "empty": False}
    return _fit(
        transform=[
            *DAY,
            {"filter": f"datum['{p}'] != null"},
            {
                "window": [{"op": "mean", "field": p, "as": "ma50"}],
                "frame": [-49, 0],
                "sort": [{"field": "ts"}],
            },
            {
                "window": [{"op": "mean", "field": p, "as": "ma200"}],
                "frame": [-199, 0],
                "sort": [{"field": "ts"}],
            },
            *_recent(WINDOW_MS),
        ],
        layer=[
            {
                "params": [
                    {"name": "zoom", "select": {"type": "interval", "encodings": ["x"]}, "bind": "scales"}
                ],
                "mark": {"type": "area", "color": fill, "opacity": 0.6},
                "encoding": {"x": x, "y": {**y, "field": p}},
            },
            {
                "transform": [
                    {"fold": [p, "ma50", "ma200"], "as": ["key", "value"]},
                    {
                        "calculate": f"datum.key === '{p}' ? 'Close' : datum.key === 'ma50' ? '50-session average' : '200-session average'",
                        "as": "series",
                    },
                ],
                "mark": {"type": "line", "strokeWidth": 1.8},
                "encoding": {
                    "x": x,
                    "y": {**y, "field": "value"},
                    "color": {
                        "field": "series",
                        "type": "nominal",
                        "scale": {"domain": legend, "range": [INDIGO, ORANGE, GREY]},
                        "legend": {"title": None},
                    },
                    "strokeDash": {
                        "field": "series",
                        "type": "nominal",
                        "scale": {"domain": legend, "range": [[1, 0], [1, 0], [5, 3]]},
                        "legend": None,
                    },
                },
            },
            {
                "params": [
                    {
                        "name": "hover",
                        "select": {
                            "type": "point",
                            "fields": ["day"],
                            "nearest": True,
                            "on": "mouseover",
                            "clear": "mouseout",
                        },
                    }
                ],
                "mark": {"type": "rule", "color": MUTED},
                "encoding": {
                    "x": x,
                    "opacity": {"condition": hover, "value": 0},
                    "tooltip": [
                        tip("day", "Date", "%Y-%m-%d", "temporal"),
                        tip(p, "Close (PLN)", ",.2f"),
                        tip("ma50", "50-session avg", ",.2f"),
                        tip("ma200", "200-session avg", ",.2f"),
                    ],
                },
            },
        ],
    )


def spec_drawdown() -> Json:
    p = "Adjusted Close Price"
    return _fit(
        transform=[
            *DAY,
            {"filter": f"datum['{p}'] != null"},
            {
                "window": [{"op": "max", "field": p, "as": "peak"}],
                "frame": [None, 0],
                "sort": [{"field": "ts"}],
            },
            {"calculate": f"datum['{p}'] / datum.peak - 1", "as": "dd"},
        ],
        layer=[
            {
                "mark": {
                    "type": "area",
                    "color": {
                        "x1": 1,
                        "y1": 0,
                        "x2": 1,
                        "y2": 1,
                        "gradient": "linear",
                        "stops": [{"offset": 0, "color": "#FFFFFF"}, {"offset": 1, "color": ORANGE}],
                    },
                    "opacity": 0.8,
                    "line": {"color": ORANGE, "strokeWidth": 1},
                },
                "encoding": {
                    "x": {
                        "field": "day",
                        "type": "temporal",
                        "axis": {"title": None, "format": "%Y", "grid": False},
                    },
                    "y": {
                        "field": "dd",
                        "type": "quantitative",
                        "axis": {"title": "Below previous peak", "format": ".0%"},
                    },
                    "tooltip": [tip("day", "Date", "%Y-%m-%d", "temporal"), tip("dd", "Drawdown", ".1%")],
                },
            }
        ],
    )


def spec_monthly() -> Json:
    """Month-end to month-end returns of the adjusted close, last six calendar years."""
    p = "Adjusted Close Price"
    return _fit(
        transform=[
            *DAY,
            {"filter": f"datum['{p}'] != null"},
            {"calculate": "year(datum.day)", "as": "yr"},
            {"calculate": "month(datum.day)", "as": "mo"},
            {"aggregate": [{"op": "argmax", "field": "ts", "as": "last"}], "groupby": ["yr", "mo"]},
            {"calculate": f"datum.last['{p}']", "as": "close"},
            {
                "window": [{"op": "lag", "field": "close", "as": "prev"}],
                "sort": [{"field": "yr"}, {"field": "mo"}],
            },
            {"filter": "datum.prev != null"},
            {"calculate": "datum.close / datum.prev - 1", "as": "ret"},
            {"joinaggregate": [{"op": "max", "field": "yr", "as": "ymax"}]},
            {"filter": "datum.yr > datum.ymax - 6"},
            {"calculate": "monthAbbrevFormat(datum.mo)", "as": "month"},
            {"calculate": "format(datum.ret, '+.1%')", "as": "lbl"},
        ],
        encoding={
            "x": {
                "field": "month",
                "type": "ordinal",
                "sort": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
                "axis": {"title": None, "orient": "top", "labelAngle": 0, "domain": False, "ticks": False},
            },
            "y": {"field": "yr", "type": "ordinal", "axis": {"title": None, "domain": False, "ticks": False}},
        },
        layer=[
            {
                "mark": {"type": "rect", "cornerRadius": 4, "stroke": "#FFFFFF", "strokeWidth": 2},
                "encoding": {
                    "color": {
                        "field": "ret",
                        "type": "quantitative",
                        "scale": {
                            "domain": [-0.15, 0, 0.15],
                            "range": [ORANGE, PAPER, INDIGO],
                            "clamp": True,
                        },
                        "legend": None,
                    },
                    "tooltip": [
                        tip("yr", "Year", typ="ordinal"),
                        tip("month", "Month", typ="ordinal"),
                        tip("ret", "Return", ".2%"),
                    ],
                },
            },
            {
                "mark": {"type": "text", "fontSize": 9},
                "encoding": {
                    "text": {"field": "lbl"},
                    "color": {
                        "condition": {"test": "abs(datum.ret) > 0.09", "value": "#FFFFFF"},
                        "value": INK,
                    },
                },
            },
        ],
    )


def spec_histogram() -> Json:
    return _fit(
        transform=[
            *_daily_returns("Adjusted Close Price"),
            *_recent(WINDOW_MS),
            {"calculate": "datum.ret >= 0 ? 'Up day' : 'Down day'", "as": "dir"},
        ],
        mark={"type": "bar", "cornerRadiusTopLeft": 2, "cornerRadiusTopRight": 2},
        encoding={
            "x": {
                "field": "ret",
                "type": "quantitative",
                "bin": {"maxbins": 60, "extent": [-0.1, 0.1]},
                "axis": {"title": "Daily return (last three years)", "format": ".0%"},
            },
            "y": {"aggregate": "count", "type": "quantitative", "axis": {"title": "Sessions"}},
            "color": {
                "field": "dir",
                "type": "nominal",
                "scale": {"domain": ["Up day", "Down day"], "range": [INDIGO, ORANGE]},
                "legend": {"title": None},
            },
            "tooltip": [{"aggregate": "count", "type": "quantitative", "title": "Sessions"}],
        },
    )


def spec_volatility() -> Json:
    return _fit(
        transform=[
            *_daily_returns("Adjusted Close Price"),
            {
                "window": [{"op": "stdev", "field": "ret", "as": "sd"}],
                "frame": [-62, 0],
                "sort": [{"field": "ts"}],
            },
            {"calculate": "datum.sd * sqrt(252)", "as": "vol"},
            *_recent(WINDOW_MS),
        ],
        mark={"type": "line", "color": INDIGO, "strokeWidth": 1.8},
        encoding={
            "x": {
                "field": "day",
                "type": "temporal",
                "axis": {"title": None, "format": "%b %Y", "grid": False},
            },
            "y": {
                "field": "vol",
                "type": "quantitative",
                "axis": {"title": "Annualised volatility (63 sessions)", "format": ".0%"},
            },
            "tooltip": [tip("day", "Date", "%Y-%m-%d", "temporal"), tip("vol", "Volatility", ".1%")],
        },
    )


def spec_rebased() -> Json:
    """Every WIG20 share rebased to 100 on the first session of the year; hover a line to highlight it."""
    p = "Adjusted Close Price"
    hl = {"param": "hl", "empty": False}
    x = {"field": "day", "type": "temporal", "axis": {"title": None, "format": "%b", "grid": False}}
    y = {
        "field": "idx",
        "type": "quantitative",
        "scale": {"zero": False},
        "axis": {"title": "Rebased (first session = 100)"},
    }
    return _fit(
        transform=[
            *DAY,
            {"filter": f"datum['{p}'] != null"},
            {"joinaggregate": [{"op": "argmin", "field": "ts", "as": "first"}], "groupby": ["ticker"]},
            {"calculate": f"datum['{p}'] / datum.first['{p}'] * 100", "as": "idx"},
        ],
        layer=[
            {
                "mark": {"type": "rule", "color": MUTED, "strokeDash": [3, 3]},
                "encoding": {"y": {"datum": 100, "type": "quantitative"}},
            },
            {
                "params": [
                    {
                        "name": "hl",
                        "select": {"type": "point", "fields": ["ticker"], "on": "mouseover", "nearest": True},
                    }
                ],
                "mark": {"type": "line", "strokeWidth": 1.6, "interpolate": "monotone"},
                "encoding": {
                    "x": x,
                    "y": y,
                    "detail": {"field": "ticker", "type": "nominal"},
                    "color": {"condition": {**hl, "value": INDIGO}, "value": SLATE},
                    "strokeWidth": {"condition": {**hl, "value": 3}, "value": 1.3},
                    "tooltip": [
                        tip("ticker", "Company", typ="nominal"),
                        tip("day", "Date", "%Y-%m-%d", "temporal"),
                        tip("idx", "Rebased", ".1f"),
                    ],
                },
            },
            {
                "transform": [
                    {
                        "window": [{"op": "rank", "as": "r"}],
                        "groupby": ["ticker"],
                        "sort": [{"field": "ts", "order": "descending"}],
                    },
                    {"filter": "datum.r == 1"},
                ],
                "mark": {"type": "text", "align": "left", "dx": 4, "fontSize": 9, "color": GREY},
                "encoding": {"x": x, "y": y, "text": {"field": "ticker", "type": "nominal"}},
            },
        ],
    )


def spec_range() -> Json:
    """Where each share trades within its 52-week range (0% = low, 100% = high)."""
    y = {
        "field": "ticker",
        "type": "nominal",
        "sort": {"field": "pos", "op": "max", "order": "descending"},
        "axis": {"title": None, "domain": False, "ticks": False},
    }
    x = {
        "type": "quantitative",
        "scale": {"domain": [0, 1]},
        "axis": {"title": "Position in 52-week range", "format": ".0%"},
    }
    return _fit(
        transform=[
            {
                "filter": "datum['52W High'] != null && datum['52W Low'] != null && datum['Last Close'] != null"
            },
            {
                "calculate": "(datum['Last Close'] - datum['52W Low']) / max(datum['52W High'] - datum['52W Low'], 1e-9)",
                "as": "pos",
            },
            {"calculate": "0", "as": "lo"},
            {"calculate": "1", "as": "hi"},
        ],
        layer=[
            {
                "mark": {"type": "rule", "color": LINE, "strokeWidth": 6, "strokeCap": "round"},
                "encoding": {"y": y, "x": {**x, "field": "lo"}, "x2": {"field": "hi"}},
            },
            {
                "mark": {
                    "type": "circle",
                    "size": 130,
                    "opacity": 1,
                    "stroke": "#FFFFFF",
                    "strokeWidth": 1.5,
                },
                "encoding": {
                    "y": y,
                    "x": {**x, "field": "pos"},
                    "color": {
                        "field": "pos",
                        "type": "quantitative",
                        "scale": {"domain": [0, 0.5, 1], "range": [ORANGE, MUTED, INDIGO]},
                        "legend": None,
                    },
                    "tooltip": [
                        tip("ticker", "Company", typ="nominal"),
                        tip("Last Close", "Last close", ",.2f"),
                        tip("52W Low", "52W low", ",.2f"),
                        tip("52W High", "52W high", ",.2f"),
                        tip("pos", "Position", ".0%"),
                    ],
                },
            },
        ],
    )


def spec_fx() -> Json:
    x = {"field": "day", "type": "temporal", "axis": {"title": None, "format": "%Y", "grid": False}}
    return _fit(
        transform=[*DAY, {"filter": "datum['FX Mid Rate'] != null"}, *_recent(FIVE_YEARS_MS)],
        mark={"type": "line", "strokeWidth": 1.6},
        encoding={
            "x": x,
            "y": {
                "field": "FX Mid Rate",
                "type": "quantitative",
                "scale": {"zero": False},
                "axis": {"title": "PLN per unit", "format": ".2f"},
            },
            "color": {
                "field": "currency",
                "type": "nominal",
                "scale": {"domain": ["EUR", "USD", "CHF"], "range": [INDIGO, ORANGE, GREEN]},
                "legend": {"title": None},
            },
            "tooltip": [
                tip("currency", "Currency", typ="nominal"),
                tip("day", "Date", "%Y-%m-%d", "temporal"),
                tip("FX Mid Rate", "NBP mid", ".4f"),
            ],
        },
    )


MACRO = {
    "pl_gdp_growth_yoy": "GDP growth, % y/y",
    "pl_hicp_yoy": "HICP inflation, % y/y",
    "nbp_reference_rate": "NBP reference rate, %",
    "pl_10y_yield": "10-year bond yield, %",
    "pl_registered_unemployment_rate_pct": "Registered unemployment, %",
    "pl_avg_monthly_gross_wage_pln": "Average gross wage, PLN",
}


def spec_macro() -> Json:
    """Polish macro series since 2016, one panel each (own y scale)."""
    period = (
        "test(/Q/, datum.period) ? datetime(toNumber(slice(datum.period, 0, 4)), (toNumber(slice(datum.period, 6, 7)) - 1) * 3 + 1, 15)"
        " : length(datum.period) == 4 ? datetime(toNumber(datum.period), 6, 30)"
        " : length(datum.period) == 7 ? datetime(toNumber(slice(datum.period, 0, 4)), toNumber(slice(datum.period, 5, 7)) - 1, 15)"
        " : toDate(datum.period)"
    )
    label = _chain("series", {k: f"'{v}'" for k, v in MACRO.items()}, "datum.series")
    return _base(
        transform=[
            {"filter": "datum['Macro Value'] != null"},
            {"calculate": period, "as": "day"},
            {"filter": "year(datum.day) >= 2016"},
            {"calculate": label, "as": "name"},
        ],
        facet={"field": "name", "type": "nominal", "sort": list(MACRO.values()), "header": {"title": None}},
        columns=3,
        spec={
            "width": 352,
            "height": 130,
            "layer": [
                {
                    "mark": {"type": "area", "color": INDIGO_XL, "interpolate": "step-after"},
                    "encoding": {
                        "x": {
                            "field": "day",
                            "type": "temporal",
                            "axis": {"title": None, "format": "%Y", "grid": False},
                        },
                        "y": {
                            "field": "Macro Value",
                            "type": "quantitative",
                            "scale": {"zero": False},
                            "axis": {"title": None},
                        },
                    },
                },
                {
                    "mark": {
                        "type": "line",
                        "color": INDIGO,
                        "strokeWidth": 1.8,
                        "interpolate": "step-after",
                    },
                    "encoding": {
                        "x": {"field": "day", "type": "temporal"},
                        "y": {"field": "Macro Value", "type": "quantitative", "scale": {"zero": False}},
                        "tooltip": [
                            tip("name", "Series", typ="nominal"),
                            tip("day", "Period", "%Y-%m", "temporal"),
                            tip("Macro Value", "Value", ",.2f"),
                        ],
                    },
                },
            ],
        },
        resolve={"scale": {"y": "independent", "x": "independent"}},
    )


# ---- pages ----------------------------------------------------------------------------------------


def is_(table_: str, value: str) -> list[Json]:
    return [in_filter(C(table_, "track"), value)]


Tile = tuple[str, str, str, str | None, str]  # (title, measure, kind, median, better)


def tiles(
    p: Page,
    y: float,
    items: list[Tile],
    spark: bool = True,
    h: float = 150,
    note: str = "",
    filters: list[Json] | None = None,
) -> tuple[float, list[str], list[str]]:
    """KPI tiles: a Deneb number with the gap to the median, plus a ten-year sparkline in the lower part."""
    out, sparks = [], []
    for (x, w), (title, measure, kind, median, better) in zip(cols(len(items)), items, strict=True):
        fields = [M(measure), M("Data Refreshed Label")] + (
            [M(median)] if median else []
        )  # the label keeps one row
        slug = "Kpi" + re.sub(r"[^A-Za-z0-9]", "", measure)[:30]
        out.append(
            chart(
                p,
                slug,
                (x, y, w, h),
                title,
                fields,
                spec_kpi(measure, kind, median, better, note),
                filters,
                title_style=TILE_TITLE,
            )
        )
        if spark:
            sf = [C("Years", "fiscal_year"), M(measure)] + ([M(median)] if median else [])
            sparks.append(
                chart(
                    p,
                    "Spark" + slug[3:],
                    (x + 12, y + h - 62, w - 24, 54),
                    None,
                    sf,
                    spec_spark(measure, kind, median),
                    bare=True,
                )
            )
    return y + h + GAP, out, sparks


def cover(with_market: bool = False) -> Page:
    p = Page("pg00Home", "Home")
    image(p, "Cover", (0, 0, W, 560), "hero_cover.jpg")
    text = [
        para("WIG20 · IFRS · FY2016–2025", "10pt", SEMIBOLD, INDIGO_L),
        para("WIG20 Financial Health", "44pt", SEMIBOLD, "#FFFFFF"),
        para("Twenty Warsaw blue chips. Ten years of filings. One model.", "15pt", REGULAR, "#E0E7FF"),
        para(
            "13 corporates · 7 financials · Reported and lease-adjusted · checked in Excel",
            "10pt",
            REGULAR,
            INDIGO_L,
        ),
    ]
    p.add("CoverText", "textbox", (56, 110, 900, 260), objects=_text(text), container=NO_BOX)
    p.add(
        "Refreshed",
        "card",
        (56, 330, 360, 32),
        {"Values": [M("Data Refreshed Label")]},
        _card(11, "#FFFFFF", SEMIBOLD),
        container=NO_BOX,
    )
    # a PBIP stores no data: whoever opens it from GitHub sees empty visuals until one Refresh
    hint = [para("Empty cards? Click Home > Refresh once to load the data.", "10pt", REGULAR, "#E0E7FF")]
    p.add("RefreshHint", "textbox", (56, 366, 600, 40), objects=_text(hint), container=NO_BOX)
    # live FY medians on cards that overlap the photo; the sparklines keep all ten years
    y, _, _ = tiles(
        p,
        452,
        [
            ("ROE · corporates", "ROE WIG20 Median", "pct", None, "high"),
            ("EBITDA margin", "EBITDA Margin WIG20 Median", "pct", None, "high"),
            ("ND / EBITDA", "Net Debt to EBITDA WIG20 Median", "x", None, "low"),
            ("ROIC", "ROIC WIG20 Median", "pct", None, "high"),
            ("ROE · financials", "Financials ROE WIG20 Median", "pct", None, "high"),
        ],
        note=f"FY{DEFAULT_YEAR} median",
        filters=[in_filter(C("Years", "fiscal_year"), DEFAULT_YEAR)],
    )
    pages = [
        (
            "Overview",
            "Medians, heatmaps, macro." if not with_market else "Medians, weights, heatmaps, macro.",
        ),
        ("Corporates", "One company against its peers."),
        ("DuPont & ROIC", "Where ROE comes from; ROIC vs WACC."),
        ("Financials", "Banks, PZU, KRUK."),
    ] + ([("Market", "Prices, risk, YTD race.")] if with_market else [])
    y = section(p, y, "Explore", f"{['Four', 'Five'][with_market]} views of the index", "")
    p.add("Navigator", "pageNavigator", (X0, y, CW, 48))
    y += 64
    for i, ((x, w), (name, desc)) in enumerate(zip(cols(len(pages)), pages, strict=True)):
        paras = [
            para(f"0{i + 1}", "20pt", SEMIBOLD, INDIGO),
            para(name, "13pt", SEMIBOLD, INK),
            para(desc, "9pt", REGULAR, GREY),
        ]
        p.add(f"Inside{i}", "textbox", (x, y, w, 116), objects=_text(paras))
    return p


def overview(with_market: bool = False) -> Page:
    p = Page("pg01Overview", "Overview")
    y = hero(
        p,
        "overview",
        "WIG20 · market overview",
        "The index at a glance",
        "Peer medians, index weights, ten years of returns."
        if with_market
        else "Peer medians and ten years of returns.",
    )
    s = slicers(p, y, variant=True, years=True, company=None)
    y += SLICER_H + GAP
    y, _, sparks = tiles(
        p,
        y,
        [
            ("ROE · corporates", "ROE WIG20 Median", "pct", None, "high"),
            ("EBITDA margin", "EBITDA Margin WIG20 Median", "pct", None, "high"),
            ("ND / EBITDA", "Net Debt to EBITDA WIG20 Median", "x", None, "low"),
            ("ROIC", "ROIC WIG20 Median", "pct", None, "high"),
            ("ROE · financials", "Financials ROE WIG20 Median", "pct", None, "high"),
        ],
        note="Median, 10Y trend",
    )
    p.no_filter(s["year"], *sparks)
    if with_market:  # index weights and YTD returns come from exchange data the public repo does not ship
        y = _index_map(p, y)
    return _overview_rest(p, y, s)


def _index_map(p: Page, y: float) -> float:
    y = section(
        p,
        y,
        "Index map",
        "Who moves the WIG20",
        "Latest GPW weights and YTD returns.",
    )
    (a, wa), (b, wb), (c, wc) = split(5, 3, 4)
    weights = {
        "Group": [C("Companies", "track")],
        "Details": [C("Companies", "ticker")],
        "Values": [M("Index Weight")],
    }
    labels = {
        "labels": [{"properties": {"show": lit(True)}}],
        "categoryLabels": [{"properties": {"show": lit(True)}}],
        "legend": [{"properties": {"show": lit(False)}}],
    }
    native(
        p,
        "Treemap",
        "treemap",
        (a, y, wa, 400),
        "Index weight by company",
        weights,
        labels,
        filters=[not_blank(C("Companies", "ticker"))],
    )
    donut = {
        "labels": [{"properties": {"show": lit(True), "labelStyle": lit("Category, percent of total")}}],
        "legend": [{"properties": {"show": lit(False)}}],
    }
    native(
        p,
        "Donut",
        "donutChart",
        (b, y, wb, 400),
        "Index weight by track",
        {"Category": [C("Companies", "track")], "Y": [M("Index Weight")]},
        donut,
        filters=[not_blank(C("Companies", "ticker"))],
    )
    chart(
        p,
        "BarYtd",
        (c, y, wc, 400),
        "Year-to-date share return",
        [C("Companies", "ticker"), M("YTD Return")],
        spec_bars("YTD Return", "YTD return"),
        [not_blank(C("Companies", "ticker"))],
    )
    return y + 400 + GAP


def _overview_rest(p: Page, y: float, s: dict[str, str]) -> Page:
    y = section(
        p,
        y,
        "Risk and return",
        "Leverage, returns and efficiency",
        "Dashed lines: WIG20 medians.",
    )
    (a, wa), (b, wb) = split(1, 1)
    fields = [
        C("Companies", "ticker"),
        M("Net Debt to EBITDA"),
        M("ROE"),
        M("Net Debt to EBITDA WIG20 Median"),
        M("ROE WIG20 Median"),
    ]
    chart(
        p,
        "Scatter",
        (a, y, wa, 420),
        "Corporates: leverage vs return on equity",
        fields,
        spec_scatter(
            "Net Debt to EBITDA",
            "ROE",
            "x",
            "pct",
            "Net debt / EBITDA",
            "ROE",
            "Net Debt to EBITDA WIG20 Median",
            "ROE WIG20 Median",
        ),
        is_("Companies", "corporate"),
    )
    fields = [
        C("Companies", "ticker"),
        M("Cost to Income"),
        M("Financials ROE"),
        M("Cost to Income WIG20 Median"),
        M("Financials ROE WIG20 Median"),
        M("Total Assets"),
    ]
    chart(
        p,
        "ScatterFin",
        (b, y, wb, 420),
        "Financials: cost to income vs ROE (bubble = total assets)",
        fields,
        spec_scatter(
            "Cost to Income",
            "Financials ROE",
            "pct",
            "pct",
            "Cost to income",
            "ROE",
            "Cost to Income WIG20 Median",
            "Financials ROE WIG20 Median",
            size="Total Assets",
        ),
        is_("Companies", "financial"),
    )
    y += 420 + GAP

    y = section(
        p,
        y,
        "Ten-year view",
        "Profitability heatmap, 2016 to 2025",
        "Empty cells: no data.",
    )
    heat = chart(
        p,
        "HeatRoe",
        (X0, y, 744, 470),
        "ROE by company and year, corporates",
        [C("Companies", "ticker"), C("Years", "fiscal_year"), M("ROE")],
        spec_heatmap("ROE", "pct", -0.2, 0.35),
        is_("Companies", "corporate"),
    )
    heat2 = chart(
        p,
        "HeatFinRoe",
        (780, y, 476, 470),
        "ROE by company and year, financials",
        [C("Companies", "ticker"), C("Years", "fiscal_year"), M("Financials ROE")],
        spec_heatmap("Financials ROE", "pct", -0.2, 0.35),
        is_("Companies", "financial"),
    )
    y += 470 + GAP
    series = [
        ("ROE WIG20 Median", INDIGO, False),
        ("EBITDA Margin WIG20 Median", GREEN, False),
        ("ROIC WIG20 Median", ORANGE, False),
        ("Financials ROE WIG20 Median", GREY, True),
    ]
    med = chart(
        p,
        "Medians",
        (X0, y, CW, 300),
        "Peer medians over time",
        [C("Years", "fiscal_year"), *(M(sr[0]) for sr in series)],
        spec_trend(series, "Median", ["ROE, corporates", "EBITDA margin", "ROIC", "ROE, financials"]),
    )
    y += 300 + GAP
    p.no_filter(s["year"], heat, heat2, med)

    y = section(
        p,
        y,
        "Macro backdrop",
        "The Polish economy behind the numbers",
        "Eurostat, NBP, GUS.",
    )
    macro = chart(
        p,
        "Macro",
        (X0, y, CW, 430),
        "Macro indicators since 2016",
        [C("Macro", "series"), C("Macro", "period"), M("Macro Value")],
        spec_macro(),
    )
    y += 430 + GAP
    fx = chart(
        p,
        "Fx",
        (X0, y, CW, 300),
        "NBP mid rates, last five years",
        [C("Date", "Date"), C("FxDaily", "currency"), M("FX Mid Rate")],
        spec_fx(),
        many_rows=True,
    )
    p.no_filter(s["year"], macro, fx)
    return p


def corporates() -> Page:
    p = Page("pg02Corporates", "Corporates")
    y = hero(
        p,
        "corporates",
        "Corporates · company deep dive",
        "One company, ten years",
        "Non-financial WIG20 members against the peer median.",
    )
    s = slicers(p, y, variant=True, years=True, company="corporate")
    y += SLICER_H + GAP
    chart(
        p,
        "Profile",
        (X0, y, CW, 72),
        None,
        [
            M("Selected Company"),
            M("Company Profile"),
            M("Altman Zone"),
            M("Altman Z2"),
            M("Data Refreshed Label"),
        ],
        spec_profile(),
    )
    y += 72 + GAP
    y, _, sparks = tiles(
        p,
        y,
        [
            ("EBITDA margin", "EBITDA Margin", "pct", "EBITDA Margin WIG20 Median", "high"),
            ("ROE", "ROE", "pct", "ROE WIG20 Median", "high"),
            ("ROA", "ROA", "pct", "ROA WIG20 Median", "high"),
            ("ND / EBITDA", "Net Debt to EBITDA", "x", "Net Debt to EBITDA WIG20 Median", "low"),
            ("Interest cover", "Interest Cover", "x", "Interest Cover WIG20 Median", "high"),
            ("FCF conversion", "FCF Conversion", "pct", "FCF Conversion WIG20 Median", "high"),
        ],
    )
    trend: list[str] = list(sparks)

    y = section(
        p,
        y,
        "Performance",
        "Revenue, profit and cash",
        "PLN m.",
    )
    (a, wa), (b, wb) = split(1, 1)
    trend.append(
        chart(
            p,
            "Pnl",
            (a, y, wa, 340),
            "Revenue, EBITDA and net income (PLN m)",
            [C("Years", "fiscal_year"), M("Revenue"), M("EBITDA"), M("Net Income")],
            spec_grouped(
                ["Revenue", "EBITDA", "Net Income"],
                ["Revenue", "EBITDA", "Net income"],
                [INDIGO_L, INDIGO, GREEN],
                "PLN m",
            ),
        )
    )
    trend.append(
        chart(
            p,
            "Cash",
            (b, y, wb, 340),
            "Operating cash flow, capex and free cash flow (PLN m)",
            [C("Years", "fiscal_year"), M("Operating Cash Flow"), M("Capex"), M("FCF")],
            spec_grouped(
                ["Operating Cash Flow", "Capex", "FCF"],
                ["Operating cash flow", "Capex", "Free cash flow"],
                [INDIGO, MUTED, GREEN],
                "PLN m",
            ),
        )
    )
    y += 340 + GAP
    pairs = [
        ("EBITDA Margin", "EBITDA Margin WIG20 Median"),
        ("EBIT Margin", "EBIT Margin WIG20 Median"),
        ("ROS", "ROS WIG20 Median"),
    ]
    trend.append(
        chart(
            p,
            "Margins",
            (X0, y, CW, 230),
            "Margins: company (solid) vs WIG20 median (dashed)",
            [C("Years", "fiscal_year"), *(M(k) for pr in pairs for k in pr)],
            spec_multiples(pairs),
        )
    )
    y += 230 + GAP

    y = section(
        p,
        y,
        "Balance sheet",
        "Funding structure and liquidity",
        "Year end, PLN m.",
    )
    (a, wa), (b, wb) = split(1, 1)
    trend.append(
        chart(
            p,
            "Balance",
            (a, y, wa, 330),
            "Equity and liabilities at year end (PLN m)",
            [C("Years", "fiscal_year"), M("Total Equity"), M("Total Liabilities")],
            spec_grouped(
                ["Total Equity", "Total Liabilities"],
                ["Equity", "Liabilities"],
                [INDIGO, INDIGO_L],
                "PLN m",
                stacked=True,
            ),
        )
    )
    series = [
        ("Current Ratio", INDIGO, False),
        ("Quick Ratio", GREEN, False),
        ("Current Ratio WIG20 Median", ORANGE, True),
    ]
    trend.append(
        chart(
            p,
            "Liquidity",
            (b, y, wb, 330),
            "Current and quick ratio",
            [C("Years", "fiscal_year"), *(M(sr[0]) for sr in series)],
            spec_trend(
                series, "Ratio", ["Current ratio", "Quick ratio", "Current ratio, WIG20 median"], kind="ratio"
            ),
        )
    )
    y += 330 + GAP
    pairs = [
        ("Debt Ratio", "Debt Ratio WIG20 Median"),
        ("Net Debt to Equity", "Net Debt to Equity WIG20 Median"),
    ]
    trend.append(
        chart(
            p,
            "Debt",
            (X0, y, CW, 230),
            "Debt ratio and net debt to equity: company vs WIG20 median",
            [C("Years", "fiscal_year"), *(M(k) for pr in pairs for k in pr)],
            spec_multiples(pairs, width=540, kind="ratio"),
        )
    )
    y += 230 + GAP

    y = section(
        p,
        y,
        "Leverage and distress",
        "Can the company carry its debt?",
        "Orange: above median.",
    )
    (a, wa), (b, wb) = split(1, 1)
    trend.append(
        chart(
            p,
            "Leverage",
            (a, y, wa, 340),
            "Net debt / EBITDA vs WIG20 median",
            [C("Years", "fiscal_year"), M("Net Debt to EBITDA"), M("Net Debt to EBITDA WIG20 Median")],
            spec_bar_median(
                "Net Debt to EBITDA", "Net Debt to EBITDA WIG20 Median", "x", "Net debt / EBITDA"
            ),
        )
    )
    trend.append(
        chart(
            p,
            "Altman",
            (b, y, wb, 340),
            "Altman Z'' score with zone bands",
            [C("Years", "fiscal_year"), M("Altman Z2")],
            spec_altman(),
        )
    )
    y += 340 + GAP
    p.no_filter(s["year"], *trend)

    y = section(
        p,
        y,
        "Peer group",
        "All corporates in the selected year",
        "Percentile rank: indigo best, orange worst.",
    )
    metrics = [
        ("EBITDA Margin", "EBITDA margin", "pct", "high"),
        ("EBIT Margin", "EBIT margin", "pct", "high"),
        ("ROE", "ROE", "pct", "high"),
        ("ROA", "ROA", "pct", "high"),
        ("ROIC", "ROIC", "pct", "high"),
        ("Net Debt to EBITDA", "ND / EBITDA", "x", "low"),
        ("Interest Cover", "Int. cover", "x", "high"),
        ("Current Ratio", "Current ratio", "ratio", "high"),
        ("FCF Conversion", "FCF conv.", "pct", "high"),
        ("Altman Z2", "Altman Z''", "ratio", "high"),
    ]
    peers = [
        chart(
            p,
            "Scorecard",
            (X0, y, CW, 470),
            "Peer scorecard",
            [C("Companies", "ticker"), *(M(m[0]) for m in metrics)],
            spec_scorecard(metrics),
            is_("Companies", "corporate"),
        )
    ]
    y += 470 + GAP
    (a, wa), (b, wb) = split(1, 1)
    peers.append(
        chart(
            p,
            "RankMargin",
            (a, y, wa, 400),
            "EBITDA margin ranking",
            [C("Companies", "ticker"), M("EBITDA Margin"), M("EBITDA Margin WIG20 Median")],
            spec_lollipop("EBITDA Margin", "pct", "EBITDA Margin WIG20 Median", "EBITDA margin"),
            is_("Companies", "corporate"),
        )
    )
    peers.append(
        chart(
            p,
            "RankRoe",
            (b, y, wb, 400),
            "ROE ranking",
            [C("Companies", "ticker"), M("ROE"), M("ROE WIG20 Median")],
            spec_lollipop("ROE", "pct", "ROE WIG20 Median", "ROE"),
            is_("Companies", "corporate"),
        )
    )
    y += 400 + GAP
    names = [
        "EBITDA Margin",
        "ROE",
        "ROA",
        "Net Debt to EBITDA",
        "Current Ratio",
        "Interest Cover",
        "FCF Conversion",
        "Altman Z2",
        "Altman Zone",
    ]
    peers.append(
        table(
            p,
            "Table",
            (X0, y, CW, 440),
            "All corporates, selected year",
            [C("Companies", "ticker"), C("Companies", "name"), *map(M, names)],
            is_("Companies", "corporate"),
            C("Companies", "ticker"),
        )
    )
    p.no_filter(s["company"], *peers)
    return p


def returns() -> Page:
    p = Page("pg03Returns", "DuPont & ROIC")
    y = hero(
        p,
        "returns",
        "Returns · value creation",
        "Where returns come from",
        "Five-factor DuPont, ROIC vs WACC.",
    )
    s = slicers(p, y, variant=True, years=True, company="corporate")
    y += SLICER_H + GAP
    y = section(
        p,
        y,
        "DuPont",
        "ROE decomposition",
        "",
    )
    chart(
        p,
        "Tree",
        (X0, y, CW, 250),
        None,
        [M(d[0]) for d in DUPONT] + [M("DuPont ROE"), M("Data Refreshed Label")],
        spec_dupont_tree(),
    )
    y += 250 + GAP
    dupont = [M(d[0]) for d in DUPONT] + [M("DuPont ROE")]
    t1 = chart(
        p,
        "Factors",
        (X0, y, CW, 220),
        "DuPont factors over time",
        [C("Years", "fiscal_year"), *dupont[:-1]],
        spec_dupont_multiples(),
    )
    y += 220 + GAP
    (a, wa), (b, wb) = split(3, 2)
    t2 = table(
        p,
        "TableDupont",
        (a, y, wa, 330),
        "DuPont decomposition by fiscal year",
        [C("Years", "fiscal_year"), *dupont],
        sort=C("Years", "fiscal_year"),
    )
    series = [("ROE", INDIGO, False), ("ROE WIG20 Median", ORANGE, True)]
    t3 = chart(
        p,
        "RoeTrend",
        (b, y, wb, 330),
        "ROE: company vs WIG20 median",
        [C("Years", "fiscal_year"), M("ROE"), M("ROE WIG20 Median")],
        spec_trend(series, "ROE", [T["series.company"], T["series.median"]]),
    )
    y += 330 + GAP

    y = section(
        p,
        y,
        "ROIC vs WACC",
        "Is the company earning its cost of capital?",
        "WACC: CAPM, 10Y PL yield, 5Y beta vs WIG20TR.",
    )
    (a, wa), (b, wb) = split(1, 1)
    series = [("ROIC", INDIGO, False), ("WACC", GREY, False), ("ROIC WIG20 Median", ORANGE, True)]
    t4 = chart(
        p,
        "LineRoic",
        (a, y, wa, 340),
        "ROIC vs WACC over time",
        [C("Years", "fiscal_year"), M("ROIC"), M("WACC"), M("ROIC WIG20 Median")],
        spec_trend(series, "Return", ["ROIC", "WACC", "ROIC, WIG20 median"]),
    )
    corp = is_("Companies", "corporate")
    c1 = chart(
        p,
        "ScatterRoic",
        (b, y, wb, 340),
        "All corporates: ROIC vs WACC (above the dashed line = value created)",
        [C("Companies", "ticker"), M("WACC"), M("ROIC")],
        spec_scatter("WACC", "ROIC", "pct", "pct", "WACC", "ROIC", diagonal=True),
        corp,
    )
    y += 340 + GAP
    (a, wa), (b, wb) = split(1, 1)
    c2 = chart(
        p,
        "BarSpread",
        (a, y, wa, 380),
        "ROIC minus WACC by company, selected year",
        [C("Companies", "ticker"), M("ROIC minus WACC")],
        spec_bars("ROIC minus WACC", "ROIC minus WACC"),
        corp,
    )
    c3 = chart(
        p,
        "Dumbbell",
        (b, y, wb, 380),
        "Cost of equity, WACC and ROIC by company",
        [C("Companies", "ticker"), M("Cost of Equity"), M("WACC"), M("ROIC")],
        spec_dumbbell(),
        corp,
    )
    y += 380 + GAP
    heat = chart(
        p,
        "HeatSpread",
        (X0, y, 744, 420),
        "ROIC minus WACC by company and year",
        [C("Companies", "ticker"), C("Years", "fiscal_year"), M("ROIC minus WACC")],
        spec_heatmap("ROIC minus WACC", "pct", -0.15, 0.15),
        corp,
    )
    spread = [C("Companies", "ticker"), M("ROIC"), M("WACC"), M("ROIC minus WACC"), M("ROIC Spread Bar SVG")]
    grid = {"grid": [{"properties": {"imageHeight": lit(18), "imageWidth": lit(100)}}]}
    t5 = table(
        p,
        "TableSpread",
        (780, y, 476, 420),
        "ROIC, WACC and spread, selected year",
        spread,
        corp,
        C("Companies", "ticker"),
        grid,
    )
    y += 420 + GAP
    bc = chart(
        p,
        "Beta",
        (X0, y, CW, 300),
        "Five-year beta against the WIG20TR ETF",
        [C("Companies", "ticker"), M("Beta")],
        spec_bars("Beta", "Beta", kind="ratio", rule=1.0, highlight=True),
        corp,
    )
    p.no_filter(s["year"], t1, t2, t3, t4, heat)
    p.no_filter(s["company"], c1, c2, c3, heat, t5, bc)
    return p


def financials() -> Page:
    p = Page("pg04Financials", "Financials")
    y = hero(
        p,
        "financials",
        "Financials · banks, insurer, debt collector",
        "Banks, PZU and KRUK",
        "Sector-specific ratios.",
    )
    s = slicers(p, y, variant=False, years=True, company="financial")
    y += SLICER_H + GAP
    y, _, sparks = tiles(
        p,
        y,
        [
            ("ROE", "Financials ROE", "pct", "Financials ROE WIG20 Median", "high"),
            ("C/I", "Cost to Income", "pct", "Cost to Income WIG20 Median", "low"),
            ("NIM", "NIM", "pct", "NIM WIG20 Median", "high"),
            ("CoR", "Cost of Risk", "pct", "Cost of Risk WIG20 Median", "low"),
            ("Tier 1", "Tier 1 Ratio", "pct", "Tier 1 Ratio WIG20 Median", "high"),
            ("L/D", "Loans to Deposits", "pct", "Loans to Deposits WIG20 Median", "low"),
        ],
    )
    trend = list(sparks)
    series = [("Financials ROE", INDIGO, False), ("Financials ROE WIG20 Median", ORANGE, True)]
    (a, wa), (b, wb) = split(3, 2)
    trend.append(
        chart(
            p,
            "LineRoe",
            (a, y, wa, 320),
            "ROE: company vs financials median",
            [C("Years", "fiscal_year"), M("Financials ROE"), M("Financials ROE WIG20 Median")],
            spec_trend(series, "ROE", [T["series.company"], T["series.median"]]),
        )
    )
    trend.append(
        chart(
            p,
            "Roa",
            (b, y, wb, 320),
            "Return on assets",
            [C("Years", "fiscal_year"), M("Financials ROA")],
            spec_single("Financials ROA", "pct", "ROA"),
        )
    )
    y += 320 + GAP

    banks = [in_filter(C("Companies", "subtrack"), "bank")]
    y = section(
        p,
        y,
        "Banks",
        "Five listed banks side by side",
        "Efficiency, capital, credit risk.",
    )
    (a, wa), (b, wb) = split(1, 1)
    peers = [
        chart(
            p,
            "ScatterBanks",
            (a, y, wa, 400),
            "Net interest margin vs cost to income (bubble = total assets)",
            [C("Companies", "ticker"), M("Cost to Income"), M("NIM"), M("Total Assets")],
            spec_scatter("Cost to Income", "NIM", "pct", "pct", "Cost to income", "NIM", size="Total Assets"),
            banks,
        )
    ]
    peers.append(
        chart(
            p,
            "Capital",
            (b, y, wb, 400),
            "Capital ratios by bank",
            [C("Companies", "ticker"), M("Tier 1 Ratio"), M("Total Capital Ratio")],
            spec_capital(),
            banks,
        )
    )
    y += 400 + GAP
    (a, wa), (b, wb) = split(3, 2)
    cor = chart(
        p,
        "CostOfRisk",
        (a, y, wa, 340),
        "Cost of risk by bank over time",
        [C("Companies", "ticker"), C("Years", "fiscal_year"), M("Cost of Risk")],
        spec_lines_by("Cost of Risk", "pct", "Cost of risk"),
        banks,
    )
    peers.append(
        chart(
            p,
            "Ltd",
            (b, y, wb, 340),
            "Loans to deposits, selected year",
            [C("Companies", "ticker"), M("Loans to Deposits")],
            spec_bars("Loans to Deposits", "Loans / deposits", rule=1.0),
            banks,
        )
    )
    y += 340 + GAP
    nim = chart(
        p,
        "HeatNim",
        (X0, y, 610, 300),
        "Net interest margin by bank and year",
        [C("Companies", "ticker"), C("Years", "fiscal_year"), M("NIM")],
        spec_heatmap("NIM", "pct", 0.01, 0.06, diverging=False),
        banks,
    )
    ci = chart(
        p,
        "HeatCi",
        (646, y, 610, 300),
        "Cost to income by bank and year",
        [C("Companies", "ticker"), C("Years", "fiscal_year"), M("Cost to Income")],
        spec_heatmap("Cost to Income", "pct", 0.25, 0.7, diverging=False),
        banks,
    )
    y += 300 + GAP

    y = section(
        p,
        y,
        "Insurance and debt collection",
        "PZU and KRUK",
        "Combined ratio, Solvency II, cash EBITDA.",
    )
    (a, wa), (b, wb) = split(1, 1)
    pzu, kru = [in_filter(C("Companies", "ticker"), "PZU")], [in_filter(C("Companies", "ticker"), "KRU")]
    side = [
        chart(
            p,
            "Combined",
            (a, y, wa, 300),
            "PZU combined ratio",
            [C("Years", "fiscal_year"), M("Combined Ratio")],
            spec_single("Combined Ratio", "pct", "Combined ratio", rule=1.0),
            pzu,
        ),
        chart(
            p,
            "Solvency",
            (b, y, wb, 300),
            "PZU Solvency II ratio",
            [C("Years", "fiscal_year"), M("Solvency II Ratio")],
            spec_single("Solvency II Ratio", "pct", "Solvency II ratio", rule=1.0, bars=True),
            pzu,
        ),
    ]
    y += 300 + GAP
    side += [
        chart(
            p,
            "KruRoe",
            (a, y, wa, 300),
            "KRUK return on equity",
            [C("Years", "fiscal_year"), M("Financials ROE")],
            spec_single("Financials ROE", "pct", "ROE"),
            kru,
        ),
        chart(
            p,
            "KruLev",
            (b, y, wb, 300),
            "KRUK net debt / cash EBITDA",
            [C("Years", "fiscal_year"), M("Net Debt to Cash EBITDA")],
            spec_single("Net Debt to Cash EBITDA", "x", "Net debt / cash EBITDA", bars=True),
            kru,
        ),
    ]
    y += 300 + GAP
    heat = chart(
        p,
        "HeatRoe",
        (X0, y, CW, 320),
        "ROE by company and year, all financials",
        [C("Companies", "ticker"), C("Years", "fiscal_year"), M("Financials ROE")],
        spec_heatmap("Financials ROE", "pct", -0.2, 0.35),
        is_("Companies", "financial"),
    )
    y += 320 + GAP
    names = [
        "Financials ROE",
        "Financials ROA",
        "Cost to Income",
        "NIM",
        "Cost of Risk",
        "Loans to Deposits",
        "Tier 1 Ratio",
        "Total Capital Ratio",
        "Solvency II Ratio",
        "Combined Ratio",
        "Net Debt to Cash EBITDA",
    ]
    peers.append(
        table(
            p,
            "Table",
            (X0, y, CW, 300),
            "All financials, selected year",
            [C("Companies", "ticker"), C("Companies", "name"), C("Companies", "subtrack"), *map(M, names)],
            is_("Companies", "financial"),
            C("Companies", "ticker"),
        )
    )
    p.no_filter(s["year"], *trend, cor, nim, ci, *side, heat)
    p.no_filter(s["company"], *peers, cor, nim, ci, *side, heat)
    return p


def market() -> Page:
    p = Page("pg05Market", "Market")
    y = hero(
        p,
        "market",
        "Market · Warsaw Stock Exchange",
        "Prices, risk and momentum",
        "Yahoo Finance, dividend-adjusted.",
    )
    s = slicers(p, y, variant=False, years=False, company="all")
    y += SLICER_H + GAP
    y, _, _ = tiles(
        p,
        y,
        [
            ("Last close", "Last Close", "pln", None, "high"),
            ("YTD", "YTD Return", "pct", None, "high"),
            ("1Y", "1Y Return", "pct", None, "high"),
            ("52W high", "52W High", "pln", None, "high"),
            ("52W low", "52W Low", "pln", None, "high"),
            ("Index weight", "Index Weight", "pct", None, "high"),
        ],
        spark=False,
        h=96,
        note="Last session",
    )
    y = section(
        p,
        y,
        "Price action",
        "The selected share",
        "Drag to zoom, double-click to reset.",
    )
    chart(
        p,
        "Price",
        (X0, y, CW, 380),
        "Close price with 50- and 200-session moving averages, last three years",
        [C("Date", "Date"), M("Close Price")],
        spec_price(),
        many_rows=True,
    )
    y += 380 + GAP
    chart(
        p,
        "Drawdown",
        (X0, y, CW, 230),
        "Drawdown from the previous peak, full history",
        [C("Date", "Date"), M("Adjusted Close Price")],
        spec_drawdown(),
        many_rows=True,
    )
    y += 230 + GAP
    (a, wa), (b, wb) = split(1, 1)
    chart(
        p,
        "Monthly",
        (a, y, wa, 330),
        "Monthly returns, last six years",
        [C("Date", "Date"), M("Adjusted Close Price")],
        spec_monthly(),
        many_rows=True,
    )
    chart(
        p,
        "Histogram",
        (b, y, wb, 330),
        "Distribution of daily returns",
        [C("Date", "Date"), M("Adjusted Close Price")],
        spec_histogram(),
        many_rows=True,
    )
    y += 330 + GAP
    chart(
        p,
        "Volatility",
        (X0, y, CW, 240),
        "Rolling volatility",
        [C("Date", "Date"), M("Adjusted Close Price")],
        spec_volatility(),
        many_rows=True,
    )
    y += 240 + GAP

    y = section(
        p,
        y,
        "Whole index",
        "All twenty WIG20 shares",
        "Ignores the Company slicer.",
    )
    every = [not_blank(C("Companies", "ticker"))]
    race = chart(
        p,
        "Rebased",
        (X0, y, CW, 420),
        f"Year-to-date performance in {PRICE_YEAR}, rebased to 100",
        [C("Companies", "ticker"), C("Date", "Date"), M("Adjusted Close Price")],
        spec_rebased(),
        [*every, in_filter(C("Date", "Year"), PRICE_YEAR)],
        many_rows=True,
    )
    y += 420 + GAP
    (a, wa), (b, wb) = split(1, 1)
    rng = chart(
        p,
        "Range",
        (a, y, wa, 470),
        "Position in the 52-week range",
        [C("Companies", "ticker"), M("Last Close"), M("52W High"), M("52W Low")],
        spec_range(),
        every,
    )
    ytd = chart(
        p,
        "Ytd1y",
        (b, y, wb, 470),
        "Year to date vs one-year return",
        [C("Companies", "ticker"), M("YTD Return"), M("1Y Return")],
        spec_scatter("1Y Return", "YTD Return", "pct", "pct", "One-year return", "Year-to-date return"),
        every,
    )
    y += 470 + GAP
    (a, wa), (b, wb) = split(2, 3)
    weights = {"Group": [C("Companies", "ticker")], "Values": [M("Index Weight")]}
    labels = {
        "labels": [{"properties": {"show": lit(True)}}],
        "categoryLabels": [{"properties": {"show": lit(True)}}],
        "legend": [{"properties": {"show": lit(False)}}],
    }
    tree = native(
        p,
        "Treemap",
        "treemap",
        (a, y, wa, 420),
        "Index weights at the latest GPW snapshot",
        weights,
        labels,
        filters=every,
    )
    names = [
        "Index Weight",
        "Last Close",
        "YTD Return",
        "1Y Return",
        "52W High",
        "52W Low",
        "Last Price Date",
    ]
    t1 = table(
        p,
        "TableMarket",
        (b, y, wb, 420),
        "All WIG20 companies",
        [C("Companies", "ticker"), C("Companies", "name"), *map(M, names)],
        every,
        C("Companies", "ticker"),
    )
    p.no_filter(s["company"], race, rng, ytd, tree, t1)
    return p


# ---- report shell and theme -----------------------------------------------------------------------


def _theme() -> Json:
    def fill(hex_: str) -> Json:
        return {"solid": {"color": hex_}}

    head = {"fontColor": fill(INK), "fontSize": 10, "fontFamily": SEMIBOLD, "backColor": fill("#F3F4F6")}
    body = {
        "fontSize": 10,
        "fontColorPrimary": fill(INK),
        "backColorPrimary": fill("#FFFFFF"),
        "fontColorSecondary": fill(INK),
        "backColorSecondary": fill("#FAFAF9"),
    }
    grid = {"gridHorizontal": True, "gridHorizontalColor": fill(LINE), "gridVertical": False, "rowPadding": 4}
    page = {"color": fill("#F7F7F5"), "transparency": 0}
    return {
        "name": "WIG20 Light",
        "dataColors": [INDIGO, ORANGE, GREEN, "#0EA5E9", "#A855F7", "#F59E0B", GREY, INDIGO_L],
        "background": "#FFFFFF",
        "backgroundLight": "#F7F7F5",
        "backgroundNeutral": LINE,
        "foreground": INK,
        "foregroundNeutralSecondary": GREY,
        "foregroundNeutralTertiary": MUTED,
        "tableAccent": INDIGO,
        "good": GREEN,
        "bad": RED,
        "neutral": MUTED,
        "maximum": INDIGO,
        "center": LINE,
        "minimum": ORANGE,
        "textClasses": {
            "callout": {"fontSize": 22, "fontFace": SEMIBOLD, "color": INK},
            "title": {"fontSize": 11, "fontFace": SEMIBOLD, "color": INK},
            "header": {"fontSize": 10, "fontFace": SEMIBOLD, "color": INK},
            "label": {"fontSize": 10, "fontFace": REGULAR, "color": INK},
        },
        "visualStyles": {
            "*": {
                "*": {
                    "background": [{"show": True, "color": fill("#FFFFFF"), "transparency": 0}],
                    "border": [{"show": True, "color": fill(LINE), "radius": 12, "width": 1}],
                    "dropShadow": [
                        {
                            "show": True,
                            "preset": "Custom",
                            "angle": 90,
                            "shadowDistance": 2,
                            "shadowBlur": 10,
                            "shadowSpread": 0,
                            "transparency": 88,
                        }
                    ],
                    "padding": [{"top": 8, "bottom": 8, "left": 14, "right": 14}],
                    "title": [
                        {"fontColor": fill(INK), "fontSize": 11, "fontFamily": SEMIBOLD, "alignment": "left"}
                    ],
                }
            },
            "page": {"*": {"background": [page], "outspace": [page]}},
            "tableEx": {"*": {"columnHeaders": [head], "values": [body], "grid": [grid]}},
            "slicer": {"*": {"items": [{"fontSize": 10, "fontColor": fill(INK)}]}},
            "pageNavigator": {
                "*": {
                    "fill": [{"show": True, "fillColor": fill(INDIGO_XL)}],
                    "text": [{"fontColor": fill(INK), "fontSize": 11, "fontFamily": SEMIBOLD}],
                }
            },
        },
    }


def _report_json(heroes: list[str]) -> Json:
    version = {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"}
    images = [{"name": f"hero_{h}.jpg", "path": f"hero_{h}.jpg", "type": "Image"} for h in heroes]
    return {
        "$schema": f"{FABRIC}{DEF}report/{VERSIONS['report']}/schema.json",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": version, "type": "SharedResources"},
            "customTheme": {
                "name": "WIG20Light.json",
                "reportVersionAtImport": version,
                "type": "RegisteredResources",
            },
        },
        "publicCustomVisuals": [DENEB],
        "resourcePackages": [
            {
                "name": "SharedResources",
                "type": "SharedResources",
                "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}],
            },
            {
                "name": "RegisteredResources",
                "type": "RegisteredResources",
                "items": [
                    {"name": "WIG20Light.json", "path": "WIG20Light.json", "type": "CustomTheme"},
                    *images,
                ],
            },
        ],
        "settings": {
            "useStylableVisualContainerHeader": True,
            "exportDataMode": "AllowSummarized",
            "defaultDrillFilterOtherVisuals": True,
            "allowChangeFilterTypes": True,
            "useEnhancedTooltips": True,
        },
        "linguisticSchemaSyncVersion": 2,
    }


def _check_defaults() -> None:
    curated = ROOT / "data" / "curated"
    if not (curated / "companies.parquet").exists():  # CI has no refreshed data
        return
    import pyarrow.parquet as pq

    names = set(pq.read_table(curated / "companies.parquet", columns=["name"]).column(0).to_pylist())
    assert set(DEFAULT_COMPANY.values()) <= names, "a default company is not in companies.parquet"
    last = pq.read_table(curated / "meta_refresh.parquet", columns=["last_fiscal_year"]).column(0).to_pylist()
    if last != [DEFAULT_YEAR]:
        print(f"warning: DEFAULT_YEAR is {DEFAULT_YEAR}, data says {last}", file=sys.stderr)


def build(report: Path = REPORT, with_market: bool = False) -> None:
    """Public report (default): no Market page and no index weights or YTD returns, because the repo does not ship
    exchange data. with_market=True writes the full local report (open_powerbi_local.ps1 builds it into powerbi/.local)."""
    _check_defaults()
    pages = [cover(with_market), overview(with_market), corporates(), returns(), financials()]
    pages += [market()] if with_market else []
    d = report / "definition"
    shutil.rmtree(d / "pages", ignore_errors=True)
    dump(
        d / "version.json", {"$schema": f"{FABRIC}{DEF}versionMetadata/1.0.0/schema.json", "version": "2.0.0"}
    )
    heroes = [h for h in HEROES if with_market or h != "market"]
    dump(d / "report.json", _report_json(heroes))
    dump(
        d / "pages" / "pages.json",
        {
            "$schema": f"{FABRIC}{DEF}pagesMetadata/{VERSIONS['pagesMetadata']}/schema.json",
            "pageOrder": [p.name for p in pages],
            "activePageName": pages[0].name,
        },
    )
    for p in pages:
        p.write(d / "pages")
    res = report / "StaticResources" / "RegisteredResources"
    dump(res / "WIG20Light.json", _theme())
    for h in heroes:
        src = ASSETS / f"hero_{h}.jpg"
        assert src.exists(), f"missing {src}: run uv run --with pillow python scripts/make_heroes.py"
        shutil.copyfile(src, res / src.name)
    print(f"{len(pages)} pages, {sum(len(p.visuals) for p in pages)} visuals -> {d}")


# ---- schema validation ----------------------------------------------------------------------------


def _fetch(rel: str) -> Path:
    path = SCHEMAS / rel
    if not path.exists():
        with urllib.request.urlopen(
            RAW + rel, timeout=30
        ) as r:  # fixed https host; the content is only parsed as JSON
            data = r.read()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return path


def _published(rel: str) -> str:
    """shortcut: Desktop is ahead of the published schemas; use the newest published minor."""
    m = re.fullmatch(r"(.*/\d+)\.(\d+)(\.0/schema\.json)", rel)
    assert m, rel
    for minor in range(int(m[2]), -1, -1):
        try:
            _fetch(f"{m[1]}.{minor}{m[3]}")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        else:
            return f"{m[1]}.{minor}{m[3]}"
    raise FileNotFoundError(rel)


def validate() -> int:
    import jsonschema
    from referencing import Registry, Resource
    from referencing.jsonschema import DRAFT7

    def retrieve(uri: str) -> Any:
        contents = json.loads(_fetch(uri.removeprefix(FABRIC)).read_text(encoding="utf-8"))
        return Resource.from_contents(contents, default_specification=DRAFT7)

    registry = Registry(retrieve=retrieve)  # type: ignore[call-arg]  # attrs field, untyped in stubs
    files = sorted((REPORT / "definition").rglob("*.json"))
    errors = 0
    for f in files:
        doc = json.loads(f.read_text(encoding="utf-8"))
        used = _published(doc["$schema"].removeprefix(FABRIC))
        if used != doc["$schema"].removeprefix(FABRIC):
            for key in NEWER_THAN_PUBLISHED:
                doc.pop(key, None)
        doc["$schema"] = FABRIC + used  # the published schemas pin $schema with const
        schema = json.loads(_fetch(used).read_text(encoding="utf-8"))
        for e in jsonschema.Draft7Validator(schema, registry=registry).iter_errors(doc):
            errors += 1
            print(f"{f.relative_to(REPORT)}: /{'/'.join(map(str, e.absolute_path))}: {e.message[:200]}")
    print(f"{len(files)} files validated against the schemas, {errors} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    if "--validate" in sys.argv:
        sys.exit(validate())
    # --market --out DIR: full local report with the Market page (needs local prices); default: the tracked public report
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else REPORT
    build(out, with_market="--market" in sys.argv)
