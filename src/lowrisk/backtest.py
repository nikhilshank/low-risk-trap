"""Rolling backtest: estimate, choose weights, hold for one period, repeat."""
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Result:
    weights: pd.DataFrame   # rebalance date x ticker
    periods: pd.Series      # return of each holding period, before costs
    turnover: pd.Series     # sum of |trades| at each rebalance
    daily: pd.Series        # daily portfolio value, before costs, starting at 1

    def net_periods(self, cost_bps):
        """Holding-period returns after paying cost_bps on every dollar traded."""
        return (1 + self.periods) * (1 - self.turnover.to_numpy() * cost_bps / 1e4) - 1

    def net_daily(self, cost_bps):
        """Daily value after costs. Trades happen at the close, so each cost first shows the next day."""
        kept = (1 - self.turnover * cost_bps / 1e4).cumprod()
        paid_so_far = kept.reindex(self.daily.index).shift(1).ffill().fillna(1.0)
        return self.daily * paid_so_far


def limit_trades(target, held, max_turnover):
    """Move from `held` toward `target`, but trade at most max_turnover (sum of |trades|).
    Every trade is cut by the same share, so the result is a mix of the old and new portfolios."""
    wanted = np.abs(target - held).sum()
    if wanted <= max_turnover:
        return target
    return held + (target - held) * max_turnover / wanted


def run(prices, dates, estimator, strategy, max_turnover=None):
    """estimator(prices_up_to_date, date) -> Inputs. It is only ever handed past prices.
    max_turnover caps the trading at each rebalance, except the first, which buys in from cash."""
    n = prices.shape[1]
    drifted = np.zeros(n)                       # start in cash
    W, per, turn, value, nav = [], [], [], 1.0, [pd.Series([1.0], index=[dates[0]])]
    for start, end in zip(dates[:-1], dates[1:]):
        inp = estimator(prices.loc[:start], start)
        w = np.asarray(strategy(inp), float)
        if abs(w.sum() - 1) > 1e-6 or w.min() < -1e-9:
            raise ValueError(f"weights at {start.date()} are not long-only and fully invested")
        if max_turnover is not None and W:
            w = limit_trades(w, drifted, max_turnover)
        growth = prices.loc[start:end] / prices.loc[start]
        path = growth.to_numpy() @ w
        W.append(w); turn.append(np.abs(w - drifted).sum()); per.append(path[-1] - 1)
        drifted = w * growth.iloc[-1].to_numpy() / path[-1]
        nav.append(pd.Series(value * path[1:], index=growth.index[1:]))
        value *= path[-1]
    return Result(pd.DataFrame(W, index=dates[:-1], columns=prices.columns),
                  pd.Series(per, index=dates[1:]), pd.Series(turn, index=dates[:-1]), pd.concat(nav))
