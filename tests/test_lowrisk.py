"""Run with: pytest. Uses made-up prices, so no data download is needed."""
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from lowrisk import metrics, strategies
from lowrisk.backtest import limit_trades, run
from lowrisk.data import check_prices, rebalance_dates
from lowrisk.optimize import cardinality, equal_selection, hierarchical_risk_parity, min_variance, risk_parity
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


@pytest.mark.parametrize("seed", range(5))
def test_risk_parity_shares_risk_equally(seed):
    cov, _ = random_problem(seed, 30)
    w = risk_parity(cov)
    assert w.sum() == pytest.approx(1) and w.min() > 0
    assert w * (cov @ w) / (w @ cov @ w) == pytest.approx(np.full(30, 1 / 30))


def test_risk_parity_is_inverse_volatility_when_correlations_are_equal():
    sd = np.array([.1, .2, .4])
    cov = np.outer(sd, sd) * (.3 + .7 * np.eye(3))
    assert risk_parity(cov) == pytest.approx(1 / sd / (1 / sd).sum())


def test_hrp_by_hand():
    """Two pairs of near-twins, given in shuffled order. The tree must reunite the pairs; then the
    first split is between pairs and the second is within each pair."""
    sd = np.array([.1, .3, .2, .3])                  # stocks 0 and 2 are one pair, 1 and 3 the other
    corr = np.eye(4)
    corr[0, 2] = corr[2, 0] = corr[1, 3] = corr[3, 1] = .9
    cov = corr * np.outer(sd, sd)
    # Pair (0, 2): weights .8/.2, variance .64*.01 + .04*.04 + 2*.16*.9*.02 = .01376.
    # Pair (1, 3): weights .5/.5, variance .09 * (1 + .9) / 2 = .0855.
    first = .0855 / (.0855 + .01376)
    assert hierarchical_risk_parity(cov) == pytest.approx([.8 * first, .5 * (1 - first), .2 * first, .5 * (1 - first)])


def test_hrp_is_inverse_variance_when_nothing_is_correlated():
    var = np.array([.01, .04, .09, .02, .05])
    assert hierarchical_risk_parity(np.diag(var)) == pytest.approx(1 / var / (1 / var).sum())


def test_parity_methods_fall_for_the_trap_too(prices):
    """Same daily volatility, but S0 has crashed. Only the net measure hands it extra money."""
    p = prices.copy()
    p["S0"] = prices["S5"] * np.exp(-0.004 * np.arange(len(p)))
    for method in (strategies.risk_parity, strategies.hierarchical_risk_parity):
        net, log = (method(estimate(p, "2008-12-31", r)) for r in ("net", "log"))
        assert net[0] > 1.5 * log[0]


def test_backtest_accounting(prices):
    dates = rebalance_dates(prices, 2007, 2010)
    res = run(prices, dates, estimate, strategies.equal_weight)
    by_hand = (prices.loc[dates[1]] / prices.loc[dates[0]] - 1).mean()
    assert res.periods.iloc[0] == pytest.approx(by_hand)
    assert res.daily.iloc[-1] == pytest.approx((1 + res.periods).prod())
    assert res.turnover.iloc[0] == pytest.approx(1)          # buying in from cash
    assert res.turnover.iloc[1:].max() < 1                   # later years only trade the drift
    assert (res.net_periods(10) < res.periods).all()


def test_quarterly_dates(prices):
    yearly = rebalance_dates(prices, 2007, 2010, 11)
    quarterly = rebalance_dates(prices, 2007, 2010, 11, every=3)
    assert [(d.year, d.month) for d in quarterly[:3]] == [(2007, 11), (2008, 2), (2008, 5)]
    assert quarterly[::4] == yearly                          # same start, same end, three extra dates a year
    assert all(prices.index[prices.index > d][0].month != d.month for d in quarterly)   # last trading day


def test_limit_trades_by_hand():
    held, target = np.array([.5, .5, 0]), np.array([0, .5, .5])   # wants to trade 1.0
    assert limit_trades(target, held, .4) == pytest.approx([.3, .5, .2])
    assert limit_trades(target, held, 1.0) == pytest.approx(target)


