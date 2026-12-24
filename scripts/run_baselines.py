"""Harder baselines: risk parity and hierarchical risk parity, with 1, 2, 3 and 5 year lookbacks.

    python scripts/run_baselines.py --prices data/prices.csv

Writes to results/:
    baselines.csv        one row per strategy, risk measure, lookback, rebalance month and sample
    baseline_tests.csv   differences from the fix and from equal weight, with 95% intervals

Prices begin in January 2005, so a 5-year lookback cannot decide anything before December 2009.
Hence two samples: "from 2008" (1, 2 and 3 years) and "from 2010" (all four, on the same dates).
"""
import argparse
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")   # one thread per worker process
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from lowrisk import metrics, strategies
from lowrisk.backtest import Result, run
from lowrisk.data import load_prices, rebalance_dates
from lowrisk.risk import estimate
from run_experiments import crashed_weight

LOOKBACKS = (1, 2, 3, 5)
ROWS_PER_YEAR = 225   # a year has about 252 trading days; one stock's prices only begin in April 2005
STRATEGIES = {"equal_weight": strategies.equal_weight, "inverse_vol": strategies.inverse_vol,
              "risk_parity": strategies.risk_parity, "hrp": strategies.hierarchical_risk_parity,
              "min_risk_20": strategies.optimized(20, None), "min_risk_all": strategies.optimized(None, None)}
# These two never look at the covariance matrix, so the choice of risk measure cannot matter.
PORTFOLIOS = [("equal_weight", "log"), ("inverse_vol", "log"),
              *product(("risk_parity", "hrp", "min_risk_20", "min_risk_all"), ("net", "log"))]
FIX = ("min_risk_20", "log")


def first_year(month, sample):
    """Same dates as run_experiments.py for "from 2008"; two years later for "from 2010"."""
    return {"from 2008": 2007, "from 2010": 2009}[sample] + (month != 12)


def since(result, date):
    """The same backtest as if the money went in on `date`, one of its rebalance dates."""
    turnover = result.turnover.loc[date:].copy()
    turnover.iloc[0] = 1.0                       # buying in from cash
    daily = result.daily.loc[date:]
    return Result(result.weights.loc[date:], result.periods[result.periods.index > date], turnover,
                  daily / daily.iloc[0])


def score(prices, result):
    return {**metrics.summary(result),
            "realized_vol": metrics.monthly_returns(result).std() * np.sqrt(12),
            "wealth_10bps": (1 + result.net_periods(10)).prod(),
            "max_crashed_weight": crashed_weight(prices, result).max(),
            "largest_position": result.weights.max().max()}


def job(prices_path, task):
    (strategy, risk), lookback, month = task
    prices = load_prices(prices_path)
    samples = ["from 2010"] if lookback == 5 else ["from 2008", "from 2010"]
    dates = rebalance_dates(prices, first_year(month, samples[0]), 2025, month)
    estimator = partial(estimate, risk=risk, lookback_years=lookback, min_rows=ROWS_PER_YEAR * lookback)
    full = run(prices, dates, estimator, STRATEGIES[strategy])
    late = rebalance_dates(prices, first_year(month, "from 2010"), 2025, month)[0]
    results = {s: full if s == samples[0] else since(full, late) for s in samples}
    rows = [{"sample": s, "strategy": strategy, "risk": risk, "lookback": lookback, "month": month,
             **score(prices, r)} for s, r in results.items()]
    return rows, {(s, strategy, risk, lookback, month): metrics.monthly_returns(r) for s, r in results.items()}


def compare(monthly):
    """December versions: is each one calmer than the fix, or better paid for its risk than equal weight?"""
    rows = []
    for (sample, strategy, risk, lookback, month), r in monthly.items():
        if month != 12 or strategy == "equal_weight":
            continue
        fix = monthly[(sample, *FIX, lookback, 12)]
        equal = monthly[(sample, "equal_weight", "log", lookback, 12)]
        for test, d in [("volatility minus fix", metrics.vol_difference(r, fix)),
                        ("volatility minus equal weight", metrics.vol_difference(r, equal)),
                        ("Sharpe minus equal weight", metrics.sharpe_difference(r, equal))]:
            if test == "volatility minus fix" and (strategy, risk) == FIX:
                continue
            rows.append({"sample": sample, "strategy": strategy, "risk": risk, "lookback": lookback, "test": test,
                         **{c: d[c] for c in ("difference", "low", "high")}})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", default="data/prices.csv")
    ap.add_argument("--out", default="results")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(exist_ok=True)

    tasks = list(product(PORTFOLIOS, LOOKBACKS, range(1, 13)))
    rows, monthly = [], {}
    with ProcessPoolExecutor(args.workers) as pool:
        for i, (r, m) in enumerate(pool.map(partial(job, args.prices), tasks), 1):
            rows += r; monthly.update(m)
            print(f"{i}/{len(tasks)}", flush=True)
    pd.DataFrame(rows).sort_values("sample", kind="stable").to_csv(out / "baselines.csv", index=False)
    compare(monthly).to_csv(out / "baseline_tests.csv", index=False)


if __name__ == "__main__":
    main()
