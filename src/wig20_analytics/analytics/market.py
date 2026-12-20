"""Market layer: betas and a per-ticker price summary from daily prices."""

import pandas as pd

MIN_WEEKS_FOR_BETA = 104


def weekly_beta(prices: pd.DataFrame, market_symbol: str, as_of: pd.Timestamp, years: int = 5) -> pd.Series:
    """Beta of weekly (Friday) adjusted-close returns vs the market index over `years` to `as_of`.
    Tickers with fewer than MIN_WEEKS_FOR_BETA overlapping weeks get NaN."""
    p = prices[(prices["date"] > as_of - pd.DateOffset(years=years)) & (prices["date"] <= as_of)]
    weekly = p.pivot_table(index="date", columns="symbol", values="adj_close").resample("W-FRI").last()
    rets = weekly.pct_change(fill_method=None)
    if market_symbol not in rets.columns:
        raise ValueError(f"market index {market_symbol} missing from prices")
    mkt = rets[market_symbol]
    out = {}
    for sym in rets.columns.drop(market_symbol):
        pair = pd.concat([rets[sym], mkt], axis=1).dropna()
        out[sym] = (
            pair.iloc[:, 0].cov(pair.iloc[:, 1]) / pair.iloc[:, 1].var()
            if len(pair) >= MIN_WEEKS_FOR_BETA
            else float("nan")
        )
    return pd.Series(out, name="beta", dtype=float)


def price_summary(prices: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Last close, YTD and 1Y total return (adjusted close), 52-week high/low per symbol."""
    rows = []
    for sym, g in prices[prices["date"] <= as_of].sort_values("date").groupby("symbol"):
        last = g.iloc[-1]
        prior_year = g[g["date"] < pd.Timestamp(year=last["date"].year, month=1, day=1)]
        year_ago = g[g["date"] <= last["date"] - pd.DateOffset(years=1)]
        window = g[g["date"] > last["date"] - pd.DateOffset(years=1)]
        rows.append(
            {
                "symbol": sym,
                "last_date": last["date"],
                "last_close": float(last["close"]),
                "return_ytd": float(last["adj_close"] / prior_year["adj_close"].iloc[-1] - 1)
                if len(prior_year)
                else None,
                "return_1y": float(last["adj_close"] / year_ago["adj_close"].iloc[-1] - 1)
                if len(year_ago)
                else None,
                "high_52w": float(window["close"].max()),
                "low_52w": float(window["close"].min()),
            }
        )
    return pd.DataFrame(rows)
