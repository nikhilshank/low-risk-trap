"""Build the two-page write-up:  python scripts/build_writeup.py

Reads results/, fills the numbers into writeup/low-risk-trap.typ, and writes to writeup/:
    low-risk-trap.pdf            the paper
    page-1.png, page-2.png       the same pages as pictures

Each function below reads one results file and returns the numbers for one part of the paper, already
formatted as text. The template prints them by name, and Typst stops with an error if a name is missing.
"""
import inspect
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import typst
from matplotlib.ticker import PercentFormatter

from lowrisk import metrics

ROOT = Path(__file__).resolve().parents[1]
RESULTS, OUT = ROOT / "results", ROOT / "writeup"
TEMPLATE = OUT / "low-risk-trap.typ"
DATE = datetime(2026, 12, 1, tzinfo=timezone.utc)   # printed as month and year; fixed, so rebuilds match
FONT = "Libertinus Serif"                           # ships inside the typst package
ORANGE, BLUE, INK, MUTED = "#f47230", "#257de0", "#191919", "#666666"   # same as the dashboard

CRASH_YEAR = 2008
REBOUND = 2009      # the year crashed stocks bounced back
CRASH = -0.5        # "crashed" = down more than 50% over the past 12 months
COST = 10           # basis points in the main results table
LOOKBACK = 2        # years of prices behind each decision
MONTHS = 12         # possible start months
LIMIT = 0.5         # turnover limit, per year
NAMES = {"trap": "Net-return risk (trap)", "fix": "Log-return risk (fix)", "hrp": "Hierarchical risk parity",
         "risk_parity": "Risk parity", "equal_weight": "Equal weight"}

DATA_START = "2005"  # set in scripts/download_prices.py
LEVEL = "95%"        # every interval in results/

# The only figures that are not in results/. They used the course's data, which is not public (see README).
# COURSE: the course's 20-stock, no-target model, run on its simulated returns for the end of 2008.
COURSE = {"course_gain": "96%", "course_stx": "17%"}
GUROBI = {"gurobi_stocks": "393", "gurobi_cases": "31", "gurobi_limit": "30", "gurobi_ours": "1.5"}


# --- numbers to text -------------------------------------------------------------------------------

def minus(text):
    return text.replace("-", "−")


def pct(x, digits=0):
    return minus(f"{x:.{digits}%}")


def points(x):
    """A difference between two percentages, in percentage points."""
    text = f"{100 * x:.1f}"
    return minus("0.0" if text == "-0.0" else text)


def interval(row):
    return f"{points(row.low)} to {points(row.high)}"


def pct_interval(low, high):
    return f"{pct(low, 1)} to {pct(high, 1)}"


def money(x):
    return f"${x:.2f}"


def verdict(wins, low):
    """Did the claim "the fix is calmer" hold? Same rule for every row of the robustness table."""
    return {2: "Yes", 1: "Partly", 0: "No"}[int(wins == MONTHS) + int(low > 0)]


# --- one function per results file -----------------------------------------------------------------

def trap_numbers():
    d = pd.read_csv(RESULTS / "risk_2008.csv", index_col=0)
    stx, jnj = d.loc["STX"], d.loc["JNJ"]
    held = {r: pd.read_csv(RESULTS / f"weights_{r}.csv", index_col=0).loc[f"{CRASH_YEAR}-12-31"].get("STX", 0.0)
            for r in ("net", "log")}
    # Var(G) = E[G]^2 (exp(sigma^2) - 1), solved for E[G].
    growth = stx.net_sd / np.sqrt(np.expm1(stx.log_vol**2))
    return {"stocks": str(len(d)), "crash": pct(-CRASH), "crash_year": str(CRASH_YEAR),
            "stx_fall": pct(-stx.past_year), "stx_growth": money(growth),
            "stx_error": f"{100 * stx.log_vol / np.sqrt(LOOKBACK):.0f}",   # of the mean yearly log return
            "stx_net": pct(stx.net_sd), "stx_log": pct(stx.log_vol),
            "jnj_net": pct(jnj.net_sd), "jnj_log": pct(jnj.log_vol),
            "stx_net_rank": f"{d.net_sd.rank()['STX']:.0f}", "stx_log_rank": f"{d.log_vol.rank()['STX']:.0f}",
            "stx_trap": pct(held["net"])}


def yearly_numbers():
    d = pd.read_csv(RESULTS / "yearly_returns.csv", index_col=0, parse_dates=True)
    trap, fix = d["Net-return risk"], d["Log-return risk"]
    rest = d.index.year != REBOUND
    return {"years": str(len(d)), "first": str(d.index[0].year), "last": str(d.index[-1].year), "rebound": str(REBOUND),
            "trap_2009": pct(trap[~rest].iloc[0]), "fix_2009": pct(fix[~rest].iloc[0]),
            "trap_no2009": money((1 + trap[rest]).prod()), "fix_no2009": money((1 + fix[rest]).prod())}


