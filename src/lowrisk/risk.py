"""Turn price history into the inputs an optimizer needs: expected returns and a covariance matrix.

Daily log returns are modelled as normal with mean m and covariance S (Ledoit-Wolf shrinkage).
Over T days, log growth is normal with mean T*m and covariance T*S, so annual growth G is
lognormal and its moments are exact. No simulation is needed:

    E[G_i]        = exp(T m_i + T S_ii / 2)
    Cov(G_i, G_j) = E[G_i] E[G_j] (exp(T S_ij) - 1)

The factor E[G_i] E[G_j] is the trap. If a stock has just crashed, its estimated drift is very
negative, E[G_i] is small, and its variance shrinks with it. Measured this way a collapsing stock
looks safe. T*S, the covariance of log returns, has no such factor.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf

TRADING_DAYS = 252


@dataclass(frozen=True)
class Inputs:
    tickers: list
    mu: np.ndarray       # expected annual net return
    cov: np.ndarray      # covariance the optimizer minimizes
    log_vol: np.ndarray  # annual volatility of log returns, for reference


def estimate(prices, asof, risk="net", lookback_years=2, min_rows=480):
    """Fit on prices up to and including `asof`. risk is "net" (the trap) or "log" (the fix)."""
    asof = pd.Timestamp(asof)
    window = prices.loc[asof - pd.DateOffset(years=lookback_years):asof]
    log_ret = np.log(window / window.shift(1)).iloc[1:].dropna()
    if len(log_ret) < min_rows:
        raise ValueError(f"only {len(log_ret)} complete rows before {asof.date()}, need {min_rows}")
    m = log_ret.mean().to_numpy() * TRADING_DAYS
    S = LedoitWolf().fit(log_ret.to_numpy()).covariance_ * TRADING_DAYS
    growth = np.exp(m + np.diag(S) / 2)
    if risk == "net":
        cov = np.outer(growth, growth) * np.expm1(S)
    elif risk == "log":
        cov = S
    else:
        raise ValueError(f"risk must be 'net' or 'log', got {risk!r}")
    return Inputs(list(prices.columns), growth - 1, (cov + cov.T) / 2, np.sqrt(np.diag(S)))
