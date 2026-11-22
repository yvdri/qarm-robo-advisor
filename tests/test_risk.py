"""Invariant tests for src/risk.py (docs/METHODOLOGY.md, "Tests de cohérence")."""

import numpy as np
import pandas as pd

from src import risk

SIGMA = pd.DataFrame(
    [[0.04, 0.006, 0.0], [0.006, 0.01, 0.002], [0.0, 0.002, 0.0225]],
    index=list("abc"), columns=list("abc"),
)
X = pd.Series([0.5, 0.3, 0.2], index=list("abc"))


def test_euler_risk_contributions_sum_to_volatility():
    """sum_i RC_i = sigma(x)."""
    rc = risk.risk_contributions(X, SIGMA, relative=False)
    assert np.isclose(rc.sum(), risk.portfolio_vol(X, SIGMA))


def test_relative_risk_contributions_sum_to_one():
    assert np.isclose(risk.risk_contributions(X, SIGMA).sum(), 1)


def test_volatility_of_a_single_asset_is_its_own_volatility():
    x = pd.Series([1.0, 0.0, 0.0], index=SIGMA.index)
    assert np.isclose(risk.portfolio_vol(x, SIGMA), 0.2)   # sqrt(0.04)


def test_max_drawdown():
    r = pd.Series([0.10, -0.20, 0.05])        # wealth 1.10, 0.88, 0.924: a fall of 20% from the peak
    assert np.isclose(risk.max_drawdown(r), -0.20)
    assert risk.max_drawdown(pd.Series([0.01, 0.02])) == 0   # never below its peak
