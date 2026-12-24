# Working on this repo

Research question: why do minimum-risk portfolios buy crashed stocks, and what does fixing it do?
Read README.md first, then ROADMAP.md for what to build next.

## Commands
- `pip install -e ".[data,test]"`, then `pytest`. Run tests before every commit.
- `python scripts/run_experiments.py --prices data/prices.csv` takes roughly 10 minutes on 2 cores. Run it in the background.
- `python scripts/run_baselines.py` redoes the risk parity, HRP and lookback comparison. About 15 minutes on 8 cores; run it in the background.
- `python scripts/run_trading.py` redoes the costs, quarterly trading and turnover limit comparison. About 8 minutes on 8 cores; run it in the background.
- `python scripts/make_figures.py` redraws figures from results/.
- `python scripts/download_factors.py`, then `python scripts/run_factors.py`, redoes the factor attribution in seconds.
- `python scripts/build_dashboard_data.py` rebuilds results/dashboard/. About 30 minutes on 8 cores; run it in the background.
- `pip install -e ".[writeup]"`, then `python scripts/build_writeup.py`, rebuilds the two-page PDF in writeup/ in seconds. Run it whenever results change.
- `pip install -r app/requirements.txt`, then `streamlit run app/dashboard.py`, opens the dashboard.

## Layout
- `src/lowrisk/risk.py` estimates inputs. `risk="net"` is the trap, `risk="log"` is the fix.
- `optimize.py` has the solvers, `strategies.py` maps inputs to weights, `backtest.py` runs the loop, `metrics.py` scores it.
- `factors.py` loads the Fama-French data and runs the attribution. Factors only score backtests; strategies never see them.
- `app/dashboard.py` is the page and `app/dashboard_data.py` loads its files. The app only reads results/; it never solves anything.
- `writeup/low-risk-trap.typ` is the paper's text. It holds no typed numbers: `scripts/build_writeup.py` reads them from results/ and stops if a claim made in words no longer holds.
- A strategy is any function `Inputs -> weights`. Add new ones in `strategies.py`; nothing else changes.

## Rules
- No lookahead. The estimator only receives prices up to the decision date. Add a test for any new data source.
- Never commit price data, course handouts, or code from the course's scenario package.
- Every number in README.md must come from a file in results/ (the exceptions, all from the private course data and labelled as such, are the 31-instance Gurobi comparison, the 96% gain and 17% Seagate weight, and the three-seed range). If results change, update the README.
- Report what does not work too. Do not claim the strategy beats equal weight; the intervals say it cannot be shown.
- Explain each change in plain language before moving on. The owner needs to defend every line in interviews.
- Small, clear functions. No new dependencies without a reason.