def test_turnover_limit_holds_after_the_first_purchase(prices):
    dates = rebalance_dates(prices, 2007, 2008, every=3)
    args = prices, dates, estimate, strategies.optimized(3, None)
    free, capped, loose = run(*args), run(*args, max_turnover=.05), run(*args, max_turnover=2)
    assert free.turnover.iloc[1:].max() > .05                # so the limit has something to do
    assert capped.turnover.iloc[0] == pytest.approx(1)
    assert capped.turnover.iloc[1:].max() <= .05 + 1e-9
    assert np.allclose(capped.weights.sum(axis=1), 1) and capped.weights.min().min() >= 0
    pd.testing.assert_series_equal(loose.daily, free.daily)  # selling everything and rebuying is a turnover of 2


def test_daily_value_after_costs(prices):
    dates = rebalance_dates(prices, 2007, 2010, every=3)
    res = run(prices, dates, estimate, strategies.optimized(3, None))
    pd.testing.assert_series_equal(res.net_daily(0), res.daily)
    net = res.net_daily(25)
    assert net.iloc[-1] == pytest.approx((1 + res.net_periods(25)).prod())
    # Buying $1 of stock at 25 basis points costs $0.0025, and it shows the day after the purchase.
    assert net.iloc[0] == 1 and net.iloc[1] == pytest.approx(res.daily.iloc[1] * .9975)
    ratio = (net / res.daily).loc[dates[1]:]                 # second rebalance: nothing yet, then its own cost
    assert ratio.iloc[0] == pytest.approx(.9975)
    assert ratio.iloc[1] == pytest.approx(.9975 * (1 - res.turnover.iloc[1] * .0025))


def test_estimator_only_receives_past_prices(prices):
    seen = []

    def spy(p, date):
        seen.append(p.index.max() <= date)
        return estimate(p, date)
    run(prices, rebalance_dates(prices, 2007, 2010), spy, strategies.equal_weight)
    assert seen and all(seen)


def test_longer_lookback_still_sees_only_the_past_and_uses_more_of_it(prices):
    date = pd.Timestamp("2008-12-31")
    old, future = prices.copy(), prices.copy()
    old.loc[:"2006-06-30"] *= np.linspace(1, 3, len(old.loc[:"2006-06-30"]))[:, None]
    future.loc[future.index > date] *= 7
    for years in (1, 2, 3):
        def est(p):
            return estimate(p, date, "log", years, 225 * years).cov
        assert np.array_equal(est(prices), est(future))
        assert np.array_equal(est(prices), est(old)) == (years < 3)   # only 3 years reaches back to mid-2006


def test_identical_series_have_no_gap():
    r = pd.Series(np.random.default_rng(0).normal(.01, .04, 120))
    for test in (metrics.sharpe_difference, metrics.vol_difference):
        d = test(r, r)
        assert d["difference"] == d["low"] == d["high"] == 0


def test_vol_difference_finds_a_real_gap():
    rng = np.random.default_rng(0)
    d = metrics.vol_difference(pd.Series(rng.normal(0, .06, 240)), pd.Series(rng.normal(0, .03, 240)))
    assert d["low"] > 0 and d["difference"] == pytest.approx(.03 * np.sqrt(12), rel=.15)


def test_trading_targets_ignore_the_future_and_replay_exactly(prices, monkeypatch):
    """run_trading.py solves each date once and reuses it. That must change nothing."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import run_trading
    for name, risk in [("trap", "net"), ("fix", "log")]:      # 20 of 12 made-up stocks is impossible, so hold 3
        monkeypatch.setitem(run_trading.STRATEGIES, name, (risk, strategies.optimized(3, None)))
    dates = rebalance_dates(prices, 2007, 2008, every=3)
    future = prices.copy()
    future.loc[future.index > dates[2]] *= np.linspace(.1, 5, prices.shape[1])
    a, b = run_trading.solve(prices, dates[2]), run_trading.solve(future, dates[2])
    assert all(np.array_equal(a[name], b[name]) for name in run_trading.STRATEGIES)

    targets = {d: run_trading.solve(prices, d)["hrp"] for d in dates[:-1]}
    direct = run(prices, dates, lambda p, d: estimate(p, d, "log"), strategies.hierarchical_risk_parity, .1)
    pd.testing.assert_series_equal(run_trading.replay(prices, dates, targets, .1).daily, direct.daily)
