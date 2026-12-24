"""Performance statistics. Sharpe ratios use a zero risk-free rate."""
import numpy as np
import pandas as pd


def sharpe(r):
    return r.mean() / r.std(ddof=1)


def max_drawdown(value):
    return (value / value.cummax() - 1).min()


def summary(result, cost_bps=0):
    r = result.net_periods(cost_bps)
    return {"mean": r.mean(), "sd": r.std(ddof=1), "sharpe": sharpe(r), "worst_year": r.min(),
            "wealth": (1 + r).prod(), "max_drawdown": max_drawdown(result.daily),
            "turnover": result.turnover.iloc[1:].mean()}


def monthly_returns(result, cost_bps=0):
    return result.net_daily(cost_bps).resample("ME").last().pct_change().dropna()


def _bootstrap(a, b, block, draws, seed):
    """(actual months, resampled months) for two portfolios. Paired circular block bootstrap:
    whole blocks of months, the same months for both."""
    x = pd.concat([a, b], axis=1).dropna().to_numpy()
    n = len(x)
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n, (draws, int(np.ceil(n / block))))
    idx = ((starts[:, :, None] + np.arange(block)) % n).reshape(draws, -1)[:, :n]
    return x, x[idx]


def sharpe_difference(a, b, block=12, draws=5000, seed=0):
    """Annualized Sharpe(a) - Sharpe(b) from monthly returns, with a 95% block-bootstrap interval."""
    x, s = _bootstrap(a, b, block, draws, seed)
    sr = s.mean(1) / s.std(1, ddof=1) * np.sqrt(12)
    d = sr[:, 0] - sr[:, 1]
    point = x.mean(0) / x.std(0, ddof=1) * np.sqrt(12)
    return {"difference": point[0] - point[1], "low": np.quantile(d, .025),
            "high": np.quantile(d, .975), "share_positive": (d > 0).mean()}


def vol_difference(a, b, block=12, draws=5000, seed=0):
    """Annualized volatility(a) - volatility(b), with the same kind of interval."""
    x, s = _bootstrap(a, b, block, draws, seed)
    sd = s.std(1, ddof=1) * np.sqrt(12)
    d = sd[:, 0] - sd[:, 1]
    point = x.std(0, ddof=1) * np.sqrt(12)
    return {"difference": point[0] - point[1], "low": np.quantile(d, .025), "high": np.quantile(d, .975)}


def year_stats(value, year):
    """(return, worst fall) in one calendar year from daily values. Starts from the last value of
    the year before, or from the first value if the portfolio began during the year."""
    before = value[value.index.year < year].iloc[-1:]
    path = pd.concat([before, value[value.index.year == year]])
    return path.iloc[-1] / path.iloc[0] - 1, max_drawdown(path)
