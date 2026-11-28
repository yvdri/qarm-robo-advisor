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
    baskets = bl.view_baskets(res)
    return [bl.make_view("Emerging Markets Equity", "US Large Cap Equity", 0.04, 1.0, baskets),
            bl.make_view("Gold", "Commodities", 0.04, 1.0, baskets)]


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
    """No short selling, still fully invested, and the tracking error stays under the limit."""
    taa = bl.build_taa(results[cur], profile, strong_views(results[cur]))
    x = taa["weights"]["With views"]
    assert x.min() >= -1e-8
    assert np.isclose(taa["weights"]["With views"].sum(), 1, atol = 1e-6)
    assert taa["te"] <= bl.TE_MAX[profile] + 1e-6


@pytest.mark.parametrize("profile", saa.PROFILES)
def test_a_strong_view_uses_the_whole_budget(results, profile):
    taa = bl.build_taa(results["CHF"], profile, strong_views(results["CHF"]))
    assert np.isclose(taa["te"], bl.TE_MAX[profile], atol = 1e-4)


def test_views_with_zero_confidence_are_ignored(results):
    res = results["CHF"]
    baskets = bl.view_baskets(res)
    ignored = bl.make_view("Gold", "Commodities", 0.04, 0.0, baskets)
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
    baskets = bl.view_baskets(res)
    taa = bl.build_taa(res, "Balanced", [bl.make_view("Emerging Markets Equity", "US Large Cap Equity", 0.02, 0.6, baskets)])
    tilt = taa["weights"]["With views"] - taa["weights"]["SAA"]
    assert tilt["Emerging Markets Equity"] > 0 > tilt["US Large Cap Equity"]


@pytest.mark.parametrize("cur", saa.CURRENCIES)
@pytest.mark.parametrize("a, b", [("Gold", "Commodities"), ("Emerging Markets Equity", "US Large Cap Equity"), ("Gov. Bonds", "Equity"),
                                  ("US Information Technology Sector", "US Health Care Sector")])
def test_a_view_moves_only_its_two_markets(results, cur, a, b):
    """The portfolio buys the first market and sells the second: the other lines do not move."""
    res = results[cur]
    baskets = bl.view_baskets(res)
    taa = bl.build_taa(res, "Balanced", [bl.make_view(a, b, 0.02, 0.5, baskets)])
    tilt = taa["weights_held"]["With views"] - taa["weights_held"]["SAA"]
    others = (baskets[a] == 0) & (baskets[b] == 0)
    assert tilt[baskets[a] > 0].sum() > 0 > tilt[baskets[b] > 0].sum()
    assert np.allclose(tilt[others], 0, atol = 1e-8)                    # the lines that no view is about keep their weight
    assert np.isclose(taa["weights"]["With views"].sum(), 1, atol = 1e-6)


def test_a_sector_view_keeps_us_large_cap_and_the_other_markets(results):
    """A sector view moves weight between two sectors inside US Large Cap: the markets shown do not move."""
    res = results["USD"]
    baskets = bl.view_baskets(res)
    taa = bl.build_taa(res, "Balanced", [bl.make_view("US Information Technology Sector", "US Health Care Sector", 0.02, 0.5, baskets)])
    assert np.allclose(taa["weights"]["With views"], taa["weights"]["SAA"], atol = 1e-8)
    change = taa["sectors"]["With views"] - taa["sectors"]["SAA"]
    assert change["US Information Technology Sector"] > 0.005 and change["US Health Care Sector"] < -0.005
    assert 0 < taa["te"] <= bl.TE_MAX["Balanced"] + 1e-6


def test_without_views_the_sectors_keep_their_sp500_weights(results):
    """The SAA holds US Large Cap through its sectors, in today's S&P 500 weights; the markets shown add the sectors up."""
    res = results["USD"]
    taa = bl.build_taa(res, "Balanced", [])
    share = taa["sectors"]["SAA"] / taa["sectors"]["SAA"].sum()
    us = res["us_weights"][bl.SECTORS]
    assert np.allclose(share, us / us.sum())
    assert np.isclose(taa["weights"].loc["US Large Cap Equity", "SAA"], taa["sectors"]["SAA"].sum())
    assert np.allclose(taa["weights"]["SAA"], res["line_weights"].loc["Balanced", taa["weights"].index])


def test_more_confidence_means_a_larger_tracking_error(results):
    res = results["CHF"]
    baskets = bl.view_baskets(res)
    te = [bl.build_taa(res, "Balanced", [bl.make_view("Equity", "Gov. Bonds", 0.01, c, baskets)])["te"] for c in (0.2, 0.5, 0.9)]
    assert te[0] < te[1] < te[2]


def test_a_view_stops_when_the_market_sold_is_empty(results):
    """When the market sold reaches 0, the market bought stops there: no other line pays for the view."""
    res = results["CHF"]
    baskets = bl.view_baskets(res)
    taa = bl.build_taa(res, "Balanced", [bl.make_view("Europe Equity", "Japan Equity", 0.04, 0.9, baskets)])
    w = taa["weights_held"]
    assert np.isclose(w.loc["Japan Equity", "With views"], 0, atol = 1e-8)
    assert np.isclose(w.loc["Europe Equity", "With views"] - w.loc["Europe Equity", "SAA"], w.loc["Japan Equity", "SAA"])
    others = w.drop(index = ["Europe Equity", "Japan Equity"])
    assert np.allclose(others["With views"], others["SAA"])


