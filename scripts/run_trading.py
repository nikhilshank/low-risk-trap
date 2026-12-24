"""Realistic trading: quarterly rebalancing, a turnover limit, and costs of 5, 10 and 25 basis points.

    python scripts/run_trading.py --prices data/prices.csv

Writes to results/:
    trading.csv         one row per strategy, schedule, turnover limit, start month and cost
    trading_tests.csv   December versions: differences with 95% intervals

Turnover is the sum of |trades|: selling a stock and buying another with the money counts twice.
A cost of 10 basis points takes $0.001 from the portfolio for every $1 traded. The first purchase is
charged too; selling everything at the end is not.

What would be interesting, written before the first run:
  1. Quarterly trading makes the fix clearly calmer than yearly trading (interval below zero). Then the
     extra trading buys something. If not, trading more often is only a cost.
  2. Costs change the order of the five portfolios. I doubt it. The fix trades about 111% a year, so even
     25 basis points should take roughly 0.3% a year, and quarterly trading perhaps twice that.
  3. The turnover limit protects the trap by accident, because it cannot buy many crashed stocks at once.
     Or it hurts, because it cannot sell what has crashed since. Either would say something about the trap.
  Dull but likely: costs shave every portfolio a little, and nothing beats equal weight.
The main limit, 50% a year, was also fixed before the run; 100% is there to see if the choice matters.
"""
import argparse
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")   # one thread per worker process
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from lowrisk import metrics, strategies
from lowrisk.backtest import run
from lowrisk.data import load_prices, rebalance_dates
from lowrisk.risk import estimate
from run_experiments import crashed_weight

STRATEGIES = {"trap": ("net", strategies.optimized(20, None)), "fix": ("log", strategies.optimized(20, None)),
              "hrp": ("log", strategies.hierarchical_risk_parity), "risk_parity": ("log", strategies.risk_parity),
              "equal_weight": ("log", strategies.equal_weight)}
SCHEDULES = {"yearly": 12, "quarterly": 3}      # months between rebalances
LIMITS = (None, 0.5, 1.0)                       # most turnover allowed per year
COSTS = (0, 5, 10, 25)                          # basis points per dollar traded
cached_prices = lru_cache(load_prices)          # each worker process reads the file once


def solve(prices, date):
    """The portfolio each strategy wants on one date. It does not depend on what is already held,
    so every schedule, limit and cost can share it."""
    past = prices.loc[:date]
    inputs = {risk: estimate(past, date, risk) for risk in ("net", "log")}
    return {name: strategy(inputs[risk]) for name, (risk, strategy) in STRATEGIES.items()}


def solve_job(prices_path, date):
    return solve(cached_prices(prices_path), date)


def replay(prices, dates, targets, max_turnover=None):
    """Backtest portfolios that are already solved. targets: date -> weights."""
    return run(prices, dates, lambda past, date: targets[date], lambda target: target, max_turnover)


def schedule_dates(prices, month, every):
    """Same first and last dates for both schedules, and the same as run_experiments.py."""
    return rebalance_dates(prices, 2007 if month == 12 else 2008, 2025, month, every)


def score(result, cost, year_ends, trades_per_year):
    """Risk and return after costs. Yearly returns run between the yearly dates, for both schedules."""
    value = result.net_daily(cost)
    yearly = value.loc[year_ends].pct_change().dropna()
    years = len(yearly)
    monthly = metrics.monthly_returns(result, cost)
    return {"final_value": value.iloc[-1], "growth_per_year": value.iloc[-1] ** (1 / years) - 1,
            "realized_vol": monthly.std() * np.sqrt(12),
            "vol_without_2009": monthly[monthly.index.year != 2009].std() * np.sqrt(12),   # added after the first run
            "sharpe": metrics.sharpe(yearly), "worst_year": yearly.min(),
            "max_drawdown": metrics.max_drawdown(value),
            "yearly_turnover": result.turnover.iloc[1:].mean() * trades_per_year}


def compare(monthly):
    """December versions. monthly: (strategy, schedule, limit, cost) -> monthly returns after costs."""
    rows = []
    for (strategy, schedule, limit, cost), r in monthly.items():
        def add(test, function, other):
            d = function(r, monthly[other])
            rows.append({"strategy": strategy, "schedule": schedule, "limit": limit, "cost_bps": cost, "test": test,
                         **{c: d[c] for c in ("difference", "low", "high")}})
        vol, sharpe = metrics.vol_difference, metrics.sharpe_difference
        if strategy != "fix":
            add("volatility minus fix", vol, ("fix", schedule, limit, cost))
        if strategy != "equal_weight":
            add("Sharpe minus equal weight", sharpe, ("equal_weight", schedule, limit, cost))
        if schedule == "quarterly":
            add("volatility minus yearly", vol, (strategy, "yearly", limit, cost))
            add("Sharpe minus yearly", sharpe, (strategy, "yearly", limit, cost))
        if limit is not None:
            add("volatility minus no limit", vol, (strategy, schedule, None, cost))
            add("Sharpe minus no limit", sharpe, (strategy, schedule, None, cost))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", default="data/prices.csv")
    ap.add_argument("--out", default="results")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(exist_ok=True)
    prices = load_prices(args.prices)

    month_ends = rebalance_dates(prices, 2007, 2025, 12, every=1)[:-1]   # nothing is bought on the last one
    solved = {}
    with ProcessPoolExecutor(args.workers) as pool:
        for date, weights in zip(month_ends, pool.map(partial(solve_job, args.prices), month_ends)):
            solved[date] = weights
            print(f"solved {date.date()}", flush=True)

    rows, monthly = [], {}
    for strategy, month, (schedule, every), limit in product(STRATEGIES, range(1, 13), SCHEDULES.items(), LIMITS):
        dates, per_year = schedule_dates(prices, month, every), 12 // every
        targets = {d: solved[d][strategy] for d in dates[:-1]}
        result = replay(prices, dates, targets, None if limit is None else limit / per_year)
        crashed = crashed_weight(prices, result)
        shape = {"max_crashed_weight": crashed.max(), "mean_crashed_weight": crashed.mean(),
                 "most_stocks_held": (result.weights > .001).sum(axis=1).max()}   # ignores crumbs under 0.1%
        for cost in COSTS:
            rows.append({"strategy": strategy, "schedule": schedule, "limit": limit, "month": month, "cost_bps": cost,
                         **score(result, cost, schedule_dates(prices, month, 12), per_year), **shape})
            if month == 12:
                monthly[strategy, schedule, limit, cost] = metrics.monthly_returns(result, cost)
    pd.DataFrame(rows).to_csv(out / "trading.csv", index=False)
    compare(monthly).to_csv(out / "trading_tests.csv", index=False)


if __name__ == "__main__":
    main()
