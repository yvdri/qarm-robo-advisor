"""Black-Litterman (TAA): prior from the SAA, views of the client and posterior returns.

Same method and same names as the lab LN4 (``Lab - Black Litterman - LN4 - Solutions.ipynb``), explained
and checked in ``notebooks/04_black_litterman.ipynb``. No Streamlit import here.

Steps (slides 4 to 18 of LN4)
-----------------------------
1. Prior. The SAA x0 is assumed optimal, so (slides 6 and 7)
     implied_phi = SR_x0 / sigma(x0)                       (implied risk aversion, phi = 1 / gamma)
     implied_mu = rf + SR_x0 * Sigma x0 / sigma(x0)        (mu_tilde)
   SR_x0 is the historical Sharpe ratio of the SAA (open decision n.4). Cash does not change it, so it
   is computed on the risky part rescaled to 1, and implied_mu does not depend on the share of cash.
2. Views (slide 9): P mu = Q + eps, eps ~ N(0, omega). One row of P and one number of Q per view.
3. Uncertainty of the prior (slide 17): Gamma = tau * Sigma.
4. Posterior (slide 15): mu_bar = implied_mu + Gamma P' (P Gamma P' + omega)^{-1} (Q - P implied_mu).
5. The final portfolio is computed in ``optimization.py`` with mu_bar.

What is NOT in the course (ours)
--------------------------------
- Confidence. The lab gives omega = diag(varpi^2) directly. A client gives a confidence c_k in (0, 1]:
  omega_k = (1 - c_k) / c_k * p_k Gamma p_k'. With one view, the return of the view moves a fraction c of
  the way from the prior to Q; c = 100% imposes the view. omega is proportional to tau, so tau cancels out.
- Size of a relative view. Q = P implied_mu + strength: the strength is a gap OVER what the SAA already
  assumes (the assumed gap can be large, e.g. equity against bonds). Q itself stays the total gap.
- Momentum views, when the client has none: 12-1 momentum of each line, and the view "top third beats
  bottom third".

Open decisions (docs/PROJECT_BRIEF.md): n.1 tracking-error budget (here a constraint of the optimisation,
option A), n.4 Sharpe of the prior, n.8 calibration of the strengths and of the momentum view.
"""

from typing import NamedTuple

import numpy as np
import pandas as pd

from src import optimization, risk

TAU = 0.05                                                  # any value gives the same mu_bar with our omega
TE_MAX = {"Conservative": 0.01, "Balanced": 0.02, "Dynamic": 0.03}          # tracking-error budget of each profile (first draft)
STRENGTHS = {"Slightly": 0.01, "Moderately": 0.02, "Strongly": 0.04}        # size of a relative view, per year (first draft)
START_ABOVE = 0.02                                          # a new absolute view starts 2% above the return that the SAA assumes
MOMENTUM_SIZE = 0.02                                        # top third beats bottom third by 2% per year more than assumed
MOMENTUM_CONFIDENCE = 0.4


class View(NamedTuple):
    """One view of the client (a row of P and its Q).

    ``weights`` is the row of P as ((line, weight), ...). ``size`` is the expected return per year of an absolute view,
    or the strength (gap over what the SAA assumes) of a relative view. ``confidence`` is between 0 (view ignored) and 1.
    """

    label: str
    weights: tuple
    relative: bool
    size: float
    confidence: float


def historical_sharpe(x0, cov_matrix, mu_hat, rf):
    """Historical Sharpe ratio of the SAA (open decision n.4): the same for the risky part rescaled to 1."""
    x_RB = x0 / x0.sum()
    SR_x0 = (x_RB @ mu_hat - rf) / np.sqrt(x_RB @ cov_matrix @ x_RB)
    return SR_x0


def implied_returns(x0, cov_matrix, SR_x0, rf):
    """Implied risk aversion phi and implied expected returns mu_tilde of the SAA (slides 6 and 7)."""
    vol_x0 = np.sqrt(x0 @ cov_matrix @ x0)                              # sigma(x0), cash share included
    implied_phi = SR_x0 / vol_x0                                         # phi = SR(x0|r) / sigma(x0)
    implied_mu = rf + SR_x0 * (cov_matrix @ x0) / vol_x0                 # mu_tilde = r + SR * Sigma x0 / sigma(x0)
    return implied_phi, implied_mu


def gamma_matrix(tau, cov_matrix):
    gamma_matrix = tau * cov_matrix                                      # Gamma = tau * Sigma   (slide 17)
    return gamma_matrix


def omega_from_confidence(P, cov_matrix, confidence, tau = TAU):
    """omega = diag(omega_k), omega_k = (1 - c_k) / c_k * p_k Gamma p_k' (ours, see the top of the file).

    A confidence of 100% is capped at 99.9% so that P Gamma P' + omega stays invertible with dependent views.
    """
    confidence = np.minimum(confidence, 0.999)
    omega = np.diag((1 - confidence) / confidence * np.diag(P @ gamma_matrix(tau, cov_matrix) @ P.T))
    return omega


