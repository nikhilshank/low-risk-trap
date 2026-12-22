"""Draw the README figures from results/*.csv:  python scripts/make_figures.py"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import PercentFormatter

R = Path("results")
BLUE, ORANGE, GREY, INK, MUTED = "#257de0", "#f47230", "#c2c2c2", "#191919", "#666666"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                     "axes.edgecolor": GREY, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#e7e7e7", "grid.linewidth": .8, "axes.axisbelow": True})


def finish(fig, title, subtitle, name):
    fig.text(.02, .965, title, fontsize=13.5, weight="bold", va="top")
    fig.text(.02, .905, subtitle, fontsize=10, color=MUTED, va="top")
    fig.savefig(R / name, dpi=160, facecolor="white")
    plt.close(fig)


def trap():
    d = pd.read_csv(R / "risk_2008.csv", index_col=0)
    crashed = d.past_year < -.5
    fig, ax = plt.subplots(figsize=(8.6, 5.4))
    fig.subplots_adjust(left=.09, right=.97, top=.8, bottom=.12)
    for mask, color, label in [(~crashed, BLUE, "Other stocks"), (crashed, ORANGE, "Fell more than 50% in 2008")]:
        ax.scatter(d.log_vol[mask], d.net_sd[mask], s=34, color=color, edgecolor="white", lw=.7, label=label)
    for t, dx, dy in [("STX", 12, -14), ("AMD", 12, -14), ("JNJ", -30, -12)]:
        if t in d.index:
            ax.annotate(t, (d.log_vol[t], d.net_sd[t]), xytext=(dx, dy), textcoords="offset points",
                        weight="bold", arrowprops=dict(arrowstyle="-", color=MUTED, lw=.8))
    ax.set_xlim(.15, d.log_vol.max() + .05); ax.set_ylim(0, d.net_sd.max() + .1)
    ax.xaxis.set_major_formatter(PercentFormatter(1, 0)); ax.yaxis.set_major_formatter(PercentFormatter(1, 0))
    ax.set_xlabel("Volatility of log returns (how much the stock really moves)")
    ax.set_ylabel("Std. dev. of annual net return")
    ax.legend(frameon=False, loc="upper left")
    finish(fig, "A textbook risk measure calls crashed stocks safe",
           "Each dot is a stock on Dec 31, 2008. Seagate (STX) had just lost 82%, yet the vertical axis rates it about as safe as JNJ.",
           "trap.png")


def start_months():
    d = pd.read_csv(R / "start_month.csv")
    d = d[d.strategy == "optimized_weights"].pivot(index="month", columns="risk", values="realized_vol")
    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    y = np.arange(12)[::-1]
    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    fig.subplots_adjust(left=.08, right=.97, top=.8, bottom=.12)
    ax.hlines(y, d.log, d.net, color=GREY, lw=2, zorder=1)
    ax.scatter(d.net, y, s=70, color=ORANGE, label="Net-return risk", zorder=2)
    ax.scatter(d.log, y, s=70, color=BLUE, label="Log-return risk (the fix)", zorder=2)
    ax.set_yticks(y, names); ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(PercentFormatter(1, 0))
    ax.set_xlabel("Realized volatility, annualized from monthly returns")
    ax.legend(frameon=False, loc="lower right")
    wins = int((d.log < d.net).sum())
    finish(fig, f"The fix lowered realized risk in {wins} of 12 start months",
           "Same 20-stock minimum-risk strategy, rebalanced once a year, by the month it rebalances in.", "start_months.png")


def wealth():
    d = pd.read_csv(R / "daily_value.csv", index_col=0, parse_dates=True)
    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    fig.subplots_adjust(left=.08, right=.8, top=.8, bottom=.09)
    for c, color, dy in [("Equal weight", MUTED, 8), ("Net-return risk", ORANGE, -8), ("Log-return risk", BLUE, 0)]:
        ax.plot(d.index, d[c], color=color, lw=1.8)
        ax.annotate(f"{c}\n${d[c].iloc[-1]:.2f}", (d.index[-1], d[c].iloc[-1]), xytext=(8, dy),
                    textcoords="offset points", va="center", annotation_clip=False, fontsize=9.5)
    ax.set_yscale("log"); ax.set_yticks([.5, 1, 2, 5, 10], ["$0.50", "$1", "$2", "$5", "$10"]); ax.minorticks_off()
    ax.set_xlim(d.index[0], d.index[-1])
    finish(fig, "Less risk, not more money",
           "Growth of $1, 2008 to 2025, log scale. Both minimum-risk versions hold at most 20 stocks. Before costs.", "wealth.png")


if __name__ == "__main__":
    trap(); start_months(); wealth()
