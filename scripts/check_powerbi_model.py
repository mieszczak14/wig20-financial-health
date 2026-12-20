"""Offline consistency check of the Power BI project in powerbi/ (no Desktop needed).

Checks TMDL structure, DAX column/measure references, relationship columns and types, M partitions
against the Parquet files (when data/curated exists) and the PBIR JSON. Exit code 1 on any finding.
"""

import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POWERBI = ROOT / "powerbi"
CURATED = ROOT / "data" / "curated"
SM = "WIG20.SemanticModel/definition"

Table = dict[str, dict[str, dict[str, str]]]  # kind -> name -> properties


def _name(raw: str) -> str:
    raw = raw.strip()
    return raw[1:-1] if raw.startswith("'") and raw.endswith("'") else raw


def parse_table(text: str) -> tuple[str, Table]:
    """Minimal TMDL reader: columns, measures (with DAX) and partitions of one table file."""
    lines = text.split("\n")
    name = _name(lines[0].removeprefix("table "))
    t: Table = {"column": {}, "measure": {}, "partition": {}}
    cur: dict[str, str] | None = None
    desc: list[str] = []
    i = 1
    while i < len(lines):
        ln = lines[i]
        i += 1
        if ln.startswith("\t///"):
            desc.append(ln[4:].strip())
        elif m := re.match(r"\t(column|measure|partition) (.+?)( =\s*(.*))?$", ln):
            kind, nm, _, rest = m.groups()
            cur = {"description": " ".join(desc)}
            desc = []
            t[kind][_name(nm)] = cur
            if kind == "measure" and rest == "```":
                body = []
                while lines[i].strip() != "```":
                    body.append(lines[i].strip())
                    i += 1
                i += 1
                cur["expression"] = "\n".join(body)
            elif kind == "measure" and rest == "":  # Desktop-saved form: body indented by 3 tabs, no fences
                body = []
                while i < len(lines) and (lines[i].startswith("\t\t\t") or not lines[i].strip()):
                    body.append(lines[i].strip())
                    i += 1
                cur["expression"] = "\n".join(body).strip()
            elif kind == "measure":
                cur["expression"] = rest or ""
            elif kind == "partition":
                cur["type"] = (rest or "").strip()
        elif cur is not None and (m := re.match(r"\t\t(\w+)(?:: | =\s*)(.*)$", ln)):
            key, val = m.groups()
            if key == "source":
                body = [val] if val else []
                while i < len(lines) and lines[i].startswith("\t\t\t"):
                    body.append(lines[i].strip())
                    i += 1
                val = "\n".join(body)
            cur[key] = val
        elif cur is not None and re.match(r"\t\t\w+$", ln):
            cur[ln.strip()] = "true"
    return name, t


def load_tables(powerbi: Path = POWERBI) -> dict[str, Table]:
    return dict(
        parse_table(f.read_text(encoding="utf-8")) for f in sorted((powerbi / SM / "tables").glob("*.tmdl"))
    )


def check(powerbi: Path = POWERBI, curated: Path | None = CURATED) -> list[str]:
    err: list[str] = []
    d = powerbi / SM
    tables: dict[str, Table] = {}
    for f in sorted((d / "tables").glob("*.tmdl")):
        n, t = parse_table(f.read_text(encoding="utf-8"))
        if n != f.stem:
            err.append(f"{f.name}: table is named {n}")
        tables[n] = t

    refs = set(re.findall(r"^ref table (.+)$", (d / "model.tmdl").read_text(encoding="utf-8"), re.M))
    if {_name(r) for r in refs} != set(tables):
        err.append(f"model.tmdl refs differ from tables/: {sorted({_name(r) for r in refs} ^ set(tables))}")
    expr = (d / "expressions.tmdl").read_text(encoding="utf-8")
    if not re.search(r'DataFolder = ".*[\\/]" meta', expr):
        err.append("expressions.tmdl: DataFolder must be a text parameter ending with a slash or backslash")
    if "expression ReadFile = (file as text)" not in expr:
        err.append("expressions.tmdl: ReadFile function missing")

    measures = {n for t in tables.values() for n in t["measure"]}
    tags: list[str] = []
    for tn, t in tables.items():
        for kind in ("column", "measure"):
            for n, p in t[kind].items():
                tags.append(p.get("lineageTag", ""))
                if kind == "measure":
                    where = f"{tn}[{n}]"
                    if not p.get("displayFolder") or not p.get("description"):
                        err.append(f"{where}: needs displayFolder and description")
                    text_only = "SELECTEDVALUE" in p["expression"] or p.get("dataCategory") == "ImageUrl"
                    if not p.get("formatString") and not text_only:
                        err.append(f"{where}: no formatString")
                elif "sourceColumn" not in p:
                    err.append(f"{tn}.{n}: no sourceColumn")
        for n, p in t["measure"].items():
            err += _dax_refs(f"{tn}[{n}]", tables, p["expression"], measures, True)
        for p in t["partition"].values():
            if p.get("type") == "calculated":
                err += _dax_refs(f"{tn} partition", tables, p.get("source", ""), measures, False)
            elif p.get("type") == "m":
                err += _check_m(tn, t, p.get("source", ""), curated)
    if len(tags) != len(set(tags)) or "" in tags:
        err.append("lineageTag missing or duplicated")

    err += _check_relationships(d / "relationships.tmdl", tables, curated)
    err += _check_variants(tables, curated)
    err += _check_pbir(powerbi, tables)
    return err


