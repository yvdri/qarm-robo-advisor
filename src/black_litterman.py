"""Black-Litterman: from the client's views to a new portfolio.

The idea in a few words. The SAA is our starting point: we work out which expected returns it implicitly
assumes. Then we mix these returns with the client's views, which gives new expected returns. Finally we
look for the portfolio that fits the new returns without moving too far away from the SAA.

The file has three parts:
1. Inputs. A view is kept on a small card (View). make_view fills a card from what the client entered, and
   build_views turns a list of cards into the numbers the formulas need (P, Q and the confidence).
2. Calculations. The returns assumed by the SAA, the uncertainty of each view, the new expected returns,
   and a momentum view for a client who has no opinion.
3. build_taa. It runs everything in order and puts the results in one dictionary, which the pages display.

Nothing here knows about Streamlit: the pages collect the inputs and call these functions.
"""

from typing import NamedTuple

import numpy as np
import pandas as pd

from src import optimization, risk

TAU = 0.05                                                  # uncertainty on the assumed returns (with our omega, its value does not change the result)
TE_MAX = {"Conservative": 0.01, "Balanced": 0.02, "Dynamic": 0.03}          # how far each profile may move away from its SAA (tracking error)
STRENGTHS = {"Slightly": 0.01, "Moderately": 0.02, "Strongly": 0.04}        # what "slightly", "moderately", "strongly" mean, per year
START_ABOVE = 0.02                                          # a new absolute view starts 2% above the return that the SAA assumes
MOMENTUM_SIZE = 0.02                                        # momentum view: the top third beats the bottom third by 2% more than assumed
MOMENTUM_CONFIDENCE = 0.4


class View(NamedTuple):
    """The card of one view: it holds what the client entered.

    label: the sentence shown on the page.
    weights: which markets the view is about, e.g. (("Gold", 1.0),), or +1 on the market we like and -1 on the other
             for a relative view.
    relative: True for "A beats B", False for "A returns x".
    size: the expected return per year (absolute view), or how much more than the SAA assumes (relative view).
    confidence: between 0 (ignore the view) and 1 (trust it fully).
    """

    label: str
    weights: tuple
    relative: bool
    size: float
    confidence: float


def historical_sharpe(x0, cov_matrix, mu_hat, rf):
    """Sharpe ratio of the SAA on past data: its return above cash, per unit of risk.

    Cash does not change it, so we compute it on the risky part rescaled to 1.
    """
    x_RB = x0 / x0.sum()
    SR_x0 = (x_RB @ mu_hat - rf) / np.sqrt(x_RB @ cov_matrix @ x_RB)
    return SR_x0


def implied_returns(x0, cov_matrix, SR_x0, rf):
    """Expected return that the SAA implicitly assumes for each line, and the risk aversion that goes with them.

    We suppose that the SAA is the best portfolio for the client: these are the returns that make it the best one.
    """
    vol_x0 = np.sqrt(x0 @ cov_matrix @ x0)                              # volatility of the SAA, cash included
    implied_phi = SR_x0 / vol_x0
    implied_mu = rf + SR_x0 * (cov_matrix @ x0) / vol_x0
    return implied_phi, implied_mu


def gamma_matrix(tau, cov_matrix):
    """How uncertain we are about the assumed returns: tau times the covariance matrix."""
    gamma_matrix = tau * cov_matrix
    return gamma_matrix


def omega_from_confidence(P, cov_matrix, confidence, tau = TAU):
    """How uncertain each view is, from the client's confidence (the matrix omega).

    The more confident the client, the smaller the uncertainty. A confidence of 100% is capped at 99.9% so that the
    calculation always works, even when two views overlap.
    """
    confidence = np.minimum(confidence, 0.999)
    omega = np.diag((1 - confidence) / confidence * np.diag(P @ gamma_matrix(tau, cov_matrix) @ P.T))
    return omega


def posterior_returns(implied_mu, cov_matrix, P, Q, omega, tau = TAU):
    """New expected returns once the views are taken into account.

    It is a compromise between the returns that the SAA assumes and what the views say: the more confident a view,
    the closer we get to it. Without views, the returns do not change.
    """
    if len(Q) == 0:
        return implied_mu
    disequilibrium = Q - P @ implied_mu                                  # gap between what the views say and what the SAA assumes
    mu_bar = implied_mu + gamma_matrix(tau, cov_matrix) @ P.T @ np.linalg.inv(P @ gamma_matrix(tau, cov_matrix) @ P.T + omega) @ disequilibrium
    return mu_bar


def view_baskets(A):
    """What a view can be about: each asset class (a basket of lines) and each line on its own.

    One column per choice, with the weights of the lines inside it.
    """
    each_line = pd.DataFrame(np.eye(len(A)), index = A.index, columns = A.index)
    return pd.concat([A, each_line], axis = 1)


def make_view(a, b, size, confidence, baskets):
    """Fills the card of a view with what the client entered. a and b are columns of baskets.

    With b: "a beats b by size more than the SAA assumes". Without b (b = None): "a returns size per year".
    """
    if b is None:
        p = baskets[a]
        label = f"{a} returns {size:.1%} per year"
    else:
        p = baskets[a] - baskets[b]
        label = f"{a} beats {b} by {size:.1%} more than assumed"
    weights = tuple((name, weight) for name, weight in p.items() if weight != 0)
    return View(label, weights, b is not None, size, confidence)


def assumed_return(a, b, prior, baskets):
    """Return per year that the SAA assumes for a (a line or an asset class), or for the gap between a and b.

    prior is the implied_mu of the SAA, one value per line.
    """
    p = baskets[a] if b is None else baskets[a] - baskets[b]
    return p @ prior


