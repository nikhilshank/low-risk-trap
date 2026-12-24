"""The dashboard's committed files must be complete and agree with the published backtests."""
import ast
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from lowrisk.metrics import max_drawdown, year_stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import dashboard_data as data  # noqa: E402


def test_year_stats():
    days = pd.to_datetime(["2007-12-31", "2008-03-03", "2008-12-31", "2009-06-30"])
    value = pd.Series([1.0, 0.5, 0.8, 2.0], index=days)
    assert year_stats(value, 2008) == pytest.approx((-0.2, -0.5))
    assert year_stats(value.iloc[1:], 2008) == pytest.approx((0.6, 0.0))   # began during the year


def test_every_choice_has_results():
    s = data.load_summary()
    assert len(s) == 300 and not s.duplicated(["month", "risk", "k", "target"]).any()
    assert not s.isna().any().any()
    for month in range(1, 13):
        rows, values = s[s.month == month], data.load_values(month)
        assert values.shape[1] == 25 and not values.isna().any().any()
        for r in rows.itertuples():
            v = values["equal" if r.risk == "equal" else data.series_name(r.risk, r.k, r.target)]
            assert v.iloc[-1] == pytest.approx(r.final_value, rel=1e-4)
            assert max_drawdown(v) == pytest.approx(r.max_drawdown, abs=1e-4)


def test_december_matches_published_backtests():
    s = data.load_summary()
    b = pd.read_csv(data.RESULTS / "backtests.csv")
    b = b[b.strategy.eq("optimized_weights") & b.k.notna()]
    names = {0.0: "low", 0.5: "medium", 1.0: "high"}
    for r in b.itertuples():
        mine = data.pick(s, 12, r.risk, int(r.k), "none" if np.isnan(r.c) else names[r.c]).iloc[0]
        assert mine.final_value == pytest.approx(r.wealth, rel=1e-6)
        assert mine.realized_vol == pytest.approx(r.realized_vol, rel=1e-6)


def test_baselines_match_published_backtests():
    """The 2-year lookback is the published setup, so both scripts must agree."""
    ours = pd.read_csv(data.RESULTS / "baselines.csv").query("sample == 'from 2008' and lookback == 2")
    published = pd.read_csv(data.RESULTS / "start_month.csv").replace({"strategy": {"optimized_weights": "min_risk_20"}})
    both = published.merge(ours, on=["strategy", "risk", "month"], suffixes=("", "_ours"))
    assert len(both) == 36
    for column in ("realized_vol", "wealth", "max_crashed_weight"):
        assert both[column + "_ours"].to_numpy() == pytest.approx(both[column].to_numpy(), rel=1e-6)


def test_trading_matches_published_baselines():
    """Yearly trading with no limit is the published setup, before costs and at 10 basis points."""
    ours = pd.read_csv(data.RESULTS / "trading.csv").query("schedule == 'yearly' and limit.isna()")
    published = pd.read_csv(data.RESULTS / "baselines.csv").query("sample == 'from 2008' and lookback == 2")
    names = {("min_risk_20", "net"): "trap", ("min_risk_20", "log"): "fix", ("hrp", "log"): "hrp",
             ("risk_parity", "log"): "risk_parity", ("equal_weight", "log"): "equal_weight"}
    published = published.assign(strategy=[names.get(key) for key in zip(published.strategy, published.risk)])
    for cost, wealth in [(0, "wealth"), (10, "wealth_10bps")]:
        both = published.merge(ours[ours.cost_bps == cost], on=["strategy", "month"], suffixes=("", "_ours"))
        assert len(both) == 60
        assert both.final_value.to_numpy() == pytest.approx(both[wealth].to_numpy(), rel=1e-6)
        if cost == 0:
            for column in ("realized_vol", "sharpe", "max_crashed_weight"):
                assert both[column + "_ours"].to_numpy() == pytest.approx(both[column].to_numpy(), rel=1e-6)


def test_scoreboard_compares_within_month():
    s = pd.DataFrame({"month": [1, 1, 2, 2], "risk": ["equal", "net", "equal", "log"],
                      "realized_vol": [.2, .3, .1, .05], "final_value": [2, 3, 5, 4]})
    assert data.scoreboard(s) == (2, 1, 1)


def test_holdings_are_valid_portfolios():
    h = data.load_holdings()
    g = h.groupby(["month", "risk", "k", "target", "date"]).weight.agg(["sum", "count"]).reset_index()
    assert len(g) == 288 * 18 - 24 * 2   # January and February start a year later
    assert np.allclose(g["sum"], 1, atol=0.003) and (g["count"] <= g.k).all()


# One working call for each function the dashboard takes from dashboard_data.
CALLS = {
    "series_name": lambda: data.series_name("log", 20, "none"),
    "load_trap": lambda: data.load_trap(),
    "weight_on": lambda: data.weight_on("net", "STX", "2008-12-31"),
    "short_history": lambda: data.short_history(),
    "yearly_cost": lambda: data.yearly_cost(25),
    "load_values": lambda: data.load_values(12),
    "load_holdings": lambda: data.load_holdings(),
    "load_summary": lambda: data.load_summary(),
    "pick": lambda: data.pick(data.load_summary(), 12, "log", 20, "none"),
    "scoreboard": lambda: data.scoreboard(data.load_summary()),
    "growth_and_drawdown": lambda: data.growth_and_drawdown(data.load_values(12), "log_20_none", "Your pick"),
    "load_alpha": lambda: data.load_alpha(),
}


def names_used_from_data():
    """Every NAME written as data.NAME in dashboard.py."""
    tree = ast.parse((ROOT / "app" / "dashboard.py").read_text(encoding="utf-8"))
    return {n.attr for n in ast.walk(tree)
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "data"}


def test_dashboard_only_uses_names_that_exist():
    used = names_used_from_data()
    assert not [name for name in used if not hasattr(data, name)]
    functions = {name for name in used if callable(getattr(data, name))}
    assert functions == set(CALLS), "keep CALLS in step with what dashboard.py calls"


@pytest.mark.parametrize("name", CALLS)
def test_every_function_the_dashboard_calls_runs(name):
    result = CALLS[name]()
    assert result is not None
    if hasattr(result, "empty"):
        assert not result.empty


def test_page_survives_an_old_copy_of_its_module(monkeypatch):
    """The December 2026 crash: Streamlit ran a new dashboard.py with the previous module still in memory."""
    AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
    monkeypatch.delattr(data, "short_history")
    app = AppTest.from_file(str(ROOT / "app" / "dashboard.py"), default_timeout=60).run()
    assert not app.exception


def test_page_runs_for_every_control():
    AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
    app = AppTest.from_file(str(ROOT / "app" / "dashboard.py"), default_timeout=60).run()
    assert not app.exception
    for month in ("January", "November"):
        for target in ("None", "High"):
            app.selectbox[0].set_value(target)
            app.selectbox[1].set_value(month)
            app.run()
            assert not app.exception
