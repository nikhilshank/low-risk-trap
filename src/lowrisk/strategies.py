"""Every strategy is a function: Inputs -> weights. That is all the backtest needs to know."""
import numpy as np

from . import optimize
from .optimize import cardinality, equal_selection, min_variance


def _equal_on(n, idx):
    w = np.zeros(n); w[idx] = 1 / len(idx)
    return w


def equal_weight(inp):
    return np.full(len(inp.mu), 1 / len(inp.mu))


def inverse_vol(inp):
    w = 1 / inp.log_vol
    return w / w.sum()


def risk_parity(inp):
    return optimize.risk_parity(inp.cov)


def hierarchical_risk_parity(inp):
    return optimize.hierarchical_risk_parity(inp.cov)


def top_sharpe(k):
    return lambda inp: _equal_on(len(inp.mu), np.argsort(-inp.mu / np.sqrt(np.diag(inp.cov)))[:k])


def low_risk(drop):
    def f(inp):
        sd = np.sqrt(np.diag(inp.cov))
        return _equal_on(len(sd), np.flatnonzero(sd <= np.quantile(sd, 1 - drop)))
    return f


def optimized(k=None, c=0.0, equal=False):
    """Minimize risk subject to expected return >= R_mv + c * sigma_mv, where mv is the
    unlimited minimum-variance portfolio at that date. c=None drops the return floor."""
    def f(inp):
        x = min_variance(inp.cov)
        if k is None and c in (None, 0.0):
            return x
        target = None if c is None else x @ inp.mu + c * np.sqrt(x @ inp.cov @ x)
        if k is None:
            return min_variance(inp.cov, inp.mu, target)
        return (equal_selection if equal else cardinality)(inp.cov, inp.mu, k, target)
    return f
