# The low-risk trap

**Ask an optimizer for the safest stock portfolio and it may hand you stocks that just crashed. This project shows why, fixes it, and measures what the fix is worth.**

![Risk measures on Dec 31, 2008](results/trap.png)

At the end of 2008, Seagate had just lost 82% of its value. A standard mean-variance optimizer, told only to minimize risk, put 15% of the portfolio in it.

## Why it happens

Mean-variance models often measure risk as the variance of annual net returns. If a stock grows by a random factor G over the year, that variance is

$$\mathrm{Var}(G_i) = \mathbb{E}[G_i]^2\,\left(e^{\sigma_i^2} - 1\right)$$

The first term is the problem. After a crash, the estimated growth E[G] is tiny, so the variance is tiny too. Seagate's log-return volatility ranked 252nd of 393 stocks. By this measure it ranked 17th safest.

The fix is to minimize the covariance of log returns, which has no such term.

## What I found

18 annual rebalances, 2008 to 2025, 393 US stocks, at most 20 held, no return target:

| | Net-return risk | Log-return risk (fix) | Equal weight, all 393 |
|---|---|---|---|
| Realized volatility (monthly, annualized) | 13.9% | **12.0%** | 16.6% |
| Most ever held in crashed stocks* | 23% | **0%** | 24% |
| Worst year | -18.6% | -16.2% | -32.8% |
| Sharpe ratio (annual returns, zero risk-free rate) | 0.64 | 0.93 | 0.87 |
| Final value of $1 | $8.29 | $5.70 | **$10.75** |

*Stocks down more than 50% over the past 12 months, at a rebalance date.

**It is not a lucky start date.** The strategy trades once a year, so I reran it for every possible rebalance month. The fix lowered realized volatility in 12 of 12.

![Realized volatility by rebalance month](results/start_months.png)

**It lowers risk. It does not beat the market.** The trap made money in 2009, because crashed stocks rebounded: +90% against +18% for the fix. That was an accident, not low risk. Remove 2009 and the two versions have nearly the same annual volatility. I also tested 50 optimized settings against equal weight, and none had a Sharpe ratio I could distinguish from it (95% block-bootstrap intervals).

**A return target hides the problem.** Requiring a higher expected return already screens out crashed stocks, so the fix matters most for true minimum-risk portfolios.

![Growth of $1](results/wealth.png)

## How it works

- **Scenarios without simulation.** Lognormal annual moments have a closed form, so there is no Monte Carlo noise. Covariances use Ledoit-Wolf shrinkage on two years of daily returns.
- **A license-free solver.** Holding at most 20 of 393 stocks is a mixed-integer quadratic program, and Gurobi's free license is too small for it. I use a multi-start swap search that solves the weights exactly for each stock set. On 31 instances where Gurobi hit a 30-second limit, it matched or beat Gurobi's portfolio risk every time, at about 1.5 seconds each on one core. That check used the original project's inputs, so it is not reproducible from this repo. Backtests use fewer restarts for speed. It does not prove optimality; a Gurobi backend is included for that.
- **Tests that matter.** Scrambling future prices leaves every decision unchanged, the solver matches brute force on small problems, and the closed-form moments match simulation.

## Run it

```bash
pip install -e ".[data,test]"
pytest
python scripts/download_prices.py
python scripts/run_experiments.py     # writes results/*.csv
python scripts/make_figures.py
```

## Limits

- **Survivorship bias.** The universe is stocks in the S&P 500 today. Companies that failed are missing, which flatters every strategy, and rebounds from crashes most of all.
- **Few independent observations.** 18 years contains one 2008. The effect is largest right after that crash.
- **Costs are simple.** Results are before costs. At 10 basis points per dollar traded, final value drops 2 to 3% for the optimized portfolios.
- **Prices.** The committed results use a fixed file of daily adjusted closes. The download script rebuilds a similar universe from public data, so your numbers will differ slightly.

## Background

This grew out of a group course project at Northwestern with Bill Chen and Marco Hartono, which compared simple rules with k-stock optimization models. This repo is a from-scratch rebuild. The solver, the risk-measure analysis and the robustness tests are new.