def _dax_refs(
    where: str, tables: dict[str, Table], dax: str, measures: set[str], unqualified: bool
) -> list[str]:
    err: list[str] = []
    dax = re.sub(r'"[^"]*"', '""', dax)
    if dax.count("(") != dax.count(")") or dax.count("{") != dax.count("}"):
        err.append(f"{where}: unbalanced brackets")
    for q1, q2, col in re.findall(r"(?:'([^']+)'|\b([A-Za-z_]\w*))\[([^\]]+)\]", dax):
        tn = q1 or q2
        if tn not in tables:
            err.append(f"{where}: unknown table {tn}")
        elif col not in tables[tn]["column"] and col not in tables[tn]["measure"]:
            err.append(f"{where}: {tn}[{col}] does not exist")
    if unqualified:
        for col in re.findall(r"(?<![\w'\]])\[([^\]]+)\]", dax):
            if col not in measures and not col.startswith("@"):  # [@x]: ADDCOLUMNS virtual column
                err.append(f"{where}: [{col}] is not a measure")
    return err


def _check_m(tn: str, t: Table, src: str, curated: Path | None) -> list[str]:
    err: list[str] = []
    code = re.sub(r'"[^"]*"', '""', src)
    if any(code.count(o) != code.count(c) for o, c in ("()", "{}", "[]")):
        err.append(f"{tn}: unbalanced brackets in M")
    if tn == "Variant":  # static #table, nothing to compare
        return err
    if tn in ("Years", "Date"):  # derived in M (number / date ranges), not a typed copy of one Parquet file
        if "ReadFile(" not in src:
            err.append(f"{tn}: partition does not read through ReadFile")
        return err
    typed = set(re.findall(r'\{"(\w+)", (?:type \w+|Int64\.Type)\}', src))
    cols = {p["sourceColumn"] for p in t["column"].values()}
    if typed != cols:
        err.append(f"{tn}: M type list and columns differ: {sorted(typed ^ cols)}")
    pq_name = re.search(r'ReadFile\("(\w+)\.parquet"\)', src)
    if not pq_name:
        err.append(f'{tn}: partition does not read ReadFile("<file>.parquet")')
    elif curated and (curated / f"{pq_name[1]}.parquet").exists():
        import pyarrow.parquet as pq  # local import: only the optional Parquet comparison needs it

        have = set(pq.read_schema(curated / f"{pq_name[1]}.parquet").names)
        if have != cols:
            err.append(f"{tn}: columns differ from {pq_name[1]}.parquet: {sorted(have ^ cols)}")
    return err


def _check_relationships(path: Path, tables: dict[str, Table], curated: Path | None) -> list[str]:
    err: list[str] = []
    seen: set[tuple[str, str]] = set()
    pattern = r"^relationship .+\n\tfromColumn: (.+)\n\ttoColumn: (.+)$"
    for block in re.findall(pattern, path.read_text("utf-8"), re.M):
        ends = []
        for end in block:
            tn, col = end.split(".", 1)
            if tn not in tables or col not in tables[tn]["column"]:
                err.append(f"relationship {block}: {end} does not exist")
                break
            ends.append((tn, col, tables[tn]["column"][col]["dataType"]))
        else:
            if ends[0][2] != ends[1][2]:
                err.append(f"relationship {block}: types {ends[0][2]} vs {ends[1][2]}")
            if block in seen:
                err.append(f"relationship {block}: duplicated")
            seen.add(block)
            one = ends[1]
            if curated and one[0] == "Companies" and (curated / "companies.parquet").exists():
                import pyarrow.parquet as pq

                vals = pq.read_table(curated / "companies.parquet", columns=[one[1]]).column(0).to_pylist()
                if len(vals) != len(set(vals)):
                    err.append(f"relationship {block}: {one[0]}.{one[1]} is not unique")
    return err


