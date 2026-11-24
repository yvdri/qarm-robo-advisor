"""Tests of src/black_litterman.py: the returns assumed by the SAA, the views and the new expected returns."""

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import minimize, LinearConstraint

from src import black_litterman as bl
from src import optimization, saa

# a small example with 4 assets, with known results
vol = np.array([0.15, 0.2, 0.25, 0.3])
correl_matrix = np.array([[1,   0.1, 0.4, 0.5],
                          [0.1, 1,   0.7, 0.4],
                          [0.4, 0.7, 1,   0.8],
                          [0.5, 0.4, 0.8, 1  ]])
cov_matrix = correl_matrix * (vol.reshape(1,-1).T @ vol.reshape(1,-1))
x0 = np.array([0.4, 0.3, 0.2, 0.1])
SR_x0 = 0.25
rf = 0.03


def test_small_example_implied_returns():
    """Volatility of x0 = 15.35%, risk aversion = 1.63, implied returns = (5.47%, 6.68%, 8.70%, 9.06%)."""
    implied_phi, implied_mu = bl.implied_returns(x0, cov_matrix, SR_x0, rf)
    assert np.isclose(np.sqrt(x0 @ cov_matrix @ x0), 0.1535, atol = 1e-4)
    assert np.isclose(implied_phi, 1.63, atol = 1e-2)
    assert np.allclose(implied_mu, [0.0547, 0.0668, 0.0870, 0.0906], atol = 1e-4)


def test_small_example_new_portfolio():
    """With two views and a fully invested portfolio, implied_returns and posterior_returns give the expected weights."""
    implied_phi, implied_mu = bl.implied_returns(x0, cov_matrix, SR_x0, rf)
    P = np.array([[1, 0, 0, 0],
                  [0, 1, -1, 0]])
    Q = np.array([0.04, -0.01])
    omega = np.diag([0.10**2, 0.05**2])
    mu_bar = bl.posterior_returns(implied_mu, cov_matrix, P, Q, omega, tau = 0.05)
    constraints = [LinearConstraint(np.ones(x0.shape), ub = 1), LinearConstraint(-np.ones(x0.shape), ub = -1), LinearConstraint(np.eye(x0.shape[0]), 0)]
    res = minimize(optimization.QP, x0, args = (cov_matrix, mu_bar, 1 / implied_phi), options = {'disp': False}, constraints = constraints)
    assert np.allclose(res.x, [0.4033, 0.3525, 0.1823, 0.0618], atol = 1e-3)
    assert np.isclose(optimization.tracking_error(res.x, x0, cov_matrix), 0.0132, atol = 1e-4)


@pytest.fixture(scope="module")
def saa_result():
    return saa.build_saa("CHF")


@pytest.fixture(scope="module")
def prior(saa_result):
    """Covariance, mean returns, cash rate, risky weights of the SAA (Balanced) and its implied returns, line held by line held."""
    S_held = saa_result["S_held"]
    lines = list(S_held.columns)
    x0 = saa_result["held_weights"].loc["Balanced", lines].values
    shown = list(saa_result["S_lines"].columns)
    SR_x0 = bl.historical_sharpe(saa_result["line_weights"].loc["Balanced", shown].values, saa_result["S_lines"].values,
                                 saa_result["mu_hat"][shown].values, saa_result["rf"])
    implied_phi, implied_mu = bl.implied_returns(x0, S_held.values, SR_x0, saa_result["rf"])
    return dict(lines = lines, cov_matrix = S_held.values, x0 = x0, rf = saa_result["rf"], implied_mu = implied_mu)


def test_prior_is_independent_of_cash_share(prior):
    """The returns assumed by the SAA are the same whatever the cash share."""
    x_RB = prior["x0"] / prior["x0"].sum()
    SR = 0.5
    _, mu_a = bl.implied_returns(0.6 * x_RB, prior["cov_matrix"], SR, prior["rf"])
    _, mu_b = bl.implied_returns(0.95 * x_RB, prior["cov_matrix"], SR, prior["rf"])
    assert np.allclose(mu_a, mu_b)


