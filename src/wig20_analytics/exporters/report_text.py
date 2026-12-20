"""Report text: parse ``report_text/<lang>.md`` into blocks and check it against the facts.

Format (one block per paragraph, blocks separated by a blank line):
    front matter between ``---`` lines: ``key: value`` labels (title, subtitle, ...)
    ``# ``, ``## ``, ``### ``     headings (numbered by the builder)
    ``- ``                        bullet (consecutive lines form one list)
    ``> ``                        key-takeaway callout
    ``~ ``                        small note under a figure or table
    ``[[figure:<id>]] <caption>``  chart;  ``[[table:<id>]] <caption>``  table
    ``[[kpis]]``  KPI tiles;  ``[[pagebreak]]``
    anything else                 body paragraph; ``**bold**`` inline; ``{fact_key}`` placeholders
"""

import re
from dataclasses import dataclass
from pathlib import Path

TEXT_DIR = Path(__file__).with_name("report_text")
LANGS = ("en", "pl")
FRONT_KEYS = (
    "title", "subtitle", "eyebrow", "author", "author_links", "date_line", "disclaimer_title", "disclaimer",
    "toc", "figure", "table", "source", "source_default", "header", "page",
)  # fmt: skip
PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")
DIRECTIVE = re.compile(r"^\[\[(figure|table):([a-z0-9_]+)\]\]\s*(.*)$")
# Digits allowed outside placeholders: years, standard names and fixed terms (no hand-typed figures).
ALLOWED_DIGITS = re.compile(
    r"\b(?:19|20)\d\d\b|IFRS\s?16|MSSF\s?16|IAS\s?17|MSR\s?17|WIG20(?:TR)?|ETFBW20TR|Tier\s?1|CET1|"
    r"\b10Y\b|\bQ[1-4]\b|\b365\b|Solvency\s?II|10-(?:year|letni\w*)|\b5-year\b|5-letni\w*|Z''|github\.com/[\w-]+"
)


@dataclass(frozen=True)
class Block:
    kind: str  # h1 h2 h3 p bullet callout note figure table kpis pagebreak
    text: str = ""
    ref: str = ""


def read_text(lang: str, text_dir: Path = TEXT_DIR) -> tuple[dict[str, str], list[Block]]:
    raw = (text_dir / f"{lang}.md").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    _, front, body = raw.split("---\n", 2)
    meta = {}
    for line in front.strip().splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta, parse(body)


def parse(body: str) -> list[Block]:
    blocks: list[Block] = []
    for chunk in re.split(r"\n\s*\n", body.strip()):
        lines = [ln.strip() for ln in chunk.strip().splitlines() if ln.strip()]
        if not lines:
            continue
        first = lines[0]
        if all(ln.startswith("- ") for ln in lines):
            blocks += [Block("bullet", ln[2:].strip()) for ln in lines]
            continue
        joined = " ".join(lines)
        if m := DIRECTIVE.match(joined):
            blocks.append(Block(m[1], m[3].strip(), m[2]))
        elif joined == "[[kpis]]":
            blocks.append(Block("kpis"))
        elif joined == "[[pagebreak]]":
            blocks.append(Block("pagebreak"))
        elif first.startswith("### "):
            blocks.append(Block("h3", joined[4:].strip()))
        elif first.startswith("## "):
            blocks.append(Block("h2", joined[3:].strip()))
        elif first.startswith("# "):
            blocks.append(Block("h1", joined[2:].strip()))
        elif first.startswith("> "):
            blocks.append(Block("callout", " ".join(ln.removeprefix("> ").removeprefix(">") for ln in lines)))
        elif first.startswith("~ "):
            blocks.append(Block("note", joined[2:].strip()))
        else:
            blocks.append(Block("p", joined))
    return blocks


def structure(blocks: list[Block]) -> list[tuple[str, str]]:
    """The skeleton both languages must share: headings by level, figures, tables, KPI tiles."""
    return [(b.kind, b.ref) for b in blocks if b.kind in ("h1", "h2", "figure", "table", "kpis")]


def problems(
    meta: dict[str, str], blocks: list[Block], fact_keys: set[str], figures: set[str], tables: set[str]
) -> list[str]:
    out = [f"front matter misses '{k}'" for k in FRONT_KEYS if k not in meta]
    texts = list(meta.values()) + [b.text for b in blocks]
    for text in texts:
        out += [f"unknown fact {{{k}}}" for k in PLACEHOLDER.findall(text) if k not in fact_keys]
        stripped = ALLOWED_DIGITS.sub("", PLACEHOLDER.sub("", text))
        if re.search(r"\d", stripped):
            out.append(f"hand-typed digits in: {text[:90]!r}")
    for kind, known in (("figure", figures), ("table", tables)):
        used = [b.ref for b in blocks if b.kind == kind]
        out += [f"unknown {kind} '{r}'" for r in used if r not in known]
        out += [f"{kind} '{r}' used {used.count(r)} times" for r in set(used) if used.count(r) > 1]
        out += [f"{kind} '{r}' never used" for r in known - set(used)]
        out += [f"{kind} '{b.ref}' has no caption" for b in blocks if b.kind == kind and not b.text]
    return out


REPORT_TABLES = frozenset(
    [
        "market_table",
        "corp_table",
        "ifrs16_table",
        "dupont_table",
        "wacc_table",
        "bank_table",
        "nonbank_table",
        "ew_table",
        "assumptions_table",
        "formulas_table",
        "dq_table",
        "appendix_la_table",
    ]
)


def check(text_dir: Path = TEXT_DIR) -> list[str]:
    """All problems in both languages, plus any difference in their skeletons."""
    from wig20_analytics.exporters.report_charts import CHARTS
    from wig20_analytics.exporters.report_facts import build_facts, load_tables

    keys = set(build_facts(load_tables()))
    out: list[str] = []
    skeletons: dict[str, list[tuple[str, str]]] = {}
    for lang in LANGS:
        meta, blocks = read_text(lang, text_dir)
        out += [f"[{lang}] {p}" for p in problems(meta, blocks, keys, set(CHARTS), set(REPORT_TABLES))]
        skeletons[lang] = structure(blocks)
    en, pl = skeletons["en"], skeletons["pl"]
    if en != pl:
        i = next((i for i, (a, b) in enumerate(zip(en, pl, strict=False)) if a != b), min(len(en), len(pl)))
        out.append(f"EN and PL skeletons differ at item {i}: {en[i : i + 1]} vs {pl[i : i + 1]}")
    return out


if __name__ == "__main__":
    found = check()
    print("\n".join(found) or "OK: both texts pass")
    raise SystemExit(1 if found else 0)