def without_2009():
    """The December gap in volatility once 2009, the rebound year, is left out."""
    value = pd.read_csv(RESULTS / "daily_value.csv", index_col=0, parse_dates=True)
    monthly = value.resample("ME").last().pct_change().dropna()
    monthly = monthly[monthly.index.year != REBOUND]
    return pd.Series(metrics.vol_difference(monthly["Net-return risk"], monthly["Log-return risk"]))


def trading():
    t = pd.read_csv(RESULTS / "trading.csv")
    tests = pd.read_csv(RESULTS / "trading_tests.csv")
    return t.assign(limit=t.limit.fillna(0)), tests.assign(limit=tests.limit.fillna(0))


def main_table():
    t, _ = trading()
    t = t[(t.month == 12) & (t.schedule == "yearly") & (t.limit == 0) & (t.cost_bps == COST)].set_index("strategy")
    return [[NAMES[s], pct(r.realized_vol, 1), f"{r.sharpe:.2f}", pct(r.worst_year), pct(r.max_drawdown),
             money(r.final_value)] for s, r in t.loc[list(NAMES)].iterrows()]


def count_wins(table, other, column="realized_vol"):
    """In how many of the 12 start months was the fix calmer than `other`?"""
    p = table.pivot(index="month", columns="strategy", values=column)
    assert len(p) == MONTHS
    return int((p["fix"] < p[other]).sum())


def trading_numbers():
    t, tests = trading()
    gaps = tests[tests.test == "volatility minus fix"].set_index(["strategy", "schedule", "limit", "cost_bps"])
    out = {}

    def add(name, other, schedule, limit, cost=COST, column="realized_vol", gap=None):
        gap = gaps.loc[(other, schedule, limit, cost)] if gap is None else gap
        wins = count_wins(t[(t.schedule == schedule) & (t.limit == limit) & (t.cost_bps == cost)], other, column)
        out.update({f"{name}_gap": points(gap.difference), f"{name}_int": interval(gap), f"{name}_wins": str(wins),
                    f"{name}_held": verdict(wins, gap.low)})

    add("months", "trap", "yearly", 0, cost=0)
    add("no2009", "trap", "yearly", 0, cost=0, column="vol_without_2009", gap=without_2009())
    for cost in (5, 10, 25):
        add(f"cost{cost}", "trap", "yearly", 0, cost)
    add("quarterly", "trap", "quarterly", 0)
    add("limit", "trap", "yearly", LIMIT)
    add("limitq", "trap", "quarterly", LIMIT)
    add("hrp", "hrp", "yearly", 0)
    add("parity", "risk_parity", "yearly", 0)
    for part in ("gap", "int", "wins"):   # the paper says the gap is the same at each cost
        assert len({out[f"cost{cost}_{part}"] for cost in (5, 10, 25)}) == 1

    p = (t[(t.schedule == "yearly") & (t.limit == 0) & (t.cost_bps == 0) & t.strategy.isin(["trap", "fix"])]
         .pivot(index="month", columns="strategy", values="realized_vol"))
    year = t[(t.month == 12) & (t.schedule == "yearly") & (t.limit == 0)]
    growth = year.pivot(index="strategy", columns="cost_bps", values="growth_per_year")
    base = year[year.cost_bps == COST].set_index("strategy")
    out.update({"cost": str(COST), "cost_example": f"{money(COST / 100)} per $100 traded",
                "months_total": str(MONTHS), "costs": "/".join(str(c) for c in sorted(t.cost_bps.unique()) if c),
                "cost_high": str(t.cost_bps.max()), "limit_size": pct(LIMIT),
                "most_held": str(base.most_stocks_held["fix"]),
                "trap_vol": pct(base.realized_vol["trap"], 1), "fix_vol": pct(base.realized_vol["fix"], 1),
                "trap_crashed": pct(base.max_crashed_weight["trap"]),
                "equal_crashed": pct(base.max_crashed_weight["equal_weight"]),
                "gap_low": points((p.trap - p.fix).min()), "gap_high": points((p.trap - p.fix).max()),
                "fix_lost": pct(growth.loc["fix", 0] - growth.loc["fix", 25], 1)})
    return out


