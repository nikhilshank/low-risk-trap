Price files go here and are not committed. Build them with `python scripts/download_prices.py`.

- `prices.csv`: daily adjusted closes, first column `date`, one column per ticker
- `sectors.csv`: `ticker,sector`

Build `factors.csv` with `python scripts/download_factors.py`: monthly Fama-French factors, momentum and the Treasury bill rate, as decimals.
