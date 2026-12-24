# The low-risk trap

**[Read the two-page paper (PDF)](writeup/low-risk-trap.pdf)** · **[Open the live dashboard](https://low-risk-trap.streamlit.app)** (if it is asleep, click the wake-up button and give it a minute)

[![Tests](https://github.com/nikhilshank/low-risk-trap/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/nikhilshank/low-risk-trap/actions/workflows/tests.yml) [![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-257de0)](pyproject.toml) [![License: MIT](https://img.shields.io/badge/license-MIT-257de0)](LICENSE)

I started this project because a result in my course backtest looked wrong. A portfolio built to minimize risk gained 96% in 2009, more than double the market. Digging in, I found it had loaded up on stocks that had just crashed, because the textbook risk formula rates a collapsing stock as safe. This repo rebuilds the study from public data, explains the trap, fixes it, and tests whether the fix holds up. With the default December start, it lowers risk in every test that includes the 2008 crash. It does not beat simply holding every stock equally, and I say exactly where it falls short.

## A crash makes a stock look safe

At the end of 2008, Seagate had just lost 82% of its value. On public data, a standard optimizer told only to minimize risk put 14% of the portfolio in it.

![Risk measures on Dec 31, 2008](results/trap.png)

Textbook models measure risk as the variance of yearly net returns. If $1 in a stock grows to a random amount G over the year, and σ is the volatility of its log returns (the size of its percentage moves), that variance is

$$\mathrm{Var}(G) = \mathbb{E}[G]^2\,\left(e^{\sigma^2} - 1\right)$$

After a crash the model extends the slide and expects $1 in Seagate to become $0.48. Swings around a small number are small, so the first term shrinks the variance. Out of 381 stocks, Seagate ranked 15th safest by this measure. By how much its price moves, it ranked 248th.

**The fix** is to minimize the covariance of log returns, which has no such term. The rest of the model stays the same.

## The fix lowers risk, and return falls with it

Each December from 2007 to 2024, every method picks a portfolio from two years of daily prices and holds it for a year. The trap and the fix hold at most 20 of 381 US stocks. The other three hold all 381. **Risk parity** has each stock add the same risk. **Hierarchical risk parity (HRP)** groups stocks that move together and gives more to the calmer groups.

Results for 2008 to 2025, after costs of 10 basis points ($0.10 per $100 traded):

| | Volatility | Sharpe ratio | Worst year | Max drawdown | $1 became | Most ever in crashed stocks* | Turnover per year |
|---|---|---|---|---|---|---|---|
| Net-return risk (trap) | 13.7% | 0.62 | -20% | -38% | $7.71 | 24% | 126% |
| Log-return risk (fix) | **11.9%** | 0.86 | -19% | -37% | $5.42 | **0%** | 111% |
| HRP | 14.0% | 0.90 | -28% | -43% | $8.56 | 14% | 38% |
| Risk parity | 14.9% | 0.88 | -30% | -46% | $9.48 | 18% | 20% |
| Equal weight | 16.5% | 0.87 | -32% | -50% | **$10.84** | 23% | 18% |

*Stocks down more than 50% over the past 12 months, at a rebalance date. Volatility is annualized from monthly returns. Sharpe ratios use yearly returns and a zero risk-free rate. Turnover counts buys and sells, so replacing the whole portfolio is 200%.

- **The fix is the calmest and ends with the least money.** Its volatility is 1.8 points below the trap's (95% interval 0.1 to 3.8). Its worst fall is almost as deep.
- **The trap got richer by accident.** In 2009 crashed stocks rebounded: +87% for the trap against +14% for the fix. Without that year the trap ends behind, $4.21 to $4.83 before costs.
- **A second data source agrees with the explanation.** Regressed on the Fama-French factors plus momentum, the trap leans toward recent losers compared with the fix: a momentum exposure of -0.19 (standard error 0.05), and still -0.13 (0.04) without 2009.

## The claim holds in most tests and fails with a five-year lookback

The claim under test: the fix is less volatile than the trap, or than the baseline named. Gaps are in percentage points for the December start, with 95% intervals. **Yes** means calmer in every start month and an interval above zero, **Partly** means one of the two, **No** means neither.

| Test | Gap | Calmer in | Held? |
|---|---|---|---|
| 12 start months (2-year lookback, the default) | 1.8 (0.1 to 3.8) | 12 of 12 | Yes |
| 1-year lookback | 5.4 (1.0 to 10.5) | 12 of 12 | Yes |
| 3-year lookback | 0.8 (0.2 to 1.6) | 12 of 12 | Yes |
| 5-year lookback, from 2010 | 0.2 (-0.4 to 0.9) | 5 of 12 | **No** |
| Without 2009 | 0.6 (-0.1 to 1.4) | 12 of 12 | Partly |
| Costs of 5, 10 or 25 basis points | 1.8 (0.1 to 3.8) | 12 of 12 | Yes |
| Quarterly rebalancing | 3.6 (0.4 to 7.8) | 12 of 12 | Yes |
| At most 50% turnover a year | 1.0 (0.1 to 2.0) | 10 of 12 | Partly |
| Same limit, quarterly rebalancing | 0.6 (-0.1 to 1.2) | 12 of 12 | Partly |
| Against HRP | 2.1 (0.9 to 3.3) | 12 of 12 | Yes |
| Against risk parity | 3.0 (1.5 to 4.6) | 12 of 12 | Yes |

![Realized volatility by rebalance month](results/start_months.png)

The start months overlap, so 12 of 12 is not 12 separate proofs. The lookback is how many years of prices each decision uses.

- **A shorter lookback makes the trap far worse.** With one year of prices it once put 87% of the portfolio in crashed stocks.
- **The bad measure fools other methods too.** With one year of prices and the trap's measure, HRP once held 33% in crashed stocks. With the fix's measure it never held more than 13%.
- **Costs do not change the story.** At 25 basis points the fix loses 0.3% a year and equal weight 0.1%. The five portfolios finish in the same order.
- **Trading the fix every quarter buys nothing.** Turnover rises from 111% to 200% a year and volatility does not fall.
- **A turnover limit hides part of the trap.** It cannot buy crashed stocks quickly, so the most it ever held falls from 24% to 11%.
- **The limit also left the fix richer, and I do not trust that yet.** It ended with $7.09 instead of $5.42. Its Sharpe gain is only just distinguishable from zero, among many comparisons. Leftovers from partial trades mean it held up to 82 stocks.

## Where it falls short

- **No detectable alpha.** Alpha is the yearly return that known investment styles do not explain. The fix's is 1.4%, with a 95% interval of -2.3% to 5.2%. It behaves like a portfolio with about 0.6 of the market's exposure, tilted toward profitable companies.
- **No separable Sharpe ratio.** I ran 209 comparisons with equal weight across settings, baselines and trading rules. No interval excluded zero. They are wide enough to hide a real difference in either direction.
- **One crash drives the edge.** From 2010 on, the gap at the default lookback is 0.4 points (-0.3 to 1.3). It stays clear only with a one-year lookback.
- **Survivorship bias flatters every return.** The stocks are today's S&P 500 members, so companies that failed are missing.
- **Costs are simplified.** The rate per dollar traded is flat, while real costs rise in a crisis, when the trap buys. Taxes are ignored.

## Design decisions

- **Log-return risk over net-return risk.** Net-return variance is the textbook choice, and it is correct if the growth forecast is right. Two years of prices cannot support that forecast, so I chose the measure that does not use it.
- **Exact formulas over Monte Carlo.** The course model estimated risk from 1,000 simulated years. Lognormal growth has a closed-form mean and covariance, so I use those. Rerunning the course model with three random seeds moved its 2009 gain between 57% and 103%.†
- **My own swap search over Gurobi.** Picking 20 stocks out of hundreds is too large for Gurobi's free license, and my solver lets anyone run this repo. In 31 cases where Gurobi hit a 30-second limit, my solver found equal or lower risk in about 1.5 seconds.† It does not prove optimality, so a Gurobi backend is included.
- **Dropping two spin-off stocks over correcting them.** The prices of JCI and EXPE miss a spin-off, which looks like a crash no shareholder suffered. A correction needs my own estimate of what the spun-off shares were worth, and that guess would feed straight into a study of crashes.
- **Yearly rebalancing over quarterly.** Quarterly trading raises the fix's turnover from 111% to 200% a year and does not lower its volatility. Yearly also matches the one-year horizon of the risk model.
- **An equal-weight control over trusting the returns.** Today's index members are free to download, and they leave out the failures. Equal weight picks nothing, so any alpha it shows measures how much the data flatters everything else.

† These figures, and the 96% at the top, come from the course's 393-stock data. It is not public, so they cannot be rerun from this repo.

## What surprised me

- **The fix's Sharpe edge vanished on public data.** On the course prices, my rebuild gave the fix 0.93 against 0.87 for equal weight ([first commit](https://github.com/nikhilshank/low-risk-trap/blob/cccec59/results/backtests.csv)). On public prices it is 0.87 against 0.88, before costs. An edge that flips when the data source changes looks like noise.
- **Momentum data confirmed the story.** The optimizer never sees momentum data, yet the trap leans toward recent losers just as the formula predicts. Dropping the 2009 rebound shrinks that lean from -0.19 to -0.13 and does not erase it.
- **Doing nothing showed alpha.** Equal weight has an alpha of 3.0% (1.4% to 4.6%), the clearest in the study, with no stock picking at all. It is a warning about every other return here.

## What I'd do next

- **Use survivorship-free data**, with past index members and delisted stocks. Crashed stocks that never recovered would test the trap hardest.
- **Let costs rise in a crisis**, because that is when the trap trades the stocks that are most expensive to trade.
- **Try other asset classes**, such as country indexes or commodities, to see whether the trap appears wherever prices can collapse.

## How it works

- **Risk estimates.** Daily log returns are treated as normal, with Ledoit-Wolf shrinkage on the covariances. Yearly growth is then lognormal.
- **Solver.** The swap search starts from many sets of stocks, exchanges one stock at a time and solves the weights exactly for each set. Backtests use fewer restarts than the Gurobi comparison.
- **No lookahead.** Every decision receives only past prices. Tests scramble all later prices and confirm that nothing changes. Others check the solver against brute force and the formulas against simulation.
- **Data.** Yahoo Finance adjusted closes, downloaded in December 2026. Yahoo revises these, so a later download may move the numbers slightly. Smaller spin-offs could still slip through.
- **Intervals.** Volatility and Sharpe intervals come from a bootstrap of 12-month blocks. Alpha intervals use Newey-West standard errors.

## Run it

```bash
pip install -e ".[data,test,writeup]"
pytest
python scripts/download_prices.py
python scripts/run_experiments.py       # the main backtests, about 10 minutes on 2 cores
python scripts/run_baselines.py         # risk parity, HRP and lookbacks, about 15 minutes on 8 cores
python scripts/run_trading.py           # costs, quarterly trading, turnover limit, about 8 minutes on 8 cores
python scripts/download_factors.py
python scripts/run_factors.py           # factor attribution, seconds
python scripts/make_figures.py          # the charts in results/
python scripts/build_dashboard_data.py  # about 30 minutes on 8 cores
python scripts/build_writeup.py         # the PDF, seconds
```

The results are committed, so the last script and the dashboard work without the others:

```bash
pip install -r app/requirements.txt
streamlit run app/dashboard.py
```

The dashboard covers 288 settings: two risk measures, 5, 10 or 20 stocks, four return targets and 12 start months. 284 had lower volatility than equal weight over the same dates, and none ended with more money. Its start months March to November begin in 2007, not 2008 as above.

## Background

This grew out of a Northwestern course project with Bill Chen and Marco Hartono, which compared simple rules with k-stock optimization models. I rebuilt it from scratch and extended it independently. The solver, the risk-measure analysis and the tests of the claim are new.

[MIT license](LICENSE)
