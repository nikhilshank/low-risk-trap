"""Build data/prices.csv and data/sectors.csv from public sources.

    pip install -e ".[data]"
    python scripts/download_prices.py

Takes today's S&P 500 members and keeps those with prices back to mid-2005. Using today's members
is survivorship bias: companies that failed or left the index are missing, so every strategy's
return is flattered. Prices are not committed to the repo; the source's terms cover its data.
"""
import argparse
import io
import urllib.request
from pathlib import Path

import pandas as pd

from lowrisk.data import check_prices

WIKI = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"

# Spin-offs the adjusted prices do not account for. On the spin-off date the parent's price falls by
# the value handed to shareholders as new shares, but the series is not adjusted, so it looks like a
# crash that no shareholder suffered. This study is about crashed stocks, so these are dropped.
SPINOFF_ERRORS = {
    "JCI": "2007-07-02, -53%: Tyco (now JCI) spun off Covidien and TE Connectivity",
    "EXPE": "2011-12-21, -34%: Expedia spun off TripAdvisor",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2005-01-01")
    ap.add_argument("--end", default="2026-01-01", help="exclusive")
    ap.add_argument("--out", default="data")
    args = ap.parse_args()
    import yfinance as yf

    req = urllib.request.Request(WIKI, headers={"User-Agent": "Mozilla/5.0 (research script)"})
    members = pd.read_html(io.StringIO(urllib.request.urlopen(req).read().decode()))[0]
    members["ticker"] = members["Symbol"].str.replace(".", "-", regex=False)
    raw = yf.download(members["ticker"].tolist(), start=args.start, end=args.end, auto_adjust=True)
    prices = raw["Close"].dropna(how="all")

    # Listed by mid-2005 and never missing more than a handful of days since.
    since = prices.loc["2005-07-01":]
    keep = since.columns[(since.notna().mean() > 0.99) & prices.loc[:"2005-07-31"].notna().any()]
    keep = keep.drop(list(SPINOFF_ERRORS), errors="ignore")
    prices = prices[keep].sort_index(axis=1)
    prices.loc["2005-07-01":] = prices.loc["2005-07-01":].ffill(limit=5)

    problems = check_prices(prices.loc["2005-07-01":])
    print(f"{len(problems)} price problems to review by hand:")
    print(problems.to_string(index=False))

    out = Path(args.out); out.mkdir(exist_ok=True)
    prices.to_csv(out / "prices.csv", index_label="date")
    members[members.ticker.isin(keep)].rename(columns={"GICS Sector": "sector"})[["ticker", "sector"]] \
        .to_csv(out / "sectors.csv", index=False)
    print(f"{prices.shape[1]} stocks, {prices.index[0].date()} to {prices.index[-1].date()}")


if __name__ == "__main__":
    main()
