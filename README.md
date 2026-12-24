# The low-risk trap

[![Tests](https://github.com/nikhilshank/low-risk-trap/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/nikhilshank/low-risk-trap/actions/workflows/tests.yml)

**[Open the live dashboard](https://low-risk-trap.streamlit.app)** (if it is asleep, click the wake-up button and give it a minute)

**Ask an optimizer for the safest stock portfolio and it may hand you stocks that just crashed. This project shows why, fixes it, and measures what the fix is worth.**

![Risk measures on Dec 31, 2008](results/trap.png)

At the end of 2008, Seagate had just lost 82% of its value. A standard mean-variance optimizer, told only to minimize risk, put 14% of the portfolio in it.

## Why it happens

Mean-variance models often measure risk as the variance of annual net returns. If a stock grows by a random factor G over the year, that variance is

$$\mathrm{Var}(G_i) = \mathbb{E}[G_i]^2\,\left(e^{\sigma_i^2} - 1\right)$$

The first term is the problem. After a crash, the estimated growth E[G] is tiny, so the variance is tiny too. Seagate's log-return volatility ranked 248th of 381 stocks. By this measure it ranked 15th safest.

The fix is to minimize the covariance of log returns, which has no such term.

## What I found

18 annual rebalances, 2008 to 2025, 381 US stocks, at most 20 held, no return target:

| | Net-return risk | Log-return risk (fix) | Equal weight, all 381 |
|---|---|---|---|
| Realized volatility (monthly, annualized) | 13.7% | **11.9%** | 16.5% |
| Most ever held in crashed stocks* | 24% | **0%** | 23% |
| Worst year | -20.3% | -18.7% | -32.4% |
| Sharpe ratio (annual returns, zero risk-free rate) | 0.63 | 0.87 | 0.88 |
| Final value of $1 | $7.89 | $5.53 | **$10.88** |

*Stocks down more than 50% over the past 12 months, at a rebalance date.

**It is not a lucky start date.** The strategy trades once a year, so I reran it for every possible rebalance month. The fix lowered realized volatility in 12 of 12.

![Realized volatility by rebalance month](results/start_months.png)

**It lowers risk. It does not beat the market.** The trap made money in 2009, because crashed stocks rebounded: +87% against +14% for the fix. That was an accident, not low risk. Remove 2009 and the two versions have nearly the same annual volatility. I also tested 50 optimized settings against equal weight, and none had a Sharpe ratio I could distinguish from it (95% block-bootstrap intervals). The fix's own Sharpe ratio is now slightly below equal weight's; on the course's price file it had been slightly above. That flip is the kind of noise those intervals warn about, so neither result says anything.

**A return target hides the problem.** Requiring a higher expected return already screens out crashed stocks, so the fix matters most for true minimum-risk portfolios.

![Growth of $1](results/wealth.png)

## Is it more than known styles?

Mostly no. I regressed monthly returns above the Treasury bill rate on the five Fama-French factors plus momentum, 216 months, 2008 to 2025. Alpha is the yearly return those styles do not explain. Standard errors are Newey-West. The portfolio changes every year, so read each beta as an average over the 18 years, not a fixed exposure.

| | Alpha per year (std. error) | 95% interval | Market beta | Profitability beta | Momentum beta |
|---|---|---|---|---|---|
| Net-return risk (trap) | 3.7% (2.2%) | -0.6% to 8.0% | 0.62 | 0.27 | -0.11 |
| Log-return risk (fix) | 1.4% (1.9%) | -2.3% to 5.2% | 0.61 | 0.32 | 0.08 |
| Equal weight, all 381 (control) | 3.0% (0.8%) | 1.4% to 4.6% | 0.95 | 0.11 | -0.02 |
| Trap minus fix | 2.2% (1.7%) | -1.0% to 5.5% | 0.01 | -0.05 | **-0.19** |
| Fix minus equal weight | -1.6% (1.8%) | -5.2% to 2.0% | -0.34 | 0.21 | 0.10 |

- **The fix has no alpha I can detect.** It behaves like a portfolio with about 0.6 of the market's exposure, tilted toward profitable companies. The interval is wide, so a modest alpha in either direction is still possible.
- **The control has alpha, and that is a warning.** Equal weight involves no stock picking, yet shows 3.0% a year. The likely reason is survivorship bias: the universe is today's index members. So no alpha here should be read as skill.
- **The trap shows up as a momentum bet.** Compared with the fix, it leans toward recent losers: a momentum beta of -0.19 (standard error 0.05). Without 2009 it is still -0.13 (0.04), so this is not only the 2009 rebound. This supports the explanation above using data the optimizer never saw.

## How it works

- **Scenarios without simulation.** Lognormal annual moments have a closed form, so there is no Monte Carlo noise. Covariances use Ledoit-Wolf shrinkage on two years of daily returns.
- **A license-free solver.** Holding at most 20 stocks out of hundreds is a mixed-integer quadratic program, and Gurobi's free license is too small for it. I use a multi-start swap search that solves the weights exactly for each stock set. I compared it with Gurobi on the original course data, which had 393 stocks rather than the 381 used here. On 31 instances where Gurobi hit a 30-second limit, it matched or beat Gurobi's portfolio risk every time, at about 1.5 seconds each on one core. Those inputs are not public, so that check is not reproducible from this repo. Backtests use fewer restarts for speed. It does not prove optimality; a Gurobi backend is included for that.
- **Tests that matter.** Scrambling future prices leaves every decision unchanged, the solver matches brute force on small problems, and the closed-form moments match simulation.

## Run it

```bash
pip install -e ".[data,test]"
pytest
python scripts/download_prices.py
python scripts/run_experiments.py     # writes results/*.csv
python scripts/make_figures.py
python scripts/download_factors.py
python scripts/run_factors.py         # writes results/factor_attribution.csv
python scripts/build_dashboard_data.py  # writes results/dashboard/, about 30 minutes on 8 cores
```

To open the dashboard on your own machine (its results are committed, so nothing needs rebuilding):

```bash
pip install -r app/requirements.txt
streamlit run app/dashboard.py
```

The dashboard covers 288 settings: two risk measures, 5, 10 or 20 stocks, four return targets and 12 start months. 284 had lower volatility than equal weight over the same dates, and none ended with more money. Start months March to November begin in 2007 there, to cover all of 2008, so they differ from the start-month chart above, which begins them in 2008.

## Limits

- **Survivorship bias.** The universe is stocks in the S&P 500 today. Companies that failed are missing, which flatters every strategy, and rebounds from crashes most of all. The equal-weight control's 3.0% alpha is probably a sign of it.
- **Few independent observations.** 18 years contains one 2008. The effect is largest right after that crash.
- **Costs are simple.** Results are before costs. At 10 basis points per dollar traded, final value drops 2 to 3% for the optimized portfolios.
- **Prices.** The committed results use Yahoo Finance adjusted closes, built by `scripts/download_prices.py` in December 2026. Yahoo revises adjusted prices, so a later download may move the numbers slightly.
- **Two stocks are dropped.** JCI (Tyco's 2007 spin-offs) and EXPE (the 2011 TripAdvisor spin-off) show a one-day price collapse that shareholders never suffered, because the adjustment missed the spin-off. In a study of crashed stocks that is a fake crash. The course's original price file has both errors: the same one-day falls on the same dates. `check_prices` flags one-day falls over 50% for review; the ones left are real events, such as AIG in September 2008. Smaller spin-offs can still slip under that threshold.

## Background

This grew out of a group course project at Northwestern with Bill Chen and Marco Hartono, which compared simple rules with k-stock optimization models. This repo is a from-scratch rebuild. The solver, the risk-measure analysis and the robustness tests are new.
