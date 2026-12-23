"""Factor attribution: how much of a strategy's return do well-known styles explain?

Factors only score finished backtests. No strategy ever sees them.
"""
import re

import numpy as np
import pandas as pd
from scipy import stats

FACTORS = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom"]


def parse_french(text):
    """Monthly table from one of Ken French's CSV files: percents become decimals, dates month-ends.

    The files start with notes and end with an annual table. Monthly rows are the ones that start
    with a six-digit YYYYMM; the header is the line just before the first of them.
    """
    lines = text.splitlines()
    monthly = [i for i, line in enumerate(lines) if re.match(r"\s*\d{6}\s*,", line)]
    names = [c.strip() for c in lines[monthly[0] - 1].split(",")[1:]]
    rows = [[c.strip() for c in lines[i].split(",")] for i in monthly]
    dates = pd.to_datetime([r[0] for r in rows], format="%Y%m") + pd.offsets.MonthEnd(0)
    table = pd.DataFrame([r[1:] for r in rows], index=dates, columns=names, dtype=float)
    return table.mask(table <= -99) / 100          # -99.99 and -999 mean missing


def load_factors(path):
    """data/factors.csv, as written by scripts/download_factors.py."""
    return pd.read_csv(path, index_col=0, parse_dates=True)


def newey_west(X, resid, lags):
    """Covariance of regression coefficients when the noise is uneven (some months are wilder) and
    correlated with the noise up to `lags` months earlier."""
    n, k = X.shape
    s = X * resid[:, None]
    middle = s.T @ s
    for lag in range(1, lags + 1):
        g = s[lag:].T @ s[:-lag]
        middle += (1 - lag / (lags + 1)) * (g + g.T)
    bread = np.linalg.inv(X.T @ X)
    return bread @ middle @ bread * n / (n - k)


def attribute(returns, factors, names=FACTORS, lags=None):
    """Regress monthly returns on factors. `returns` must already be in excess of the risk-free rate,
    or be the difference of two portfolios. Alpha is per year (12 x monthly) with a 95% interval."""
    f = factors[names].reindex(returns.index)
    if f.isna().any().any() or returns.isna().any():
        raise ValueError("every return month needs a return and every factor")
    n = len(returns)
    if lags is None:
        lags = int(4 * (n / 100) ** (2 / 9))       # Newey and West's rule of thumb
    X, y = np.column_stack([np.ones(n), f]), returns.to_numpy()
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    resid = y - X @ b
    se = np.sqrt(np.diag(newey_west(X, resid, lags)))
    half = stats.t.ppf(.975, n - X.shape[1]) * se[0] * 12
    return {"months": n, "alpha": 12 * b[0], "alpha_se": 12 * se[0], "alpha_low": 12 * b[0] - half,
            "alpha_high": 12 * b[0] + half, "r2": 1 - resid.var() / y.var(),
            **{f"beta_{c}": v for c, v in zip(names, b[1:])}, **{f"se_{c}": v for c, v in zip(names, se[1:])}}
