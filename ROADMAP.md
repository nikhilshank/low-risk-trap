# Roadmap

Each milestone is one branch and one pull request.

1. **Public data. Merged.** Run `download_prices.py`, check for bad prices and gaps, rerun everything, update the README. Done when a fresh clone reproduces the README.
2. **Factor attribution.** Regress monthly returns on the Fama-French five factors plus momentum (Ken French's data library). Question: is this strategy anything more than low market exposure and defensive stocks? Report alpha with its standard error, and use the real risk-free rate.
3. **Dashboard.** Streamlit app: pick the risk measure, number of stocks and start month; see growth, drawdowns, holdings, and the 2008, 2020 and 2022 results. Precompute results so it loads fast. Deploy it and link it at the top of the README.
4. **Automated tests.** GitHub Actions running the tests on every push and pull request, with a passing badge at the top of the README.
5. **Harder baselines.** Risk parity and hierarchical risk parity. Compare with 1, 3 and 5 year lookbacks.
6. **Realistic trading.** Quarterly rebalancing, a turnover limit, and costs at 5, 10 and 25 basis points.
7. **Write-up.** A two-page PDF, a license, and one clean README. The PDF reads its numbers from results/ and is rebuilt by `scripts/build_writeup.py`.