def posterior_returns(implied_mu, cov_matrix, P, Q, omega, tau = TAU):
    """mu_bar: expected returns conditional to the views (slide 15). Without views it is implied_mu."""
    if len(Q) == 0:
        return implied_mu
    disequilibrium = Q - P @ implied_mu                                  # gap between the views and the prior
    mu_bar = implied_mu + gamma_matrix(tau, cov_matrix) @ P.T @ np.linalg.inv(P @ gamma_matrix(tau, cov_matrix) @ P.T + omega) @ disequilibrium
    return mu_bar


def view_baskets(A):
    """What a view can talk about: the asset classes (columns of A) and each line alone (one column per line)."""
    each_line = pd.DataFrame(np.eye(len(A)), index = A.index, columns = A.index)
    return pd.concat([A, each_line], axis = 1)


def make_view(a, b, size, confidence, baskets):
    """View of the client. ``a`` and ``b`` are columns of ``baskets`` (see view_baskets).

    With ``b``: relative view, "a beats b by ``size`` per year more than assumed". With ``b = None``:
    absolute view, "a returns ``size`` per year".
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
    """Return per year that the SAA assumes for ``a`` (a market or an asset class), or for the gap ``a`` minus ``b``.

    ``prior`` is the implied_mu of the SAA (one value per line) and ``baskets`` comes from ``view_baskets``.
    """
    p = baskets[a] if b is None else baskets[a] - baskets[b]
    return p @ prior


def start_size(a, b, prior, baskets):
    """Size at which a new view starts: the "Moderately" strength for a relative view (``b`` given); for an absolute view,
    the return assumed for ``a`` plus START_ABOVE, rounded to 0.5%."""
    if b is not None:
        return STRENGTHS["Moderately"]
    return round(200 * (assumed_return(a, None, prior, baskets) + START_ABOVE)) / 200


def views_from_specs(specs, baskets, momentum_confidence = None, R = None):
    """Views of the client from the specs kept by the app: ``{"a", "b", "size", "confidence"}`` for each view.

    A spec that does not apply to this client (a line he does not hold, e.g. the Swiss bonds for a USD client) is dropped.
    The momentum view, built from the returns ``R``, is added when ``momentum_confidence`` is not None.
    """
    views = [make_view(spec["a"], spec["b"], spec["size"], spec["confidence"], baskets) for spec in specs
             if spec["a"] in baskets.columns and (spec["b"] is None or spec["b"] in baskets.columns)]
    if momentum_confidence is not None:
        views.append(momentum_view(R, confidence = momentum_confidence))
    return views


def build_views(views, lines, implied_mu):
    """P, Q and confidence of a list of views (all with a confidence above 0)."""
    P = np.zeros((len(views), len(lines)))
    for k, view in enumerate(views):
        for name, weight in view.weights:
            P[k, lines.index(name)] = weight
    Q = np.array([P[k] @ implied_mu + view.size if view.relative else view.size for k, view in enumerate(views)])
    confidence = np.array([view.confidence for view in views])
    return P, Q, confidence


def momentum_12_1(R):
    """12-1 momentum of each line: cumulative return of the last 12 months without the most recent one."""
    momentum = (1 + R.iloc[-12:-1]).prod() - 1
    return momentum


def momentum_view(R, size = MOMENTUM_SIZE, confidence = MOMENTUM_CONFIDENCE):
    """View "the top third of the lines (12-1 momentum) beats the bottom third" (not in the course)."""
    ranking = momentum_12_1(R).sort_values(ascending = False)
    n = len(ranking) // 3                                                # number of lines in the top and in the bottom group
    weights = tuple([(name, 1 / n) for name in ranking.index[:n]] + [(name, -1 / n) for name in ranking.index[-n:]])
    return View("Momentum: top third beats bottom third", weights, True, size, confidence)


def build_taa(saa_result, profile, views, te_max = None):
    """Final portfolio of one profile with the views of the client (TAA), from the result of ``saa.build_saa``.

    The views with a confidence of 0 are ignored. Returns a dict:
    - weights: risky weights of the SAA and of the portfolio with views (rows = lines);
    - risk: relative risk contribution of each line in both portfolios (they sum to 1, cash has none);
    - returns: prior and posterior expected returns (rows = lines);
    - views: prior, target, confidence and posterior return of each view used;
    - expected_return: per year, of the SAA and of the portfolio with views, both valued with the posterior returns
      (the views weighted by their confidence), cash included; their difference is the active return of ``metrics``;
    - cash, vol: of the SAA and of the portfolio with views; target_vol: target volatility of the profile;
    - te, te_max: tracking error of the portfolio with views and its budget;
    - SR_x0, implied_phi: Sharpe ratio and risk aversion implied by the SAA; metrics: see optimization.active_metrics.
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