def _check_variants(tables: dict[str, Table], curated: Path | None) -> list[str]:
    if not curated or not (curated / "corporate_metrics.parquet").exists():
        return []
    import pyarrow.parquet as pq

    keys = set(re.findall(r'\{"[^"]+", "(\w+)", \d\}', tables["Variant"]["partition"]["Variant"]["source"]))
    err = []
    for f in ("corporate_metrics", "wacc"):
        found = set(pq.read_table(curated / f"{f}.parquet", columns=["variant"]).column(0).to_pylist())
        if found != keys:
            err.append(f"{f}.parquet variants {sorted(found)} differ from Variant keys {sorted(keys)}")
    return err


def field_refs(node: object, aliases: dict[str, str] | None = None) -> Iterator[tuple[str, str, str]]:
    """(kind, table, name) of each Column/Measure reference in a PBIR JSON tree; filter aliases are local."""
    if isinstance(node, list):
        for item in node:
            yield from field_refs(item, aliases)
    elif isinstance(node, dict):
        if "From" in node:
            aliases = {f["Name"]: f["Entity"] for f in node["From"]}
        for kind in ("Column", "Measure"):
            if kind in node:
                src = node[kind]["Expression"]["SourceRef"]
                yield kind, src.get("Entity") or (aliases or {})[src["Source"]], node[kind]["Property"]
        for value in node.values():
            yield from field_refs(value, aliases)


def _check_pbir(powerbi: Path, tables: dict[str, Table]) -> list[str]:
    err: list[str] = []
    for f in [*powerbi.rglob("*.json"), *powerbi.rglob("*.pbi*"), *powerbi.rglob(".platform")]:
        if f.is_file() and f.suffix not in {".abf"}:
            try:
                json.loads(f.read_text(encoding="utf-8"))
            except ValueError as e:
                err.append(f"{f.relative_to(powerbi)}: invalid JSON ({e})")
    if err:  # the structural checks below need parseable files
        return err
    pbip = json.loads((powerbi / "WIG20.pbip").read_text(encoding="utf-8"))
    if not (powerbi / pbip["artifacts"][0]["report"]["path"] / "definition.pbir").exists():
        err.append("WIG20.pbip: report path does not exist")
    pbir = json.loads((powerbi / "WIG20.Report/definition.pbir").read_text(encoding="utf-8"))
    model = powerbi / "WIG20.Report" / pbir["datasetReference"]["byPath"]["path"]
    if not (model / "definition.pbism").exists():
        err.append("definition.pbir: byPath does not point at the semantic model")
    report = json.loads((powerbi / "WIG20.Report/definition/report.json").read_text(encoding="utf-8"))
    for pkg in report.get("resourcePackages", []):  # a missing theme file breaks every visual in Desktop
        for item in pkg.get("items", []):
            if not (powerbi / "WIG20.Report/StaticResources" / pkg["name"] / item["path"]).is_file():
                err.append(f"report.json: resource {pkg['name']}/{item['path']} missing in StaticResources")
    pages = powerbi / "WIG20.Report/definition/pages"
    meta = json.loads((pages / "pages.json").read_text(encoding="utf-8"))
    for p in meta["pageOrder"]:
        page = json.loads((pages / p / "page.json").read_text(encoding="utf-8"))
        if page["name"] != p:
            err.append(f"page {p}: name {page['name']} differs from folder")
        names = set()
        for f in sorted((pages / p / "visuals").glob("*/visual.json")):
            names.add(f.parent.name)
            visual = json.loads(f.read_text(encoding="utf-8"))
            if visual["name"] != f.parent.name:
                err.append(f"{p}/{f.parent.name}: name {visual['name']} differs from folder")
            for kind, table, name in dict.fromkeys(field_refs(visual)):
                if name not in tables.get(table, {}).get(kind.lower(), {}):
                    err.append(f"{p}/{f.parent.name}: {kind} {table}[{name}] does not exist in the model")
        for i in page.get("visualInteractions", []):
            if not {i["source"], i["target"]} <= names:
                err.append(f"page {p}: interaction {i['source']} -> {i['target']} names a missing visual")
    return err


if __name__ == "__main__":
    problems = check()
    print("\n".join(problems) or "powerbi model: OK")
    sys.exit(1 if problems else 0)
