"""Run every backtest and write the tables in results/.

    python scripts/run_experiments.py --prices data/prices.csv
"""
import argparse
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")   # one thread per worker process
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from lowrisk import metrics, strategies
from lowrisk.backtest import run
from lowrisk.data import load_prices, rebalance_dates
from lowrisk.risk import estimate

CRASH = -0.5   # "crashed" = down more than 50% over the past 12 months


def crashed_weight(prices, result):
    """Share of each year's portfolio in stocks that had just crashed."""
    out = {}
    for date, w in result.weights.iterrows():
        past = prices.loc[:date]
        year_ago = past.loc[:date - pd.DateOffset(years=1)].iloc[-1]
        out[date] = w[(past.iloc[-1] / year_ago - 1) < CRASH].sum()
    return pd.Series(out)


def risk_snapshot(prices, date="2008-12-31"):
    """How risky each stock looked under both measures on one date, next to its past-year return."""
    net, log = estimate(prices, date, "net"), estimate(prices, date, "log")
    past = prices.loc[:date]
    year_ago = past.loc[:pd.Timestamp(date) - pd.DateOffset(years=1)].iloc[-1]
    return pd.DataFrame({"net_sd": np.sqrt(np.diag(net.cov)), "log_vol": net.log_vol,
                         "past_year": (past.iloc[-1] / year_ago - 1).to_numpy()}, index=net.tickers)


def build(spec):
    kind, k, c = spec
    return {"equal_weight": lambda: strategies.equal_weight, "inverse_vol": lambda: strategies.inverse_vol,
            "low_risk_25": lambda: strategies.low_risk(.25), "top_sharpe": lambda: strategies.top_sharpe(k),
            "optimized_weights": lambda: strategies.optimized(k, c),
            "equal_selection": lambda: strategies.optimized(k, c, equal=True)}[kind]()


def job(prices_path, task):
    risk, spec, month = task
    prices = load_prices(prices_path)
    # Calendar years 2008-2025. Other start months run one fewer period to stay inside the data.
    dates = rebalance_dates(prices, 2007, 2025) if month == 12 else rebalance_dates(prices, 2008, 2025, month)
    res = run(prices, dates, partial(estimate, risk=risk), build(spec))
    monthly = metrics.monthly_returns(res)
    row = {"strategy": spec[0], "k": spec[1], "c": spec[2], "risk": risk, "month": month,
           **metrics.summary(res), "realized_vol": monthly.std() * np.sqrt(12),
           "wealth_10bps": (1 + res.net_periods(10)).prod(), "sharpe_10bps": metrics.sharpe(res.net_periods(10)),
           "max_crashed_weight": crashed_weight(prices, res).max()}
    return task, row, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", default="data/prices.csv")
    ap.add_argument("--out", default="results")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(exist_ok=True)

    risk_snapshot(load_prices(args.prices)).to_csv(out / "risk_2008.csv", index_label="ticker")

    base = [("log", s, 12) for s in [("equal_weight", None, None), ("inverse_vol", None, None)]]
    base += [("net", s, 12) for s in [("low_risk_25", None, None), ("top_sharpe", 10, None)]]
    grid = [(r, (m, k, c), 12) for r in ("net", "log") for m in ("optimized_weights", "equal_selection")
            for k in (5, 10, 20) for c in (None, 0.0, 0.5, 1.0)]
    grid += [(r, ("optimized_weights", None, None), 12) for r in ("net", "log")]
    timing = [(r, ("optimized_weights", 20, None), m) for r in ("net", "log") for m in range(1, 12)]
    timing += [("log", ("equal_weight", None, None), m) for m in range(1, 12)]

    done = {}
    with ProcessPoolExecutor(args.workers) as pool:
        for i, (task, row, res) in enumerate(pool.map(partial(job, args.prices), base + grid + timing), 1):
            done[task] = (row, res)
            print(f"{i}/{len(base + grid + timing)} {task}", flush=True)

    table = pd.DataFrame([r for r, _ in done.values()])
    table[table.month == 12].drop(columns="month").to_csv(out / "backtests.csv", index=False)
    keep = (table.strategy.eq("equal_weight")) | (table.k.eq(20) & table.c.isna() & table.strategy.eq("optimized_weights"))
    table[keep].to_csv(out / "start_month.csv", index=False)

    ew = metrics.monthly_returns(done[base[0]][1])
    rows = []
    for t in grid:
        d = metrics.sharpe_difference(metrics.monthly_returns(done[t][1]), ew)
        rows.append({"risk": t[0], "strategy": t[1][0], "k": t[1][1], "c": t[1][2], **d})
    pd.DataFrame(rows).to_csv(out / "sharpe_vs_equal_weight.csv", index=False)

    key = {"Equal weight": base[0], "Net-return risk": ("net", ("optimized_weights", 20, None), 12),
           "Log-return risk": ("log", ("optimized_weights", 20, None), 12)}
    pd.DataFrame({n: done[t][1].daily for n, t in key.items()}).to_csv(out / "daily_value.csv", index_label="date")
    pd.DataFrame({n: done[t][1].periods for n, t in key.items()}).to_csv(out / "yearly_returns.csv", index_label="date")
    for n, t in list(key.items())[1:]:
        w = done[t][1].weights
        w.loc[:, w.max() > 1e-4].round(5).to_csv(out / f"weights_{t[0]}.csv", index_label="date")


if __name__ == "__main__":
    main()