def test_no_views_posterior_equals_prior(prior):
    """Without views, the new returns are the ones assumed by the SAA."""
    P, Q, confidence = bl.build_views([], prior["lines"], prior["implied_mu"])
    mu_bar = bl.posterior_returns(prior["implied_mu"], prior["cov_matrix"], P, Q, None)
    assert np.allclose(mu_bar, prior["implied_mu"])


def posterior_of_one_view(prior, saa_result, view):
    P, Q, confidence = bl.build_views([view], prior["lines"], prior["implied_mu"])
    omega = bl.omega_from_confidence(P, prior["cov_matrix"], confidence)
    return P, Q, bl.posterior_returns(prior["implied_mu"], prior["cov_matrix"], P, Q, omega)


@pytest.mark.parametrize("c", [0.2, 0.5, 0.8])
def test_single_view_moves_view_return_by_confidence_fraction(prior, saa_result, c):
    """With one view of confidence c, its return moves by the fraction c, from what the SAA assumes towards what the view says."""
    baskets = bl.view_baskets(saa_result)
    view = bl.make_view("Emerging Markets Equity", "US Large Cap Equity", 0.02, c, baskets)
    P, Q, mu_bar = posterior_of_one_view(prior, saa_result, view)
    p_mu_tilde = P @ prior["implied_mu"]
    assert np.allclose(P @ mu_bar, p_mu_tilde + c * (Q - p_mu_tilde))


def test_full_confidence_view_is_imposed(prior, saa_result):
    """With a confidence of 100%, the return of the view is the one entered (the confidence is capped at 99.9% so that the matrix can be inverted)."""
    baskets = bl.view_baskets(saa_result)
    view = bl.make_view("Gold", "Commodities", 0.02, 1.0, baskets)
    P, Q, mu_bar = posterior_of_one_view(prior, saa_result, view)
    assert np.allclose(P @ mu_bar, Q, atol = 1e-3)


def test_tau_cancels_out(prior, saa_result):
    """The new returns do not depend on tau."""
    baskets = bl.view_baskets(saa_result)
    views = [bl.make_view("Europe Equity", "Japan Equity", 0.02, 0.6, baskets), bl.make_view("Gold", "Commodities", 0.01, 0.3, baskets)]
    P, Q, confidence = bl.build_views(views, prior["lines"], prior["implied_mu"])
    mu_bar = [bl.posterior_returns(prior["implied_mu"], prior["cov_matrix"], P, Q, bl.omega_from_confidence(P, prior["cov_matrix"], confidence, tau), tau)
              for tau in (0.05, 2)]
    assert np.allclose(mu_bar[0], mu_bar[1])


def test_a_view_is_a_strength_over_what_the_saa_assumes(prior, saa_result):
    """A view says the gap assumed by the SAA plus the strength, and its weights add up to 0 (what is bought is sold)."""
    baskets = bl.view_baskets(saa_result)
    views = [bl.make_view("Equity", "Gov. Bonds", 0.02, 0.5, baskets), bl.make_view("Gold", "Commodities", 0.01, 0.5, baskets)]
    P, Q, confidence = bl.build_views(views, prior["lines"], prior["implied_mu"])
    assert np.allclose(Q, P @ prior["implied_mu"] + [0.02, 0.01])
    assert np.allclose(P.sum(axis = 1), 0)


def test_assumed_return_is_the_prior_used_for_the_views(prior, saa_result):
    """The return shown as "assumed" is the one that build_views uses to build the view."""
    baskets = bl.view_baskets(saa_result)
    implied_mu = pd.Series(prior["implied_mu"], index = prior["lines"])
    for a, b in [("Equity", "Gov. Bonds"), ("Emerging Markets Equity", "US Large Cap Equity")]:
        view = bl.make_view(a, b, 0.02, 0.5, baskets)
        P, Q, confidence = bl.build_views([view], prior["lines"], prior["implied_mu"])
        assert np.isclose(bl.assumed_return(a, b, implied_mu, baskets), P[0] @ prior["implied_mu"])


