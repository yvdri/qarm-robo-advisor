"""Tests for src/saa.py: the SAA must give back the target portfolios, in every currency."""

import numpy as np
import pandas as pd
import pytest

from src import risk, saa


@pytest.fixture(scope="module")
def results():
    data = saa.load_returns()
    return {cur: saa.build_saa(cur, data) for cur in saa.CURRENCIES}


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_weights_sum_to_one(results, cur):
    assert np.allclose(results[cur]["weights"].sum(axis=1), 1)
    assert np.allclose(results[cur]["line_weights"].sum(axis=1), 1)


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_target_portfolios_are_recovered(results, cur):
    """Budgets come from the target portfolio, so risk budgeting must give it back."""
    w = results[cur]["weights"][["Cash"] + saa.CLASSES]
    assert np.allclose(w.values, saa.TARGETS.values, atol=1e-6)


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_risk_contributions_sum_to_one(results, cur):
    assert np.allclose(results[cur]["risk_classes"].sum(axis=1), 1)
    assert np.allclose(results[cur]["risk_lines"].sum(axis=1), 1)


def test_risk_budgeting_matches_budgets():
    """Without bounds, RC_i = b_i; b_i = 1/n gives the ERC portfolio (LN5)."""
    S = pd.DataFrame([[0.04, 0.006, 0.0], [0.006, 0.01, 0.002], [0.0, 0.002, 0.0225]])
    for b in [np.ones(3) / 3, np.array([0.5, 0.3, 0.2])]:
        x = saa.risk_budgeting(S, b)
        assert np.allclose(risk.risk_contributions(x, S.values), b, atol=1e-6)


def test_usd_client_has_no_local_bonds(results):
    assert "Swiss Gov Bonds 7-10Y" not in results["USD"]["line_weights"].columns
    assert "Swiss Gov Bonds 7-10Y" in results["CHF"]["line_weights"].columns


def test_usd_client_returns_are_unchanged():
    """A client in USD gets the USD returns of the lines unchanged (no conversion)."""
    data = saa.load_returns()
    R, _ = saa.client_returns(data, "USD")
    assert np.allclose(R.values, data[saa.USD_LINES].values)


def test_currency_conversion_formula():
    """r_client = (1 + r_USD)(1 + fx) - 1, with fx the change in the price of 1 USD in the client's currency."""
    data = saa.load_returns()
    R, _ = saa.client_returns(data, "CHF")
    expected = (1 + data["Gold"]) * (1 + data[saa.FX["CHF"]]) - 1
    assert np.allclose(R["Gold"], expected)


def test_ledoit_wolf_covariance_is_symmetric_positive_definite():
    R, _ = saa.client_returns(saa.load_returns(), "CHF")
    S = saa.ledoit_wolf(R)
    assert np.allclose(S, S.T)
    assert np.linalg.eigvalsh(S.values).min() > 0
