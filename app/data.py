"""Load the precomputed results and turn them into the small tables the page shows. No solving here."""
from pathlib import Path

import pandas as pd

RESULTS = Path(__file__).resolve().parents[1] / "results"
CRASH = -0.5   # "crashed" = down more than 50% over the past 12 months


def series_name(risk, k, target):
    return f"{risk}_{k}_{target}"


def load_trap():
    """Every stock at the end of 2008, ranked from safest (1) under both measures."""
    d = pd.read_csv(RESULTS / "risk_2008.csv")
    d["textbook_rank"] = d.net_sd.rank().astype(int)
    d["fix_rank"] = d.log_vol.rank().astype(int)
    d["group"] = (d.past_year < CRASH).map({True: "Fell more than 50% in 2008", False: "Other stocks"})
    return d


def weight_on(risk, ticker, date):
    """Share of the published 20-stock minimum-risk portfolio in one stock. Unheld stocks have no column."""
    w = pd.read_csv(RESULTS / f"weights_{risk}.csv", index_col=0)
    return w.loc[date, ticker] if ticker in w else 0.0


def short_history():
    """Largest share ever held in crashed stocks when the published portfolios see one year of prices, not two."""
    b = pd.read_csv(RESULTS / "baselines.csv")
    b = b[(b["sample"] == "from 2008") & (b.strategy == "min_risk_20") & (b.lookback == 1) & (b.month == 12)]
    return b.set_index("risk").max_crashed_weight


def yearly_cost(cost_bps):
    """Growth per year lost to trading costs, by strategy: December start, yearly trading, no turnover limit."""
    t = pd.read_csv(RESULTS / "trading.csv")
    t = t[(t.month == 12) & (t.schedule == "yearly") & t.limit.isna()]
    growth = t.pivot(index="strategy", columns="cost_bps", values="growth_per_year")
    return growth[0] - growth[cost_bps]


def load_values(month):
    return pd.read_csv(RESULTS / "dashboard" / f"values_{month:02d}.csv.gz", index_col=0, parse_dates=True)


def load_holdings():
    return pd.read_csv(RESULTS / "dashboard" / "holdings.csv.gz")


def load_summary():
    return pd.read_csv(RESULTS / "dashboard" / "summary.csv")


def pick(table, month, risk, k, target):
    """Rows for one strategy. Equal weight is stored as risk="equal", k=0, target="none"."""
    return table[(table.month == month) & (table.risk == risk) & (table.k == k) & (table.target == target)]


def scoreboard(summary):
    """(settings, how many had smaller swings, how many ended richer) against equal weight, same start month."""
    s = summary[summary.risk != "equal"]
    equal = summary[summary.risk == "equal"].set_index("month")
    return (len(s), int((s.realized_vol < s.month.map(equal.realized_vol)).sum()),
            int((s.final_value > s.month.map(equal.final_value)).sum()))


def growth_and_drawdown(values, column, label):
    """Week-end points for drawing. Drawdowns are measured against daily peaks, before thinning."""
    v = values[[column, "equal"]].set_axis([label, "Equal weight"], axis=1)
    parts = []
    for table, what in [(v, "value"), (v / v.cummax() - 1, "drawdown")]:
        weekly = pd.concat([table.iloc[:1], table.resample("W-FRI").last(), table.iloc[-1:]])
        weekly.index = weekly.index.where(weekly.index <= table.index[-1], table.index[-1])
        weekly = weekly[~weekly.index.duplicated(keep="last")].dropna()
        parts.append(weekly.rename_axis("date").reset_index().melt("date", var_name="portfolio", value_name=what))
    return parts


def load_alpha():
    """Yearly return the known styles do not explain, 2008 to 2025, with 95% intervals."""
    d = pd.read_csv(RESULTS / "factor_attribution.csv")
    return d[(d["sample"] == "2008-2025") & (d.model == "six factors")].set_index("portfolio")
