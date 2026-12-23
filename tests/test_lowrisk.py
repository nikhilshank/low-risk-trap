"""Run with: pytest. Uses made-up prices, so no data download is needed."""
from itertools import combinations

import numpy as np
import pandas as pd
import pytest

from lowrisk import metrics, strategies
from lowrisk.backtest import run
from lowrisk.data import check_prices, rebalance_dates
from lowrisk.optimize import cardinality, equal_selection, min_variance
from lowrisk.risk import estimate


@pytest.fixture(scope="module")
def prices():
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2005-01-03", "2010-12-31")
    n = 12
    market = rng.normal(0.0003, 0.008, (len(days), 1))
    r = market + rng.normal(0, np.linspace(0.006, 0.02, n), (len(days), n))
    return pd.DataFrame(100 * np.exp(r.cumsum(0)), index=days, columns=[f"S{i}" for i in range(n)])


def random_problem(seed, n=10):
    rng = np.random.default_rng(seed)
    A = rng.normal(size=(n, 2 * n)) * rng.uniform(.5, 2, (n, 1))
    return A @ A.T / (2 * n) + .3, rng.normal(.1, .1, n)


def test_check_prices_finds_planted_problems(prices):
    """Clean prices raise nothing; each planted fault is found once, on the right day."""
    assert check_prices(prices).empty
    bad = prices.copy()
    d = bad.index
    bad.loc[d[:50], "S0"] = np.nan                 # late listing: not a problem
    bad.loc[d[100], "S0"] = np.nan                 # gap
    bad.loc[d[200], "S1"] = 0.0                    # nonpositive
    bad.loc[d[300]:, "S2"] *= 0.4                  # one-day 60% fall, like a spin-off
    bad.loc[d[400]:d[420], "S3"] = bad.loc[d[400], "S3"]   # 20 days unchanged
    bad["S4"] = np.nan                             # no prices
    found = check_prices(bad)
    expected = {("S0", d[100], "gap"), ("S1", d[200], "nonpositive"), ("S1", d[200], "drop"),  # 0 is a -100% day
                ("S2", d[300], "drop"),
                ("S3", d[420], "flat"), ("S4", pd.NaT, "empty")}
    assert set(zip(found.ticker, found.date, found.problem)) == expected


def test_no_lookahead(prices):
    """Scrambling every price after the decision date must not change the inputs."""
    date = pd.Timestamp("2008-12-31")
    future = prices.copy()
    future.loc[future.index > date] *= np.random.default_rng(0).uniform(.1, 10, future.loc[future.index > date].shape)
    for risk in ("net", "log"):
        a, b = estimate(prices, date, risk), estimate(future, date, risk)
        assert np.array_equal(a.mu, b.mu) and np.array_equal(a.cov, b.cov)


def test_closed_form_matches_simulation(prices):
    date = pd.Timestamp("2008-12-31")
    net, log = estimate(prices, date, "net"), estimate(prices, date, "log")
    m = np.log1p(net.mu) - np.diag(log.cov) / 2
    g = np.exp(np.random.default_rng(0).multivariate_normal(m, log.cov, 400_000))
    assert np.allclose(g.mean(0) - 1, net.mu, atol=5e-3)
    assert np.allclose(np.cov(g.T), net.cov, rtol=.05, atol=5e-4)


def test_the_trap(prices):
    """Same daily volatility, very different drift: only the net measure calls the crasher safer."""
    p = prices.copy()
    t = np.arange(len(p))
    p["S0"] = prices["S5"] * np.exp(-0.004 * t)
    net = estimate(p, "2008-12-31", "net").cov
    log = estimate(p, "2008-12-31", "log").cov
    assert net[0, 0] < .3 * net[5, 5]
    assert log[0, 0] == pytest.approx(log[5, 5], rel=.02)


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("use_target", [False, True])
def test_swap_search_finds_the_true_optimum(seed, use_target):
    """On small problems we can check every possible portfolio."""
    cov, mu = random_problem(seed)
    k = 3
    target = np.quantile(mu, .7) if use_target else None
    sets = [np.array(s) for s in combinations(range(len(mu)), k)]

    equal = min(cov[np.ix_(s, s)].sum() / k**2 for s in sets if target is None or mu[s].mean() >= target)
    w = equal_selection(cov, mu, k, target)
    assert w @ cov @ w == pytest.approx(equal, rel=1e-6)

    best = np.inf
    for s in sets:
        if target is None or mu[s].max() >= target:
            x = min_variance(cov[np.ix_(s, s)], mu[s], target)
            best = min(best, x @ cov[np.ix_(s, s)] @ x)
    w = cardinality(cov, mu, k, target)
    assert w @ cov @ w == pytest.approx(best, rel=1e-5)
    assert (w > 1e-8).sum() <= k
    if target is not None:
        assert w @ mu >= target - 1e-5


def test_optimizing_weights_never_adds_risk():
    for seed in range(5):
        cov, mu = random_problem(seed, 30)
        a, b = cardinality(cov, mu, 5), equal_selection(cov, mu, 5)
        assert a @ cov @ a <= b @ cov @ b + 1e-9


def test_backtest_accounting(prices):
    dates = rebalance_dates(prices, 2007, 2010)
    res = run(prices, dates, estimate, strategies.equal_weight)
    by_hand = (prices.loc[dates[1]] / prices.loc[dates[0]] - 1).mean()
    assert res.periods.iloc[0] == pytest.approx(by_hand)
    assert res.daily.iloc[-1] == pytest.approx((1 + res.periods).prod())
    assert res.turnover.iloc[0] == pytest.approx(1)          # buying in from cash
    assert res.turnover.iloc[1:].max() < 1                   # later years only trade the drift
    assert (res.net_periods(10) < res.periods).all()


def test_estimator_only_receives_past_prices(prices):
    seen = []

    def spy(p, date):
        seen.append(p.index.max() <= date)
        return estimate(p, date)
    run(prices, rebalance_dates(prices, 2007, 2010), spy, strategies.equal_weight)
    assert seen and all(seen)


def test_identical_series_have_no_sharpe_gap():
    r = pd.Series(np.random.default_rng(0).normal(.01, .04, 120))
    d = metrics.sharpe_difference(r, r)
    assert d["difference"] == d["low"] == d["high"] == 0
