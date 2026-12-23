"""Factor loader and regression, on made-up data."""
import numpy as np
import pandas as pd
import pytest

from lowrisk.factors import FACTORS, attribute, newey_west, parse_french

FRENCH_FILE = """Notes about the 202610 database.

,Mkt-RF,RF
200801,   -6.32,    0.21
200802,  -99.99,    0.13

 Annual Factors: January-December
,Mkt-RF,RF
  2008,  -38.34,    1.60
"""


@pytest.fixture(scope="module")
def factors():
    rng = np.random.default_rng(0)
    months = pd.date_range("1990-01-31", periods=2400, freq="ME")
    return pd.DataFrame(rng.normal(.003, .03, (len(months), 6)), index=months, columns=FACTORS)


def test_parse_french_units_dates_and_missing():
    """Percents become decimals, months become month-ends, -99.99 is missing, annual rows are skipped."""
    t = parse_french(FRENCH_FILE)
    assert list(t.index) == [pd.Timestamp("2008-01-31"), pd.Timestamp("2008-02-29")]
    assert list(t.columns) == ["Mkt-RF", "RF"]
    assert t.iloc[0].tolist() == pytest.approx([-.0632, .0021])
    assert np.isnan(t.iloc[1, 0]) and t.iloc[1, 1] == pytest.approx(.0013)


def test_recovers_known_alpha_and_betas(factors):
    beta = np.array([.6, -.1, .1, .3, .2, -.2])
    noise = np.random.default_rng(1).normal(0, .01, len(factors))
    out = attribute(.002 + factors @ beta + noise, factors)
    assert out["alpha"] == pytest.approx(.024, abs=4 * out["alpha_se"])
    assert out["alpha_low"] < out["alpha"] < out["alpha_high"]
    assert [out[f"beta_{c}"] for c in FACTORS] == pytest.approx(beta, abs=.03)


def test_newey_west_matches_the_true_spread_when_noise_is_correlated():
    """Mean of AR(1) noise: ordinary errors are far too small, Newey-West gets close to the truth."""
    rng = np.random.default_rng(2)
    n, runs, rho = 600, 400, .5
    e = rng.normal(size=(runs, n))
    for t in range(1, n):
        e[:, t] += rho * e[:, t - 1]
    X = np.ones((n, 1))
    resid = e - e.mean(1, keepdims=True)
    truth = e.mean(1).std()
    nw = np.mean([newey_west(X, r, 12)[0, 0] ** .5 for r in resid])
    plain = np.mean([newey_west(X, r, 0)[0, 0] ** .5 for r in resid])
    assert plain < .7 * truth
    assert nw == pytest.approx(truth, rel=.15)


def test_months_must_line_up(factors):
    """A month with no factor data is an error, never silently dropped."""
    r = pd.Series(.01, index=pd.date_range("1989-12-31", periods=24, freq="ME"))
    with pytest.raises(ValueError):
        attribute(r, factors)
