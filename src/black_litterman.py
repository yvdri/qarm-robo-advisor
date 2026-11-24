"""Black-Litterman: from the client's views to a new portfolio.

The idea in a few words. The SAA is our starting point: we work out which expected returns it implicitly
assumes. Then we mix these returns with the client's views, which gives new expected returns. Finally we
look for the portfolio that fits the new returns without moving too far away from the SAA.

The file has three parts:
1. Inputs. A view is kept on a small card (View). Every view is relative: "a beats b", between two asset classes,
   two markets or two S&P 500 sectors, so what the portfolio buys (a) is paid by what it sells (b) and nothing
   else moves. Black-Litterman works on the lines held, the 11 sectors apart (US Large Cap is their basket).
   make_view fills a card from what the client entered, and build_views turns a list of cards into the numbers
   the formulas need (P, Q and the confidence).
2. Calculations. The returns assumed by the SAA, the uncertainty of each view, the new expected returns,
   and a momentum view for a client who has no opinion.
3. build_taa. It runs everything in order and puts the results in one dictionary, which the pages display.

Nothing here knows about Streamlit: the pages collect the inputs and call these functions.
"""

from typing import NamedTuple

import numpy as np
import pandas as pd

from src import optimization, risk
from src.saa import SECTORS, US_LINE, by_line

TAU = 0.05                                                  # uncertainty on the assumed returns (with our omega, its value does not change the result)
TE_MAX = {"Conservative": 0.01, "Balanced": 0.02, "Dynamic": 0.03}          # how far each profile may move away from its SAA (tracking error)
STRENGTHS = {"Slightly": 0.01, "Moderately": 0.02, "Strongly": 0.04}        # what "slightly", "moderately", "strongly" mean, per year
MOMENTUM_SIZE = 0.02                                        # momentum view: the top third beats the bottom third by 2% more than assumed
MOMENTUM_CONFIDENCE = 0.4


class View(NamedTuple):
    """The card of one view: it holds what the client entered.

    label: the sentence shown on the page.
    weights: which markets the view is about: + on the market we like, - on the other (they add up to 0).
    size: how much more than the SAA assumes the first market beats the second, per year.
    confidence: between 0 (ignore the view) and 1 (trust it fully).
    """

    label: str
    weights: tuple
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


def view_baskets(saa_result):
    """What a view can be about: each asset class, each market shown, and each S&P 500 sector.

    One column per choice, with the weights of the lines held inside it (one row per line held). A class is a
    basket of lines, US Large Cap is the basket of the 11 sectors (today's S&P 500 weights), the other markets and
    the sectors are one line each.
    """
    A_held = saa_result["A_held"]
    held = A_held.index
    us = saa_result["us_weights"][SECTORS]
    markets = pd.DataFrame({name: (held == name).astype(float) for name in saa_result["A"].index if name != US_LINE}, index = held)
    markets.insert(0, US_LINE, us.reindex(held, fill_value = 0.0) / us.sum())
    sectors = pd.DataFrame({name: (held == name).astype(float) for name in SECTORS}, index = held)
    return pd.concat([A_held, markets, sectors], axis = 1)


def level(name):
    """"sector" for an S&P 500 sector, "class" for an asset class, "market" for the other choices (e.g. Gold)."""
    if name in SECTORS:
        return "sector"
    return "class" if name in ("Equity", "Gov. Bonds", "Credit", "Alternatives") else "market"


def can_compare(a, b, baskets):
    """A view compares two different choices of the same level: two asset classes, two markets or two sectors.

    A market against its own class is not allowed: "US Large Cap beats Equity" would also be about US Large Cap
    inside Equity, so its 2% would in fact mean much more. The same holds for a sector against US Large Cap.
    """
    return a != b and a in baskets.columns and b in baskets.columns and level(a) == level(b)


def make_view(a, b, size, confidence, baskets):
    """Fills the card of the view "a beats b by size more than the SAA assumes". a and b are columns of baskets."""
    if not can_compare(a, b, baskets):
        raise ValueError(f"A view compares two asset classes, two markets or two sectors: {a} and {b} cannot be compared.")
    p = baskets[a] - baskets[b]
    weights = tuple((name, weight) for name, weight in p.items() if weight != 0)
    return View(f"{a} beats {b} by {size:.1%} more than assumed", weights, size, confidence)


def assumed_return(a, b, prior, baskets):
    """Gap per year between a and b that the SAA assumes. prior is the implied_mu of the SAA, one value per line held."""
    return (baskets[a] - baskets[b]) @ prior


def views_from_specs(specs, baskets, momentum_confidence = None, R = None):
    """Turns what the page stored (one small dictionary per view) into cards.

    A view that cannot be built is dropped, e.g. about a line that the client does not hold (Swiss bonds for a USD
    client). The momentum view is added when a confidence is given for it.
    """
    views = [make_view(spec["a"], spec["b"], spec["size"], spec["confidence"], baskets) for spec in specs
             if spec["b"] is not None and can_compare(spec["a"], spec["b"], baskets)]
    if momentum_confidence is not None:
        views.append(momentum_view(R, baskets, confidence = momentum_confidence))
    return views


