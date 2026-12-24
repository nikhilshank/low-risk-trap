"""Prices and rebalance dates."""
import numpy as np
import pandas as pd


def check_prices(prices, max_drop=0.5, max_flat=10):
    """Flag prices a person should look at. One row per problem: ticker, date, problem, value.

    - empty: no prices at all
    - nonpositive: a price at or below zero
    - gap: a missing price after the stock's first price
    - drop: a one-day fall bigger than max_drop. Most are real crashes, but an unadjusted spin-off
      looks the same, so each needs checking by hand. Smaller spin-offs pass under the threshold.
    - flat: the longest run of unchanged prices, if longer than max_flat days (a stale feed)
    """
    rows = []
    for ticker, s in prices.items():
        if s.isna().all():
            rows.append((ticker, pd.NaT, "empty", np.nan))
            continue
        s = s.loc[s.first_valid_index():]
        rows += [(ticker, d, "nonpositive", s[d]) for d in s.index[s <= 0]]
        rows += [(ticker, d, "gap", np.nan) for d in s.index[s.isna()]]
        r = s.pct_change(fill_method=None)
        rows += [(ticker, d, "drop", r[d]) for d in r.index[r < -max_drop]]
        same = s.diff().eq(0)
        run = same.groupby((~same).cumsum()).cumsum()
        if run.max() > max_flat:
            rows.append((ticker, run.idxmax(), "flat", run.max()))
    return pd.DataFrame(rows, columns=["ticker", "date", "problem", "value"])


def load_prices(path):
    """CSV of daily adjusted closes: first column is the date, one column per ticker."""
    prices = pd.read_csv(path, index_col=0, parse_dates=True).sort_index()
    if prices.index.has_duplicates:
        raise ValueError("duplicate dates in price file")
    return prices


def load_sectors(path):
    """CSV with columns ticker, sector."""
    return pd.read_csv(path).set_index("ticker")["sector"]


def rebalance_dates(prices, first_year=2007, last_year=2025, month=12, every=12):
    """Last trading day of `month` in first_year, then of every `every`-th month (12 = yearly, 3 = quarterly),
    up to `month` in last_year. The final date only closes the last holding period."""
    idx = prices.index
    dates = []
    for m in range(first_year * 12 + month - 1, last_year * 12 + month, every):   # months counted from year 0
        days = idx[(idx.year == m // 12) & (idx.month == m % 12 + 1)]
        if len(days):
            dates.append(days[-1])
    return dates