def test_a_view_compares_two_classes_two_markets_or_two_sectors(saa_result):
    """A class against a class, a market against a market, a sector against a sector: a market against its own class,
    a sector against US Large Cap, or a market alone, is refused."""
    baskets = bl.view_baskets(saa_result)
    assert bl.can_compare("Equity", "Gov. Bonds", baskets) and bl.can_compare("Gold", "Commodities", baskets)
    assert bl.can_compare("US Information Technology Sector", "US Health Care Sector", baskets)
    assert not bl.can_compare("US Large Cap Equity", "Equity", baskets)
    assert not bl.can_compare("US Information Technology Sector", "US Large Cap Equity", baskets)
    assert not bl.can_compare("US Information Technology Sector", "Gold", baskets)
    assert not bl.can_compare("Gold", "Gold", baskets)
    with pytest.raises(ValueError):
        bl.make_view("US Large Cap Equity", "Equity", 0.02, 0.5, baskets)
    specs = [{"a": "Gold", "b": None, "size": 0.05, "confidence": 0.5},                 # an old absolute view
             {"a": "US Large Cap Equity", "b": "Equity", "size": 0.02, "confidence": 0.5},
             {"a": "Gold", "b": "Commodities", "size": 0.02, "confidence": 0.5}]
    assert [view.label for view in bl.views_from_specs(specs, baskets)] == ["Gold beats Commodities by 2.0% more than assumed"]


def test_a_view_can_be_about_the_rest_of_the_portfolio(saa_result):
    """Any choice can be compared with the portfolio (the SAA without its cash, rescaled to 1), in both directions."""
    baskets = bl.view_baskets(saa_result, "Balanced")
    x0 = saa_result["held_weights"].loc["Balanced", baskets.index]
    assert np.allclose(baskets[bl.PORTFOLIO], x0 / x0.sum()) and np.isclose(baskets[bl.PORTFOLIO].sum(), 1)
    for a in ["Equity", "Gold", "US Large Cap Equity", "US Information Technology Sector"]:
        assert bl.can_compare(a, bl.PORTFOLIO, baskets) and bl.can_compare(bl.PORTFOLIO, a, baskets)
    assert not bl.can_compare(bl.PORTFOLIO, bl.PORTFOLIO, baskets)
    assert not bl.can_compare("Gold", bl.PORTFOLIO, bl.view_baskets(saa_result))                # no profile given: no portfolio to compare with
    view = bl.make_view("Gold", bl.PORTFOLIO, 0.02, 0.5, baskets)
    expected = -baskets[bl.PORTFOLIO]
    expected["Gold"] += 1
    assert np.allclose(pd.Series(dict(view.weights)).reindex(baskets.index, fill_value = 0), expected)


def test_every_view_adds_up_to_zero(saa_result):
    """Whatever the two choices, what a view buys is paid by what it sells: each row of P adds up to 0."""
    baskets = bl.view_baskets(saa_result, "Balanced")
    lines = list(baskets.index)
    pairs = [(a, b) for a in baskets.columns for b in baskets.columns if bl.can_compare(a, b, baskets)]
    assert len(pairs) > 100
    views = [bl.make_view(a, b, 0.02, 0.5, baskets) for a, b in pairs]
    P, Q, confidence = bl.build_views(views, lines, np.zeros(len(lines)))
    assert np.allclose(P.sum(axis = 1), 0)
    with pytest.raises(ValueError):                                                              # a card that does not add up to 0 is refused
        bl.build_views([bl.View("bad", (("Gold", 1.0),), 0.02, 0.5)], lines, np.zeros(len(lines)))