@pytest.mark.parametrize("cur, profile, a, b, size, confidence", [
    ("EUR", "Balanced", "US Large Cap Equity", "Europe Equity", 0.02, 0.65),
    ("USD", "Dynamic", "Equity", "Credit", 0.04, 0.6),
])
def test_when_basket_b_is_empty_basket_a_keeps_its_proportions(results, cur, profile, a, b, size, confidence):
    """B is sold until it is empty, then the view stops: the lines of A all go up in the proportions of the basket
    (no sector of US Large Cap goes down), and the tracking error stays below the limit."""
    res = results[cur]
    baskets = bl.view_baskets(res, profile)
    taa = bl.build_taa(res, profile, [bl.make_view(a, b, size, confidence, baskets)])
    w = taa["weights_held"]
    tilt = w["With views"] - w["SAA"]
    p = (baskets[a] - baskets[b]).reindex(w.index)
    assert np.allclose(w.loc[p < 0, "With views"], 0, atol = 1e-8)                                # B is empty
    assert np.allclose(tilt, tilt[p > 0].sum() * p, atol = 1e-8)                               # the move is the view, nothing else
    assert (tilt[p > 0] > 0).all() and taa["te"] < bl.TE_MAX[profile]


def test_a_strong_sector_view_is_computed(results):
    """This view stopped the solver when every line could move on its own."""
    res = results["CHF"]
    view = bl.make_view("US Industrials Sector", "US Information Technology Sector", 0.04, 0.5, bl.view_baskets(res, "Dynamic"))
    assert bl.build_taa(res, "Dynamic", [view])["te"] <= bl.TE_MAX["Dynamic"] + 1e-6


@pytest.mark.parametrize("cur", saa.CURRENCIES)
@pytest.mark.parametrize("profile", saa.PROFILES)
@pytest.mark.parametrize("a, b", [("Gov. Bonds", "Equity"), ("US Information Technology Sector", "US Health Care Sector"), ("Gold", "Portfolio")])
def test_a_view_keeps_the_portfolio_fully_invested(results, cur, profile, a, b):
    """Two classes, two sectors, or a market against the portfolio: the weights still add up to 1."""
    res = results[cur]
    taa = bl.build_taa(res, profile, [bl.make_view(a, b, 0.02, 0.6, bl.view_baskets(res, profile))])
    assert np.isclose(taa["weights"]["With views"].sum(), 1, atol = 1e-8)


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_a_view_between_two_lines_moves_only_these_two_by_equal_and_opposite_amounts(results, cur):
    """Two lines far from their bounds: one gains what the other loses, no other line moves."""
    res = results[cur]
    taa = bl.build_taa(res, "Balanced", [bl.make_view("Gold", "Commodities", 0.01, 0.5, bl.view_baskets(res))])
    w = taa["weights_held"]
    tilt = w["With views"] - w["SAA"]
    assert w.loc["Commodities", "With views"] > 0.001 and taa["te"] < 0.9 * bl.TE_MAX["Balanced"]      # neither a bound nor the limit is reached
    assert tilt["Gold"] > 0 and np.isclose(tilt["Gold"], -tilt["Commodities"], atol = 1e-8)
    assert np.allclose(tilt.drop(["Gold", "Commodities"]), 0, atol = 1e-8)


def test_a_view_against_the_portfolio_is_paid_by_everything_else_in_proportion_to_the_saa(results):
    """"Gold beats the portfolio": Gold goes up, every other line goes down by the same share of its SAA weight."""
    res = results["CHF"]
    taa = bl.build_taa(res, "Balanced", [bl.make_view("Gold", "Portfolio", 0.02, 0.5, bl.view_baskets(res, "Balanced"))])
    w = taa["weights_held"]
    tilt = w["With views"] - w["SAA"]
    others = w["SAA"].drop("Gold")
    assert tilt["Gold"] > 0 and (tilt.drop("Gold") < 0).all()
    assert np.allclose(tilt.drop("Gold"), -tilt["Gold"] * others / others.sum(), atol = 3e-4)       # the solver stops a little before the exact optimum
    assert np.isclose(taa["weights"]["With views"].sum(), 1, atol = 1e-8)


def test_the_tracking_error_limit_shrinks_the_bet_without_changing_its_direction(results):
    """The limit of the profile makes the bet smaller; as long as no bound is reached, the lines move the same way."""
    res = results["CHF"]
    view = bl.make_view("Gold", "Portfolio", 0.04, 0.9, bl.view_baskets(res, "Conservative"))
    limited = bl.build_taa(res, "Conservative", [view])
    free = bl.build_taa(res, "Conservative", [view], te_max = 1.0)
    assert np.isclose(limited["te"], bl.TE_MAX["Conservative"], atol = 1e-4) and free["te"] > 1.5 * limited["te"]
    assert free["weights_held"]["With views"].min() > 0                                        # no bound reached without the limit
    a = limited["weights_held"]["With views"] - limited["weights_held"]["SAA"]
    b = free["weights_held"]["With views"] - free["weights_held"]["SAA"]
    assert a @ b / np.sqrt((a @ a) * (b @ b)) > 0.9999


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
