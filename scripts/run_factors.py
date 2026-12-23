"""Factor attribution of the committed backtests:  python scripts/run_factors.py

Reads results/daily_value.csv and data/factors.csv, writes results/factor_attribution.csv.
"""
import pandas as pd

from lowrisk.factors import FACTORS, attribute, load_factors


def main():
    value = pd.read_csv("results/daily_value.csv", index_col=0, parse_dates=True)
    monthly = value.resample("ME").last().pct_change().dropna()
    factors = load_factors("data/factors.csv")
    trap, fix, equal = (monthly[c] for c in ["Net-return risk", "Log-return risk", "Equal weight"])
    rf = factors["RF"].reindex(monthly.index)
    # A difference of two portfolios needs no risk-free rate: it cancels.
    series = {"Net-return risk": trap - rf, "Log-return risk": fix - rf, "Equal weight": equal - rf,
              "Net minus log": trap - fix, "Log minus equal weight": fix - equal}
    rows = []
    for name, r in series.items():
        for sample, x in [("2008-2025", r), ("without 2009", r[r.index.year != 2009])]:
            for model, names in [("market only", ["Mkt-RF"]), ("six factors", FACTORS)]:
                rows.append({"portfolio": name, "sample": sample, "model": model, **attribute(x, factors, names)})
    table = pd.DataFrame(rows)
    table.to_csv("results/factor_attribution.csv", index=False)
    print(table.round(3).T.to_string())


if __name__ == "__main__":
    main()
