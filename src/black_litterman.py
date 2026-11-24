"""Black-Litterman: from the client's views to a new portfolio.

We start from the SAA and work out the returns it assumes, mix them with the views to get new expected returns,
and look for the portfolio that fits them without moving too far from the SAA. build_taa runs all of this.

The choices that are ours (baskets, Q, omega, the tracking-error limit, fixed cash, relative views only) are
explained at the end of notebooks/04_black_litterman.ipynb, in section 7. No Streamlit in this file.
"""

from typing import NamedTuple

import numpy as np
import pandas as pd

from src import optimization, risk
from src.saa import SECTORS, US_LINE, by_line

TAU = 0.05                                                  # any value gives the same result: it cancels out (see omega_from_confidence)
TE_MAX = {"Conservative": 0.01, "Balanced": 0.02, "Dynamic": 0.03}          # tracking error limit of each profile
STRENGTHS = {"Slightly": 0.01, "Moderately": 0.02, "Strongly": 0.04}        # what the three strengths mean, per year
MOMENTUM_SIZE = 0.02                                        # momentum view: the top third beats the bottom third by 2% more than assumed
MOMENTUM_CONFIDENCE = 0.4
PORTFOLIO = "Portfolio"                                     # the risky part of the SAA, rescaled to 1: "a beats the rest of the portfolio"


class View(NamedTuple):
    """What the client entered for one view.

    label: the sentence shown on the page. weights: the markets it is about (+ on the one we like, - on the other,
    adding up to 0). size: how much more than the SAA assumes, per year. confidence: from 0 to 1.
    """

    label: str
    weights: tuple
    size: float
    confidence: float


def historical_sharpe(x0, cov_matrix, mu_hat, rf):
    """Sharpe ratio of the SAA on past data. Cash doesn't change it, so we use the risky part rescaled to 1."""
    x_RB = x0 / x0.sum()
    SR_x0 = (x_RB @ mu_hat - rf) / np.sqrt(x_RB @ cov_matrix @ x_RB)
    return SR_x0


def implied_returns(x0, cov_matrix, SR_x0, rf):
    """The returns that make the SAA the best portfolio (implied_mu), and the risk aversion that goes with them."""
    vol_x0 = np.sqrt(x0 @ cov_matrix @ x0)                              # volatility of the SAA, cash included
    implied_phi = SR_x0 / vol_x0
    implied_mu = rf + SR_x0 * (cov_matrix @ x0) / vol_x0
    return implied_phi, implied_mu


def gamma_matrix(tau, cov_matrix):
    """tau times the covariance matrix: how unsure we are about the assumed returns."""
    gamma_matrix = tau * cov_matrix
    return gamma_matrix


def omega_from_confidence(P, cov_matrix, confidence, tau = TAU):
    """Turns the confidence of each view into its uncertainty (the matrix omega)."""
    confidence = np.minimum(confidence, 0.999)                           # at 100% omega would be 0 and the inversion could fail
    # a client can say how sure they are, not give a variance. So omega is chosen to give the view the weight c in the mix
    # with the SAA (c = 50% means as much as the SAA). tau is in gamma and in omega, so it cancels out
    omega = np.diag((1 - confidence) / confidence * np.diag(P @ gamma_matrix(tau, cov_matrix) @ P.T))
    return omega


def posterior_returns(implied_mu, cov_matrix, P, Q, omega, tau = TAU):
    """New expected returns: a mix of what the SAA assumes and what the views say. Without views, no change."""
    if len(Q) == 0:
        return implied_mu
    disequilibrium = Q - P @ implied_mu                                  # gap between what the views say and what the SAA assumes
    mu_bar = implied_mu + gamma_matrix(tau, cov_matrix) @ P.T @ np.linalg.inv(P @ gamma_matrix(tau, cov_matrix) @ P.T + omega) @ disequilibrium
    return mu_bar


def view_baskets(saa_result, profile = None):
    """What a view can be about, as baskets: one column per choice, with the weight of each line held inside it.

    A class is its lines, US Large Cap is its 11 sectors (S&P 500 weights), a market or a sector is one line.
    "Portfolio" is the SAA without its cash, rescaled to 1 (only added when the profile is given).
    """
    A_held = saa_result["A_held"]
    held = A_held.index
    us = saa_result["us_weights"][SECTORS]
    markets = pd.DataFrame({name: (held == name).astype(float) for name in saa_result["A"].index if name != US_LINE}, index = held)
    markets.insert(0, US_LINE, us.reindex(held, fill_value = 0.0) / us.sum())
    sectors = pd.DataFrame({name: (held == name).astype(float) for name in SECTORS}, index = held)
    baskets = pd.concat([A_held, markets, sectors], axis = 1)
    if profile is not None:
        x0 = saa_result["held_weights"].loc[profile, held]
        baskets[PORTFOLIO] = x0 / x0.sum()
    return baskets