def lookback_numbers():
    b = pd.read_csv(RESULTS / "baselines.csv")
    b = b[b.strategy == "min_risk_20"].assign(strategy=lambda d: d.risk.map({"net": "trap", "log": "fix"}))
    tests = pd.read_csv(RESULTS / "baseline_tests.csv")
    tests = tests[(tests.strategy == "min_risk_20") & (tests.risk == "net") & (tests.test == "volatility minus fix")]
    tests = tests.set_index(["sample", "lookback"])
    out = {}
    for name, sample, years in [("look1", "from 2008", 1), ("look2", "from 2008", 2), ("look3", "from 2008", 3),
                                ("look5", "from 2010", 5), ("late1", "from 2010", 1),
                                ("late2", "from 2010", 2), ("late3", "from 2010", 3)]:
        gap = tests.loc[(sample, years)]
        wins = count_wins(b[(b["sample"] == sample) & (b.lookback == years)], "trap")
        out.update({f"{name}_gap": points(gap.difference), f"{name}_int": interval(gap), f"{name}_wins": str(wins),
                    f"{name}_held": verdict(wins, gap.low), f"{name}_years": str(years)})
    one = b[(b["sample"] == "from 2008") & (b.lookback == 1) & (b.month == 12)].set_index("strategy")
    return out | {"late_start": "2010", "short_crashed": pct(one.max_crashed_weight["trap"])}


def factor_numbers():
    d = pd.read_csv(RESULTS / "factor_attribution.csv")
    d = d[d.model == "six factors"].set_index(["sample", "portfolio"])
    full, rest = d.loc["2008-2025"], d.loc["without 2009"]
    out = {"factor_months": str(full.months.iloc[0]), "fix_beta": f"{full.loc['Log-return risk', 'beta_Mkt-RF']:.2f}"}
    for name, row in [("fix", "Log-return risk"), ("equal", "Equal weight")]:
        r = full.loc[row]
        out |= {f"{name}_alpha": pct(r.alpha, 1), f"{name}_alpha_int": pct_interval(r.alpha_low, r.alpha_high)}
    r = rest.loc["Net minus log"]
    out |= {"mom_no2009": minus(f"{r.beta_Mom:.2f}"), "mom_no2009_se": f"{r.se_Mom:.2f}"}
    r = full.loc["Net minus log"]
    low, high = r.beta_Mom - 1.96 * r.se_Mom, r.beta_Mom + 1.96 * r.se_Mom
    return out | {"mom": minus(f"{r.beta_Mom:.2f}"), "mom_int": minus(f"{low:.2f} to {high:.2f}"),
                  "mom_held": "Yes" if high < 0 else "No"}


def sharpe_numbers():
    """How many Sharpe ratios can be told apart from equal weight's, in every table that tests it."""
    grid = pd.read_csv(RESULTS / "sharpe_vs_equal_weight.csv")
    others = [pd.read_csv(RESULTS / f"{f}_tests.csv").query("test == 'Sharpe minus equal weight'")
              for f in ("baseline", "trading")]
    clear = [int(((d.low > 0) | (d.high < 0)).sum()) for d in (grid, *others)]
    fix = grid[(grid.risk == "log") & (grid.strategy == "optimized_weights") & (grid.k == 20) & grid.c.isna()].iloc[0]
    return {"sharpe_tests": str(len(grid) + sum(map(len, others))),
            "sharpe_clear": str(sum(clear) or "none"), "sharpe_zero": str(sum(clear)), "fix_sharpe_gap": minus(f"{fix.difference:.2f}"),
            "fix_sharpe_int": minus(f"{fix.low:.2f} to {fix.high:.2f}")}


def bootstrap_numbers():
    """The settings the intervals were made with, read from the function that makes them."""
    settings = inspect.signature(metrics.vol_difference).parameters
    return {"draws": f"{settings['draws'].default:,}", "block": str(settings["block"].default)}


def check_words(numbers):
    """Some findings are written in words, not numbers. Stop the build if the results no longer support them."""
    t, tests = trading()
    base = t[(t.month == 12) & (t.schedule == "yearly") & (t.limit == 0) & (t.cost_bps == COST)].set_index("strategy")
    baselines = ["hrp", "risk_parity", "equal_weight"]
    quarterly = tests[(tests.strategy == "fix") & (tests.schedule == "quarterly") & (tests.limit == 0)
                      & (tests.cost_bps == COST) & (tests.test == "volatility minus yearly")].iloc[0]
    claims = {
        "the fix is the calmest": base.realized_vol.idxmin() == "fix",
        "the fix ends with the least money": base.final_value.idxmin() == "fix",
        "the fix bought no Seagate": "STX" not in pd.read_csv(RESULTS / "weights_log.csv", nrows=1),
        "the fix never held a crashed stock": base.max_crashed_weight["fix"] == 0,
        "the baselines traded less": (base.yearly_turnover[baselines] < base.yearly_turnover["fix"]).all(),
        "the two drawdowns are nearly equal": abs(base.max_drawdown["trap"] - base.max_drawdown["fix"]) < .02,
        "quarterly trading does not calm the fix": quarterly.low < 0 < quarterly.high,
        "only the five-year lookback fails": [k for k, v in numbers.items() if v == "No"] == ["look5_held"],
        "after 2010 the gap is clear only at one year":
            numbers["late1_held"] == "Yes" and numbers["late2_held"] == "Partly" and numbers["late3_held"] == "Partly",
    }
    wrong = [claim for claim, holds in claims.items() if not holds]
    if wrong:
        raise SystemExit(f"results/ no longer supports: {wrong}")


