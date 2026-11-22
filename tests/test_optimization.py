"""Tests of src/optimization.py and of the final portfolio."""

import numpy as np
import pytest

from src import black_litterman as bl
from src import optimization, saa


@pytest.fixture(scope="module")
def results():
    return {cur: saa.build_saa(cur) for cur in saa.CURRENCIES}


def strong_views(res):
    """Two strong views, with a confidence of 100%, to push the portfolio as far as it can go."""
    baskets = bl.view_baskets(res["A"])
    return [bl.make_view("Emerging Markets Equity", "US Large Cap Equity", 0.04, 1.0, baskets),
            bl.make_view("Gold", None, 0.12, 1.0, baskets)]


@pytest.mark.parametrize("cur", saa.CURRENCIES)
@pytest.mark.parametrize("profile", saa.PROFILES)
def test_no_views_final_portfolio_equals_saa(results, cur, profile):
    """Without views, the final portfolio is the SAA."""
    taa = bl.build_taa(results[cur], profile, [])
    assert np.allclose(taa["weights"]["With views"], taa["weights"]["SAA"], atol = 1e-5)
    assert taa["te"] < 1e-5


@pytest.mark.parametrize("cur", saa.CURRENCIES)
@pytest.mark.parametrize("profile", saa.PROFILES)
def test_constraints_are_respected(results, cur, profile):
    """No short selling, the weights add up to at most 1 (cash >= 0), and the tracking error stays under the limit."""
    taa = bl.build_taa(results[cur], profile, strong_views(results[cur]))
    x = taa["weights"]["With views"]
    assert x.min() >= -1e-8
    assert x.sum() <= 1 + 1e-8
    assert taa["cash"]["With views"] >= -1e-8
    assert taa["te"] <= bl.TE_MAX[profile] + 1e-6


@pytest.mark.parametrize("profile", saa.PROFILES)
def test_a_strong_view_uses_the_whole_budget(results, profile):
    taa = bl.build_taa(results["CHF"], profile, strong_views(results["CHF"]))
    assert np.isclose(taa["te"], bl.TE_MAX[profile], atol = 1e-4)


def test_views_with_zero_confidence_are_ignored(results):
    res = results["CHF"]
    baskets = bl.view_baskets(res["A"])
    ignored = bl.make_view("Gold", None, 0.10, 0.0, baskets)
    taa = bl.build_taa(res, "Balanced", [ignored])
    assert np.allclose(taa["weights"]["With views"], taa["weights"]["SAA"], atol = 1e-5)
    assert len(taa["views"]) == 0


def test_expected_return_difference_is_the_active_return(results):
    """Both portfolios are valued with the same posterior returns: the difference is the active return of the views."""
    res = results["CHF"]
    taa = bl.build_taa(res, "Balanced", strong_views(res))
    difference = taa["expected_return"]["With views"] - taa["expected_return"]["SAA"]
    assert difference > 0
    assert np.isclose(difference, taa["metrics"]["active return"])


def test_without_views_the_expected_return_of_the_saa_is_rf_plus_sharpe_times_volatility(results):
    """Without views, the expected return of the SAA is the cash rate plus its Sharpe ratio times its volatility, and the final portfolio is the SAA."""
    res = results["CHF"]
    taa = bl.build_taa(res, "Balanced", [])
    expected = res["rf"] + taa["SR_x0"] * taa["vol"]["SAA"]
    assert np.isclose(taa["expected_return"]["SAA"], expected)
    assert np.isclose(taa["expected_return"]["With views"], expected, atol = 1e-6)


def test_a_positive_view_raises_the_weight_of_the_favoured_line(results):
    res = results["CHF"]
    baskets = bl.view_baskets(res["A"])
    taa = bl.build_taa(res, "Balanced", [bl.make_view("Emerging Markets Equity", "US Large Cap Equity", 0.02, 0.6, baskets)])
    tilt = taa["weights"]["With views"] - taa["weights"]["SAA"]
    assert tilt["Emerging Markets Equity"] > 0 > tilt["US Large Cap Equity"]


def test_more_confidence_means_a_larger_tracking_error(results):
    res = results["CHF"]
    baskets = bl.view_baskets(res["A"])
    te = [bl.build_taa(res, "Balanced", [bl.make_view("Europe Equity", "Japan Equity", 0.01, c, baskets)])["te"] for c in (0.2, 0.5, 0.9)]
    assert te[0] < te[1] < te[2]


def test_active_metrics():
    """Information ratio = active return / tracking error; with no gap against the SAA, the ratio is 0."""
    cov_matrix = np.array([[0.04, 0.0], [0.0, 0.09]])
    x0 = np.array([0.5, 0.3])
    x = np.array([0.6, 0.2])
    mu_bar = np.array([0.08, 0.05])
    metrics = optimization.active_metrics(x, x0, mu_bar, cov_matrix, 0.01)
    assert np.isclose(metrics["tracking error"], np.sqrt(0.1**2 * 0.04 + 0.1**2 * 0.09))
    assert np.isclose(metrics["active return"], 0.1 * 0.07 - 0.1 * 0.04)
    assert np.isclose(metrics["information ratio"], metrics["active return"] / metrics["tracking error"])
    assert optimization.active_metrics(x0, x0, mu_bar, cov_matrix, 0.01)["information ratio"] == 0
