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

## Does it survive harder baselines?

Two well-known methods spread risk instead of minimizing it. **Risk parity** sizes positions so every stock contributes the same amount of risk. **Hierarchical risk parity (HRP)** groups stocks that move together, then splits money down that family tree, giving more to the calmer side. Both hold all 381 stocks. Everything above uses two years of price history, so I also changed that lookback.

December rebalances, 2008 to 2025. Every method here uses log-return risk unless it says trap:

| | Volatility, 1-year lookback | 2-year | 3-year | Sharpe ratio, 2-year | Final value of $1, 2-year | Yearly turnover, 2-year |
|---|---|---|---|---|---|---|
| Net-return risk (trap) | 17.7% | 13.7% | 12.8% | 0.63 | $7.89 | 126% |
| Log-return risk (fix) | **12.3%** | **11.9%** | **12.0%** | 0.87 | $5.53 | 111% |
| HRP | 14.0% | 14.0% | 14.1% | 0.90 | $8.62 | 38% |
| Risk parity | 14.8% | 14.9% | 15.0% | 0.88 | $9.52 | 20% |
| Equal weight | 16.5% | 16.5% | 16.5% | 0.88 | $10.88 | 18% |

- **A shorter lookback makes the trap far worse.** With one year of history, the trap put 87% of the portfolio in crashed stocks at the end of 2008, and ended up more volatile than equal weight. The fix held none then, and never more than 0.4%. Part of that volatility was the 2009 rebound, not losses.
- **The fix is still the calmest.** HRP was 2.1 points more volatile at two years (95% interval 0.9 to 3.3). The fix beat HRP and risk parity on volatility in all 12 rebalance months, at every lookback. Those months overlap, so they are not 12 separate proofs.
- **That calm is not free.** HRP and risk parity ended with more money and traded far less. Neither they nor any other version tested here had a Sharpe ratio I could distinguish from equal weight's.
- **The bad input fools the other methods too, but less.** Fed the trap's risk measure with one year of history, HRP held 33% in crashed stocks at the end of 2008. With the fix's measure it held 13%; equal weight held 23%. Spreading money out limits the damage. It does not remove the cause.
- **After 2008, the fix matters much less.** Prices start in 2005, so a 5-year lookback can only be tested from 2010. There the trap's volatility was 11.6% and the fix's 11.5%, and the fix was calmer in only 5 of 12 rebalance months. At two years over the same period it was calmer in all 12, but the December gap was 0.4 points and its interval includes zero. Only at one year is the gap still clear (1.4 points, interval 0.1 to 2.8). The fix also had the worse worst year from 2010 on at two years, -11.4% against -6.9%. Its case rests mostly on one crash.

## Does it survive realistic trading?

Everything above trades once a year for free. Here each dollar traded costs 5, 10 or 25 basis points (25 is $0.25 per $100), the portfolios trade once a year or every quarter, and a turnover limit is on or off. Turnover counts buys and sells, so replacing the whole portfolio is 200%. Under the limit, at most 50% a year may be traded; if a strategy wants more, every trade is cut by the same share. I wrote down what would be interesting, and chose the 50%, before the first run (see the top of `scripts/run_trading.py`).

December start, 2008 to 2025, no limit. What $1 became:

| | Turnover per year | No costs | 5 bps | 10 bps | 25 bps | Quarterly: turnover | Quarterly: no costs | Quarterly: 25 bps |
|---|---|---|---|---|---|---|---|---|
| Net-return risk (trap) | 126% | $7.89 | $7.80 | $7.71 | $7.46 | 269% | $8.07 | $7.14 |
| Log-return risk (fix) | 111% | $5.53 | $5.47 | $5.42 | $5.26 | 200% | $5.78 | $5.27 |
| HRP | 38% | $8.62 | $8.59 | $8.56 | $8.46 | 115% | $8.76 | $8.31 |
| Risk parity | 20% | $9.52 | $9.50 | $9.48 | $9.41 | 40% | $9.78 | $9.58 |
| Equal weight | 18% | $10.88 | $10.86 | $10.84 | $10.77 | 36% | $11.33 | $11.12 |

Volatility after 25 basis points:

| | Yearly | Quarterly | Yearly, 50% limit | Quarterly, 50% limit |
|---|---|---|---|---|
| Net-return risk (trap) | 13.7% | 15.5% | 13.0% | 12.6% |
| Log-return risk (fix) | 11.9% | 12.0% | 12.0% | 12.0% |
| HRP | 14.0% | 14.1% | 14.0% | 14.1% |
| Risk parity | 14.9% | 15.1% | 14.9% | 15.1% |
| Equal weight | 16.5% | 16.8% | 16.5% | 16.7% |

- **Costs do not change the story.** At 25 basis points the fix loses 0.3% a year, equal weight 0.1%. The order by final value is the same at every cost, schedule and limit. The fix stays calmer than HRP, risk parity and equal weight in all 12 start months, in every version.
- **Trading the fix every quarter buys nothing.** Turnover nearly doubles, and volatility does not fall (95% interval on the change: -0.4 to 0.5 points). It was calmer than yearly trading in only 4 of 12 start months.
- **Quarterly trading makes the trap jumpier, not clearly worse.** Its volatility rises from 13.7% to 15.5%, but the interval on that rise includes zero, and most of it is the 2009 rebound: without 2009 it goes from 12.3% to 12.9%. It also ended with more money before costs.
- **A turnover limit hides part of the trap.** It cannot buy crashed stocks quickly, so its most ever held in them falls from 24% to 11% with yearly trading and 9% with quarterly. That is a side effect, not a cure: the risk measure is still wrong, and the fix is still calmer in December, by 1.0 points yearly (interval 0.1 to 2.0) and 0.6 points quarterly (interval -0.1 to 1.2, so not clear).
- **The limit also made the fix richer, and I do not trust that yet.** Trading yearly at 25 basis points, it ended with $6.99 instead of $5.26, at the same volatility, and it was richer in all 12 start months. But its Sharpe gain over the unlimited fix is only just distinguishable from zero at 10 and 25 basis points, not at 0 or 5, and at no cost level with quarterly trading. That is among many comparisons. It is also a different portfolio: leftovers from partial trades mean it held up to 82 stocks, not 20.
- **Still nothing beats equal weight.** No version here, at any cost, has a Sharpe ratio I could distinguish from it.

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
python scripts/run_baselines.py       # writes results/baselines.csv and baseline_tests.csv
python scripts/run_trading.py         # writes results/trading.csv and trading_tests.csv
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
- **Costs are simple.** Results are before costs unless they say otherwise. The cost tests charge a flat rate per dollar traded. Real costs rise in a crisis, which is when the trap trades crashed stocks, and taxes are ignored.
- **Prices.** The committed results use Yahoo Finance adjusted closes, built by `scripts/download_prices.py` in December 2026. Yahoo revises adjusted prices, so a later download may move the numbers slightly.
- **Two stocks are dropped.** JCI (Tyco's 2007 spin-offs) and EXPE (the 2011 TripAdvisor spin-off) show a one-day price collapse that shareholders never suffered, because the adjustment missed the spin-off. In a study of crashed stocks that is a fake crash. The course's original price file has both errors: the same one-day falls on the same dates. `check_prices` flags one-day falls over 50% for review; the ones left are real events, such as AIG in September 2008. Smaller spin-offs can still slip under that threshold.

## Background

This grew out of a group course project at Northwestern with Bill Chen and Marco Hartono, which compared simple rules with k-stock optimization models. This repo is a from-scratch rebuild. The solver, the risk-measure analysis and the robustness tests are new.