def test_the_summary_under_a_view(prior, saa_result):
    """Gap assumed by the SAA, gap aimed at by the view, and gap after Black-Litterman: it moves by the fraction c of the strength."""
    baskets = bl.view_baskets(saa_result, "Balanced")
    view = bl.make_view("Gold", "Commodities", 0.02, 0.5, baskets)
    P, Q, mu_bar = posterior_of_one_view(prior, saa_result, view)
    n = bl.view_summary("Gold", "Commodities", 0.02, pd.Series(prior["implied_mu"], index = prior["lines"]),
                        pd.Series(mu_bar, index = prior["lines"]), baskets)
    assert np.isclose(n["assumed"], n["return_a"] - n["return_b"]) and np.isclose(n["target"], n["assumed"] + 0.02)
    assert np.isclose(n["posterior"], n["assumed"] + 0.5 * 0.02)


def test_class_baskets_sum_to_one(saa_result):
    """A class is a basket of lines: its weights sum to 1, so a relative view between two classes sums to 0."""
    baskets = bl.view_baskets(saa_result)
    assert np.allclose(baskets.sum(), 1)
    view = bl.make_view("Equity", "Credit", 0.01, 0.5, baskets)
    assert np.isclose(sum(weight for name, weight in view.weights), 0)


def test_momentum_view_is_top_third_against_bottom_third(saa_result):
    """The third of the markets shown with the best momentum beats the third with the worst; US Large Cap counts as one market."""
    R = saa_result["returns"]
    top, bottom = bl.momentum_groups(R)
    n = len(R.columns) // 3
    assert len(top) == len(bottom) == n
    momentum = bl.momentum_12_1(R)
    assert momentum[top].min() >= momentum[bottom].max()          # every market of the top group did better than every one of the bottom group
    baskets = bl.view_baskets(saa_result)
    view = bl.momentum_view(R, baskets)
    expected = (baskets[top].mean(axis = 1) - baskets[bottom].mean(axis = 1))
    assert np.allclose(pd.Series(dict(view.weights)).reindex(baskets.index, fill_value = 0), expected)
    assert np.isclose(sum(weight for name, weight in view.weights), 0)


def test_baskets_live_on_the_lines_held(saa_result):
    """Every choice is a basket of the lines held that adds up to 1; US Large Cap is the S&P 500 basket of the sectors."""
    baskets = bl.view_baskets(saa_result)
    assert list(baskets.index) == list(saa_result["S_held"].columns)
    assert np.allclose(baskets.sum(), 1)
    us = baskets["US Large Cap Equity"]
    assert np.allclose(us[bl.SECTORS], saa_result["us_weights"][bl.SECTORS] / saa_result["us_weights"][bl.SECTORS].sum())


def test_views_from_specs_drops_the_views_that_do_not_apply_to_the_client():
    """A view on the Swiss bonds does not apply to a USD client, who does not hold them."""
    usd = saa.build_saa("USD")
    baskets = bl.view_baskets(usd)
    specs = [{"id": 1, "a": "Swiss Gov Bonds 7-10Y", "b": None, "size": 0.03, "confidence": 0.5},
             {"id": 2, "a": "Gold", "b": "Commodities", "size": 0.02, "confidence": 0.5}]
    views = bl.views_from_specs(specs, baskets)
    assert len(views) == 1 and views[0].label.startswith("Gold beats")


def test_views_from_specs_adds_the_momentum_view_on_request(saa_result):
    baskets = bl.view_baskets(saa_result)
    assert bl.views_from_specs([], baskets) == []
    views = bl.views_from_specs([], baskets, 0.4, saa_result["returns"])
    assert len(views) == 1 and views[0].label.startswith("Momentum") and views[0].confidence == 0.4


def test_momentum_skips_the_most_recent_month(saa_result):
    """The return of the most recent month is not used."""
    R = saa_result["returns"].copy()
    before = bl.momentum_12_1(R)
    R.iloc[-1] = R.iloc[-1] + 0.5
    assert np.allclose(bl.momentum_12_1(R), before)
