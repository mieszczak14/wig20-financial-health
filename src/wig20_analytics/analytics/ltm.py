"""LTM (last twelve months) for 4 headline items: revenue, EBITDA, net income, net debt."""

import pandas as pd

FLOW_ITEMS = ["revenue", "operating_profit", "depreciation_amortisation", "net_income_parent"]
LTM_COLUMNS = ["ticker", "period_end", "revenue", "ebitda", "net_income_parent", "net_debt", "method"]


def ltm(fundamentals: pd.DataFrame, quarterly: pd.DataFrame) -> pd.DataFrame:
    """LTM = last full FY + current YTD - prior-year YTD (flows); net debt at the interim period end.

    fundamentals: long table (ticker, fiscal_year, item, value_pln_m). quarterly: seed already translated
    to PLN (value_pln_m); companies whose latest seed period is a full FY ('FY<yyyy>') use it directly.
    """
    if quarterly.empty:
        return pd.DataFrame(columns=LTM_COLUMNS)
    nan = float("nan")
    fy = {
        (str(t), int(y), str(i)): float(v)
        for t, y, i, v in zip(
            fundamentals["ticker"],
            fundamentals["fiscal_year"],
            fundamentals["item"],
            fundamentals["value_pln_m"],
            strict=True,
        )
    }
    rows = []
    for ticker, g in quarterly.groupby("ticker"):
        q = {
            (str(p), str(i)): float(v)
            for p, i, v in zip(g["period"], g["item"], g["value_pln_m"], strict=True)
        }
        latest = g.sort_values(["period_end", "period"]).iloc[-1]  # by date, not by label
        cur, cur_end = str(latest["period"]), latest["period_end"]
        if cur.startswith("FY"):
            method = "full_fiscal_year"
            vals = {i: q.get((cur, i), nan) for i in FLOW_ITEMS}
        else:
            method = "fy_plus_ytd_minus_prior_ytd"
            year = int(cur[3:])
            vals = {
                i: fy.get((str(ticker), year - 1, i), nan)
                + q.get((cur, i), nan)
                - q.get((f"YTD{year - 1}", i), nan)
                for i in FLOW_ITEMS
            }
        debt = q.get((cur, "borrowings"), nan) + q.get((cur, "lease_liabilities"), 0.0)
        if debt != debt:  # NaN: issuer shows loans and leases on one line
            debt = q.get((cur, "debt_incl_leases"), nan)
        rows.append(
            {
                "ticker": ticker,
                "period_end": cur_end,
                "revenue": vals["revenue"],
                "ebitda": vals["operating_profit"] + vals["depreciation_amortisation"],
                "net_income_parent": vals["net_income_parent"],
                "net_debt": debt - q.get((cur, "cash"), nan),
                "method": method,
            }
        )
    return pd.DataFrame(rows, columns=LTM_COLUMNS)