def start_size(a, b, prior, baskets):
    """Where a new view starts on its slider.

    A relative view starts at the "Moderately" strength. An absolute view starts 2% above the return that the SAA
    assumes for a, rounded to 0.5%.
    """
    if b is not None:
        return STRENGTHS["Moderately"]
    return round(200 * (assumed_return(a, None, prior, baskets) + START_ABOVE)) / 200


def views_from_specs(specs, baskets, momentum_confidence = None, R = None):
    """Turns what the page stored (one small dictionary per view) into cards.

    A view about a line that the client does not hold (e.g. Swiss bonds for a USD client) is dropped.
    The momentum view is added when a confidence is given for it.
    """
    views = [make_view(spec["a"], spec["b"], spec["size"], spec["confidence"], baskets) for spec in specs
             if spec["a"] in baskets.columns and (spec["b"] is None or spec["b"] in baskets.columns)]
    if momentum_confidence is not None:
        views.append(momentum_view(R, confidence = momentum_confidence))
    return views


def build_views(views, lines, implied_mu):
    """Translates the cards into what the formulas need: P (which markets), Q (what each view says) and the confidence.

    For a relative view, Q is the gap that the SAA assumes plus the strength the client chose.
    """
    P = np.zeros((len(views), len(lines)))
    for k, view in enumerate(views):
        for name, weight in view.weights:
            P[k, lines.index(name)] = weight
    Q = np.array([P[k] @ implied_mu + view.size if view.relative else view.size for k, view in enumerate(views)])
    confidence = np.array([view.confidence for view in views])
    return P, Q, confidence


def momentum_12_1(R):
    """Momentum of each line: its return over the last 12 months, leaving out the most recent month."""
    momentum = (1 + R.iloc[-12:-1]).prod() - 1
    return momentum


def momentum_view(R, size = MOMENTUM_SIZE, confidence = MOMENTUM_CONFIDENCE):
    """A ready-made view for a client who has no opinion: the third of the lines with the best momentum
    beats the third with the worst."""
    ranking = momentum_12_1(R).sort_values(ascending = False)
    n = len(ranking) // 3                                                # number of lines in the top and in the bottom group
    weights = tuple([(name, 1 / n) for name in ranking.index[:n]] + [(name, -1 / n) for name in ranking.index[-n:]])
    return View("Momentum: top third beats bottom third", weights, True, size, confidence)


def build_taa(saa_result, profile, views, te_max = None):
    """Runs everything for one profile and returns the results in one dictionary, ready to be displayed.

    Steps: the returns assumed by the SAA, then the client's views, then the new expected returns, then the best
    portfolio that stays close to the SAA. Views with a confidence of 0 are ignored.

    The dictionary holds:
    - weights: the weights of the SAA and of the portfolio with views, line by line
    - returns: the expected return of each line before and after the views
    - views: for each view, the return assumed by the SAA, what the client said, the confidence and the result
    - expected_return, vol, cash: for the SAA and for the portfolio with views
    - te, te_max: tracking error of the new portfolio, and the limit of the profile
    - metrics: extra return expected from the views, and information ratio
    - risk, target_vol, SR_x0, implied_phi: share of the risk of each line, volatility target of the profile, and
      Sharpe ratio and risk aversion of the SAA
    """
    S_lines = saa_result["S_lines"]
    lines = list(S_lines.columns)
    cov_matrix = S_lines.values
    x0 = saa_result["line_weights"].loc[profile, lines].values           # risky weights of the SAA
    mu_hat = saa_result["mu_hat"][lines].values
    rf = saa_result["rf"]
    te_max = TE_MAX[profile] if te_max is None else te_max

    SR_x0 = historical_sharpe(x0, cov_matrix, mu_hat, rf)
    implied_phi, implied_mu = implied_returns(x0, cov_matrix, SR_x0, rf)

    used = [view for view in views if view.confidence > 0]
    P, Q, confidence = build_views(used, lines, implied_mu)
    omega = omega_from_confidence(P, cov_matrix, confidence) if used else None
    mu_bar = posterior_returns(implied_mu, cov_matrix, P, Q, omega)

    optimized_weights = optimization.solve_QP(mu_bar, cov_matrix, rf, 1 / implied_phi, x0, te_max)

    return {
        "weights": pd.DataFrame({"SAA": x0, "With views": optimized_weights}, index = lines),
        "risk": pd.DataFrame({"SAA": risk.risk_contributions(x0, cov_matrix), "With views": risk.risk_contributions(optimized_weights, cov_matrix)}, index = lines),
        "returns": pd.DataFrame({"Prior": implied_mu, "Posterior": mu_bar}, index = lines),
        "views": pd.DataFrame({"view": [view.label for view in used], "prior": P @ implied_mu, "target": Q,
                               "confidence": confidence, "posterior": P @ mu_bar}),
        "expected_return": pd.Series({"SAA": x0 @ mu_bar + (1 - x0.sum()) * rf,
                                      "With views": optimized_weights @ mu_bar + (1 - optimized_weights.sum()) * rf}),
        "cash": pd.Series({"SAA": 1 - x0.sum(), "With views": 1 - optimized_weights.sum()}),
        "vol": pd.Series({"SAA": np.sqrt(x0 @ cov_matrix @ x0), "With views": np.sqrt(optimized_weights @ cov_matrix @ optimized_weights)}),
        "target_vol": saa_result["target_vol"][profile],
        "te": optimization.tracking_error(optimized_weights, x0, cov_matrix), "te_max": te_max,
        "SR_x0": SR_x0, "implied_phi": implied_phi,
        "metrics": optimization.active_metrics(optimized_weights, x0, mu_bar, cov_matrix, rf),
    }