def level(name):
    """Kind of choice: sector, class, portfolio, or market (Gold, Europe...)."""
    if name in SECTORS:
        return "sector"
    if name == PORTFOLIO:
        return "portfolio"
    return "class" if name in ("Equity", "Gov. Bonds", "Credit", "Alternatives") else "market"


def can_compare(a, b, baskets):
    """Two different choices of the same kind, or any choice against the portfolio.

    We refuse a market against its own class ("US Large Cap beats Equity"), or a sector against US Large Cap:
    it would be on both sides of the view.
    """
    if a == b or a not in baskets.columns or b not in baskets.columns:
        return False
    return PORTFOLIO in (a, b) or level(a) == level(b)


def make_view(a, b, size, confidence, baskets):
    """Notes the client's view "a beats b by size more than the SAA assumes" on a card. a and b are columns of baskets."""
    if not can_compare(a, b, baskets):
        raise ValueError(f"A view compares two asset classes, two markets, two sectors, or one choice with the portfolio: {a} and {b} cannot be compared.")
    # a row of P is the first basket minus the second. The weights inside each basket are fixed (US large caps = their
    # sectors, Equity = its lines...), so a view is spread the way the market is made, not by hand
    p = baskets[a] - baskets[b]
    if not np.isclose(p.sum(), 0):
        raise ValueError(f"A view must add up to 0, what is bought is paid by what is sold: {a} and {b} do not.")
    weights = tuple((name, weight) for name, weight in p.items() if weight != 0)
    return View(f"{a} beats {b} by {size:.1%} more than assumed", weights, size, confidence)


def assumed_return(a, b, prior, baskets):
    """Gap per year between a and b that the SAA assumes (prior is implied_mu, one value per line held)."""
    return (baskets[a] - baskets[b]) @ prior


def view_summary(a, b, size, prior, posterior, baskets):
    """Numbers shown under a view: the return of a and b assumed by the SAA, their gap, the gap the view aims at,
    and the gap after Black-Litterman."""
    return_a, return_b = baskets[a] @ prior, baskets[b] @ prior
    return {"return_a": return_a, "return_b": return_b, "assumed": return_a - return_b, "target": return_a - return_b + size,
            "posterior": (baskets[a] - baskets[b]) @ posterior}


def views_from_specs(specs, baskets, momentum_confidence = None, R = None):
    """Translates what the page stored (one dictionary per view) into cards.

    A view on a line the client doesn't hold (Swiss bonds for a USD client) is dropped. A momentum view is added
    if a confidence is given for it.
    """
    views = [make_view(spec["a"], spec["b"], spec["size"], spec["confidence"], baskets) for spec in specs
             if spec["b"] is not None and can_compare(spec["a"], spec["b"], baskets)]
    if momentum_confidence is not None:
        views.append(momentum_view(R, baskets, confidence = momentum_confidence))
    return views


def build_views(views, lines, implied_mu):
    """Translates the cards into the numbers the formulas need: P, Q and the confidence of each view."""
    P = np.zeros((len(views), len(lines)))
    for k, view in enumerate(views):
        for name, weight in view.weights:
            P[k, lines.index(name)] = weight
    if not np.allclose(P.sum(axis = 1), 0):
        raise ValueError("Every view must add up to 0: what is bought is paid by what is sold.")
    # Q is not typed by the client: they can't know the gap that the SAA already assumes between two markets.
    # So Q = what the SAA assumes (P @ implied_mu) + the strength they chose. A strength of 0 changes nothing
    Q = np.array([P[k] @ implied_mu + view.size for k, view in enumerate(views)])
    confidence = np.array([view.confidence for view in views])
    return P, Q, confidence


def momentum_12_1(R):
    """Return of each line over the last 12 months, without the most recent month."""
    momentum = (1 + R.iloc[-12:-1]).prod() - 1
    return momentum


def momentum_groups(R):
    """The third of the markets with the best momentum, and the third with the worst."""
    ranking = momentum_12_1(R).sort_values(ascending = False)
    n = len(ranking) // 3                                                # number of markets in the top and in the bottom group
    return list(ranking.index[:n]), list(ranking.index[-n:])


def momentum_view(R, baskets, size = MOMENTUM_SIZE, confidence = MOMENTUM_CONFIDENCE):
    """A ready-made view for a client with no opinion: the best third of the markets beats the worst third."""
    top, bottom = momentum_groups(R)
    p = baskets[top].mean(axis = 1) - baskets[bottom].mean(axis = 1)
    weights = tuple((name, weight) for name, weight in p.items() if weight != 0)
    return View("Momentum: top third beats bottom third", weights, size, confidence)


def build_taa(saa_result, profile, views, te_max = None):
    """Runs everything for one profile and returns the results in a dictionary for the pages (keys at the bottom).

    We work on the lines held (the 11 sectors apart). The results are added up by market, and "sectors" keeps the
    detail. Views with a confidence of 0 are ignored.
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
