"""Map raw iXBRL facts to the canonical line items in data/seed/canonical_items.csv."""

import pandas as pd

DEFAULT_PREFIX = "ifrs-full"
CANONICAL_COLUMNS = ["period_end", "item", "value", "currency", "concept"]
# Costs that cannot be negative. Some issuers (e.g. Pekao) tag expenses with a minus sign against the
# taxonomy's balance attribute, so these are stored as absolute values.
NON_NEGATIVE = {
    "interest_expense", "operating_expenses", "finance_costs", "capex", "lease_principal_paid",
    "interest_paid", "depreciation_amortisation",
}  # fmt: skip
IS_COSTS = {"interest_expense", "finance_costs", "operating_expenses"}  # signal for negative-cost filers


def fiscal_year_of(period_end: pd.Series) -> pd.Series:
    """Calendar year holding most months of a 12-month fiscal year (LPP Feb-Jan -> start year)."""
    year = period_end.dt.year
    result: pd.Series = year.where(period_end.dt.month >= 6, year - 1)
    return result


def parse_expression(expr: str) -> list[list[tuple[str, float]]]:
    """'A+-B;C;0' -> [[('ifrs-full:A', 1), ('ifrs-full:B', -1)], [('ifrs-full:C', 1)], [('0', 1)]].

    Alternatives are tried in order and the first fully resolved one wins. A term starting with '-'
    is subtracted; '0' is a constant for items an issuer does not report because they are nil.
    """
    alternatives = []
    for alt in str(expr).split(";"):
        terms = []
        for raw in (t.strip() for t in alt.split("+")):
            if not raw:
                continue
            sign, name = (-1.0, raw[1:].strip()) if raw.startswith("-") else (1.0, raw)
            terms.append((name if ":" in name or name == "0" else f"{DEFAULT_PREFIX}:{name}", sign))
        if terms:
            alternatives.append(terms)
    return alternatives


def map_facts(facts: pd.DataFrame, items: pd.DataFrame, overrides: pd.DataFrame) -> pd.DataFrame:
    """Canonical values (in report-currency units) for every fiscal year end found in one filing.

    `overrides` (ticker-specific rows of concept_overrides.csv) replace the default expression of an item.
    Only non-dimensional monetary facts are used, so segment/equity-component breakdowns never leak in.
    """
    monetary = facts[~facts["has_dimensions"] & facts["unit"].astype(str).str.fullmatch(r"iso4217:[A-Z]{3}")]
    if monetary.empty:
        raise ValueError("no non-dimensional monetary facts")
    # Polish reports add 'selected data' in EUR; the reporting currency is the one most facts use.
    unit = str(monetary["unit"].value_counts().index[0])
    base = monetary[monetary["unit"] == unit]
    currency = unit.split(":")[1]
    is_duration = base["period_type"] == "duration"
    annual = is_duration & (base["period_end"] - base["period_start"]).dt.days.between(330, 400)
    flag = ""
    if not annual.any():
        # issuer error (Grupa Kety FY2020-21): annual contexts tagged as 1-31 December; accept durations
        # that end on a balance-sheet date and mark the source so the fix stays visible downstream
        annual = is_duration & base["period_end"].isin(base.loc[~is_duration, "period_end"])
        flag = " [period-start-fix]"
    usable = base[~is_duration | annual]
    lookup: dict[tuple[str, str, pd.Timestamp], float] = {
        (c, t, pd.Timestamp(e)): float(v)
        for c, t, e, v in zip(
            usable["concept"], usable["period_type"], usable["period_end"], usable["value"], strict=True
        )
    }
    override_map = dict(zip(overrides["item"], overrides["concepts"], strict=True))
    rows = []
    for period_end in sorted(
        pd.Timestamp(x) for x in usable.loc[annual[usable.index], "period_end"].unique()
    ):
        for item, period_type, expr in zip(
            items["item"], items["period_type"], items["concepts"], strict=True
        ):
            for alt in parse_expression(override_map.get(item, expr)):
                values = [0.0 if c == "0" else lookup.get((c, period_type, period_end)) for c, _ in alt]
                if all(v is not None for v in values):
                    total = sum(sign * v for (_, sign), v in zip(alt, values, strict=True) if v is not None)
                    label = "+".join(("-" if sign < 0 else "") + c for c, sign in alt) + flag
                    rows.append((period_end, item, total, currency, label))
                    break
    return normalize_signs(pd.DataFrame(rows, columns=CANONICAL_COLUMNS))


def normalize_signs(df: pd.DataFrame) -> pd.DataFrame:
    """Canonical sign convention: costs positive.

    A filing that tags income-statement expenses as negative numbers (Pekao) is detected from its
    interest expense, finance costs or operating expenses; only then are income tax and the credit
    impairment charge flipped. Tax is never derived from PBT - net income, because discontinued
    operations sit between the two.
    """
    out = df.copy()
    is_costs = out["item"].isin(IS_COSTS)
    negative_cost_filing = bool((out.loc[is_costs, "value"] < 0).any())
    costs = out["item"].isin(NON_NEGATIVE)
    out.loc[costs, "value"] = out.loc[costs, "value"].abs()
    if negative_cost_filing:
        out.loc[out["item"].isin(["credit_impairment", "income_tax"]), "value"] *= -1
    return out
