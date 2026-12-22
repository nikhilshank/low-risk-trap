"""Prices and rebalance dates."""
import pandas as pd


def load_prices(path):
    """CSV of daily adjusted closes: first column is the date, one column per ticker."""
    prices = pd.read_csv(path, index_col=0, parse_dates=True).sort_index()
    if prices.index.has_duplicates:
        raise ValueError("duplicate dates in price file")
    return prices


def load_sectors(path):
    """CSV with columns ticker, sector."""
    return pd.read_csv(path).set_index("ticker")["sector"]


def rebalance_dates(prices, first_year=2007, last_year=2025, month=12):
    """Last trading day of `month` in each year. The final date only closes the last holding period."""
    idx = prices.index
    dates = []
    for year in range(first_year, last_year + 1):
        days = idx[(idx.year == year) & (idx.month == month)]
        if len(days):
            dates.append(days[-1])
    return dates