def values():
    """Every number in the paper, by name."""
    parts = [trap_numbers(), yearly_numbers(), trading_numbers(), lookback_numbers(), factor_numbers(),
             sharpe_numbers(), bootstrap_numbers(), COURSE, GUROBI, {"data_start": DATA_START, "level": LEVEL,
                                        "table": main_table(), "date": f"{DATE:%B %Y}",
                                        "orange": ORANGE, "blue": BLUE, "ink": INK, "muted": MUTED}]
    names = [k for p in parts for k in p]
    assert len(names) == len(set(names)), "two numbers share a name"
    numbers = {k: v for p in parts for k, v in p.items()}
    check_words(numbers)
    return numbers


# --- figure and pages ------------------------------------------------------------------------------

def figure():
    """Figure 1 as SVG. Text stays text, so Typst sets it in the paper's font. Crashed stocks get their own
    shape and a dark edge, so the two groups differ without color."""
    d = pd.read_csv(RESULTS / "risk_2008.csv", index_col=0)
    crashed = d.past_year < CRASH
    style = {"svg.fonttype": "none", "svg.hashsalt": "low-risk-trap", "font.size": 8.5, "text.color": INK,
             "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
             "axes.linewidth": .6, "xtick.major.width": .6, "ytick.major.width": .6,
             "axes.spines.top": False, "axes.spines.right": False}
    with plt.rc_context(style):
        fig, ax = plt.subplots(figsize=(3.45, 2.6))
        fig.subplots_adjust(left=.175, right=.99, top=.985, bottom=.155)
        ax.scatter(d.log_vol[~crashed], d.net_sd[~crashed], s=11, color=BLUE, alpha=.55, lw=0, label="Other stocks")
        ax.scatter(d.log_vol[crashed], d.net_sd[crashed], s=17, marker="^", color=ORANGE, edgecolor=INK, lw=.45,
                   label=f"Fell more than {-CRASH:.0%} in 2008")
        for ticker, name, offset in [("STX", "Seagate", (26, -13)), ("JNJ", "Johnson & Johnson", (-3, -17))]:
            ax.annotate(name, (d.log_vol[ticker], d.net_sd[ticker]), xytext=offset, textcoords="offset points",
                        weight="bold", arrowprops=dict(arrowstyle="-", color=INK, lw=.6, shrinkB=2))
        ax.set_xlim(.15, d.log_vol.max() + .04); ax.set_ylim(0, d.net_sd.max() + .06)
        ax.xaxis.set_major_formatter(PercentFormatter(1, 0)); ax.yaxis.set_major_formatter(PercentFormatter(1, 0))
        ax.set_xlabel("How much the price moves: volatility of log returns")
        ax.set_ylabel("Textbook risk: std. dev. of net return")
        ax.legend(frameon=False, loc="upper left", handletextpad=.1, borderaxespad=0)
        out = io.StringIO()
        fig.savefig(out, format="svg", metadata={"Date": None})
        plt.close(fig)
    return out.getvalue().replace("'DejaVu Sans'", f"'{FONT}'")


def compile_pages(**options):
    """Only fonts that ship with the package are allowed, so the pages look the same on every computer."""
    return typst.compile(str(TEMPLATE), root=str(OUT), ignore_system_fonts=True, font_paths=[], timestamp=DATE,
                         sys_inputs={"values": json.dumps(values()), "figure": figure()}, **options)


def main():
    pages = compile_pages(format="png", ppi=150)
    if len(pages) != 2:
        raise SystemExit(f"the paper must be exactly two pages, not {len(pages)}")
    for i, page in enumerate(pages, 1):
        (OUT / f"page-{i}.png").write_bytes(page)
    (OUT / "low-risk-trap.pdf").write_bytes(compile_pages(format="pdf"))
    print(f"wrote {OUT / 'low-risk-trap.pdf'}")


if __name__ == "__main__":
    main()
