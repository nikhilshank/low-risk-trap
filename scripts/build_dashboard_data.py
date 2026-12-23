"""Precompute everything the dashboard's strategy explorer shows, so the app never solves anything.

    python scripts/build_dashboard_data.py --prices data/prices.csv

Writes to results/dashboard/:
    values_01.csv.gz ... values_12.csv.gz   daily value of $1, one file per rebalance month
    holdings.csv.gz                         weights at each rebalance, and which stocks had crashed
    summary.csv                             headline numbers and the 2008, 2020 and 2022 results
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
from lowrisk.backtest import run
from lowrisk.data import load_prices, rebalance_dates
from lowrisk.risk import estimate
from run_experiments import CRASH

# Return floor, in units of the unlimited minimum-risk portfolio's own risk. See strategies.optimized.
TARGETS = {"none": None, "low": 0.0, "medium": 0.5, "high": 1.0}
STOCKS = (5, 10, 20)
CRISES = (2008, 2020, 2022)
EQUAL = ("equal", 0, "none")


def first_year(month):
    """Start in 2007 so the whole of 2008 is covered. January and February have too little price
    history before their 2007 date, so they start in 2008."""
    return 2008 if month <= 2 else 2007


def name(risk, k, target):
    return "equal" if risk == "equal" else f"{risk}_{k}_{target}"


def holdings(prices, weights):
    """One row per stock held, flagged if it was down more than 50% over the past 12 months."""
    rows = []
    for date, w in weights.iterrows():
        past = prices.loc[:date]
        year_ago = past.loc[:date - pd.DateOffset(years=1)].iloc[-1]
        change = past.iloc[-1] / year_ago - 1
        rows += [(date.date(), t, round(x, 4), bool(change[t] < CRASH)) for t, x in w[w > 1e-4].items()]
    return pd.DataFrame(rows, columns=["date", "ticker", "weight", "crashed"])


def job(prices_path, task):
    month, (risk, k, target) = task
    prices = load_prices(prices_path)
    dates = rebalance_dates(prices, first_year(month), 2025, month)
    if risk == "equal":
        res = run(prices, dates, partial(estimate, risk="log"), strategies.equal_weight)
    else:
        res = run(prices, dates, partial(estimate, risk=risk), strategies.optimized(k, TARGETS[target]))
    row = {"month": month, "risk": risk, "k": k, "target": target,
           "start": dates[0].date(), "end": dates[-1].date(), "final_value": res.daily.iloc[-1],
           "realized_vol": metrics.monthly_returns(res).std() * np.sqrt(12),
           "max_drawdown": metrics.max_drawdown(res.daily)}
    for year in CRISES:
        row[f"return_{year}"], row[f"worst_fall_{year}"] = metrics.year_stats(res.daily, year)
    held = None
    if risk != "equal":
        held = holdings(prices, res.weights)
        for col, x in zip(("month", "risk", "k", "target"), (month, risk, k, target)):
            held.insert(0, col, x)
    return row, res.daily.rename(name(risk, k, target)), held


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", default="data/prices.csv")
    ap.add_argument("--out", default="results/dashboard")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)

    portfolios = [EQUAL, *product(("net", "log"), STOCKS, TARGETS)]
    tasks = list(product(range(1, 13), portfolios))
    rows, values, held = [], {}, []
    with ProcessPoolExecutor(args.workers) as pool:
        for i, (row, daily, h) in enumerate(pool.map(partial(job, args.prices), tasks), 1):
            rows.append(row); values.setdefault(row["month"], []).append(daily)
            if h is not None:
                held.append(h)
            print(f"{i}/{len(tasks)}", flush=True)

    gz = {"method": "gzip", "mtime": 0}   # no timestamp, so identical results give identical files
    pd.DataFrame(rows).to_csv(out / "summary.csv", index=False)
    pd.concat(held).to_csv(out / "holdings.csv.gz", index=False, compression=gz)
    for month, series in values.items():
        pd.concat(series, axis=1).to_csv(out / f"values_{month:02d}.csv.gz", index_label="date",
                                        float_format="%.5g", compression=gz)


if __name__ == "__main__":
    main()