def build_views(views, lines, implied_mu):
    """Translates the cards into what the formulas need: P (which markets), Q (what each view says) and the confidence.

    Q is the gap that the SAA assumes plus the strength the client chose.
    """
    P = np.zeros((len(views), len(lines)))
    for k, view in enumerate(views):
        for name, weight in view.weights:
            P[k, lines.index(name)] = weight
    Q = np.array([P[k] @ implied_mu + view.size for k, view in enumerate(views)])
    confidence = np.array([view.confidence for view in views])
    return P, Q, confidence


def momentum_12_1(R):
    """Momentum of each line: its return over the last 12 months, leaving out the most recent month."""
    momentum = (1 + R.iloc[-12:-1]).prod() - 1
    return momentum


def momentum_groups(R):
    """The third of the markets shown with the best momentum, and the third with the worst (R: returns of the markets shown)."""
    ranking = momentum_12_1(R).sort_values(ascending = False)
    n = len(ranking) // 3                                                # number of markets in the top and in the bottom group
    return list(ranking.index[:n]), list(ranking.index[-n:])


def momentum_view(R, baskets, size = MOMENTUM_SIZE, confidence = MOMENTUM_CONFIDENCE):
    """A ready-made view for a client who has no opinion: the third of the markets with the best momentum
    beats the third with the worst. US Large Cap counts as one market (its sectors in the S&P 500 weights)."""
    top, bottom = momentum_groups(R)
    p = baskets[top].mean(axis = 1) - baskets[bottom].mean(axis = 1)
    weights = tuple((name, weight) for name, weight in p.items() if weight != 0)
    return View("Momentum: top third beats bottom third", weights, size, confidence)


def build_taa(saa_result, profile, views, te_max = None):
    """Runs everything for one profile and returns the results in one dictionary, ready to be displayed.

    Steps: the returns assumed by the SAA, then the client's views, then the new expected returns, then the best
    portfolio that stays close to the SAA. Views with a confidence of 0 are ignored.

    Black-Litterman runs on the lines held (the 11 sectors apart). The results are shown by market, the sectors
    added up in US Large Cap (its return is the one of the S&P 500 basket); "sectors" gives the detail.

    The dictionary holds:
    - weights: the weights of the SAA and of the portfolio with views, market by market
    - returns: the expected return of each market before and after the views
    - sectors: for each sector, its weight in the SAA and with views, and its expected return before and after
    - weights_held, returns_held: the same as weights and returns, line held by line held
    - views: for each view, the gap assumed by the SAA, what the client said, the confidence and the result
    - expected_return, vol, cash: for the SAA and for the portfolio with views
    - te, te_max: tracking error of the new portfolio, and the limit of the profile
    - metrics: extra return expected from the views, and information ratio
    - risk, target_vol, SR_x0, implied_phi: share of the risk of each line, volatility target of the profile, and
      Sharpe ratio and risk aversion of the SAA
    """
    S_held = saa_result["S_held"]
    lines = list(S_held.columns)                                         # lines held, the 11 sectors apart
    cov_matrix = S_held.values
    x0 = saa_result["held_weights"].loc[profile, lines].values           # risky weights of the SAA
    rf = saa_result["rf"]
    te_max = TE_MAX[profile] if te_max is None else te_max

    # Sharpe ratio of the SAA on the markets shown: their past returns are the true S&P 500 (its sector weights of the time)
    shown = list(saa_result["S_lines"].columns)
    SR_x0 = historical_sharpe(saa_result["line_weights"].loc[profile, shown].values, saa_result["S_lines"].values,
                              saa_result["mu_hat"][shown].values, rf)
    implied_phi, implied_mu = implied_returns(x0, cov_matrix, SR_x0, rf)

    used = [view for view in views if view.confidence > 0]
    P, Q, confidence = build_views(used, lines, implied_mu)
    omega = omega_from_confidence(P, cov_matrix, confidence) if used else None
    mu_bar = posterior_returns(implied_mu, cov_matrix, P, Q, omega)

    fixed = ~(P != 0).any(axis = 0)                                      # lines that no view is about keep their SAA weight
    optimized_weights = optimization.solve_QP(mu_bar, cov_matrix, rf, 1 / implied_phi, x0, te_max, fixed)

    weights_held = pd.DataFrame({"SAA": x0, "With views": optimized_weights}, index = lines)
    risk_held = pd.DataFrame({"SAA": risk.risk_contributions(x0, cov_matrix), "With views": risk.risk_contributions(optimized_weights, cov_matrix)}, index = lines)
    returns_held = pd.DataFrame({"Prior": implied_mu, "Posterior": mu_bar}, index = lines)
    us = view_baskets(saa_result)[US_LINE]                               # the S&P 500 basket of the sectors
    returns = returns_held.drop(index = SECTORS)
    returns.loc[US_LINE] = us @ returns_held
    shown = list(by_line(weights_held.T).columns)                        # markets shown, US Large Cap first

    return {
        "weights": by_line(weights_held.T).T,
        "risk": by_line(risk_held.T).T,
        "returns": returns.loc[shown],
        "sectors": pd.concat([weights_held.loc[SECTORS], returns_held.loc[SECTORS]], axis = 1),
        "weights_held": weights_held, "returns_held": returns_held,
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
