"""Final portfolio: the best one for the new expected returns, with some limits (see solve_QP).

It has the same risk aversion as the SAA, so without views we get the SAA back. Why it stays fully invested and why the
tracking error is a limit are explained in notebooks/03_black_litterman.ipynb, section "Where our choices come from".
"""

import numpy as np
from scipy.optimize import minimize, LinearConstraint, NonlinearConstraint


def QP(x, sigma, mu, gamma):
    """What we minimise: half the variance minus gamma times the expected return."""
    v = 0.5 * x.T @ sigma @ x - gamma * x.T @ mu
    return v


def tracking_error(x, x0, cov_matrix):
    """How far portfolio x is from the SAA x0: the volatility of the gap between their returns, per year."""
    return np.sqrt((x - x0) @ cov_matrix @ (x - x0))


def active_metrics(x, x0, mu_bar, cov_matrix, rf):
    """What the views bring against the SAA: the extra return, the tracking error and the information ratio."""
    active_return = (x - x0) @ (mu_bar - rf)                             # both add up to 1, so rf cancels out
    te = tracking_error(x, x0, cov_matrix)
    information_ratio = active_return / te if te > 1e-12 else 0.0        # no gap with the SAA: ratio set to 0
    return {"active return": active_return, "tracking error": te, "information ratio": information_ratio}


def solve_QP(mu_bar, cov_matrix, rf, gam, x0, te_max, P):
    """Finds the weights of the final portfolio: x = x0 + P' k, one size k per view.

    gam is the risk aversion of the SAA, x0 the SAA, te_max the tracking error limit (none if None) and P the views
    (one row per view, adding up to 0). The portfolio only moves along the views: a view buys A and sells B, the other
    lines keep their SAA weight, and when B reaches 0 the view stops there. The weights still add up to 1 (fully invested).
    Without limits the optimum is already of this form, so the result only differs when no short selling binds.
    """
    x0 = np.asarray(x0, dtype = float)
    D = np.asarray(P, dtype = float).reshape(-1, len(x0)).T             # lines x views
    if D.shape[1] == 0:                                                  # no view: the SAA
        return x0.copy()

    def full(k):
        return x0 + D @ k

    constraints = [LinearConstraint(D, lb = -x0)]                        # no short selling: x0 + P'k >= 0
    # the tracking error is a limit set by the profile, not a target to reach. tau does not matter here (see omega), so there
    # is nothing to calibrate: the views give the direction, the confidence gives the size, the limit only protects
    if te_max is not None:
        # only an upper bound: a lower bound at 0 would be active at the start (the SAA) and stop the solver there.
        # jac: the gradient of TE^2, 2 D' Sigma D k, given to the solver so that it does not estimate it
        constraints.append(NonlinearConstraint(lambda k: tracking_error(full(k), x0, cov_matrix) ** 2, -np.inf, te_max ** 2,
                                               jac = lambda k: 2 * D.T @ cov_matrix @ (D @ k)))
    # gradient of QP: D' (Sigma x - gam (mu_bar - rf))
    res = minimize(lambda k: QP(full(k), cov_matrix, mu_bar - rf, gam), np.zeros(D.shape[1]),
                   jac = lambda k: D.T @ (cov_matrix @ full(k) - gam * (mu_bar - rf)),
                   options = {'disp': False, 'ftol': 1e-12, 'maxiter': 1000}, constraints = constraints)
    if not res.success:                                                  # never show a portfolio the solver did not finish
        raise RuntimeError(f"The final portfolio could not be computed: {res.message}")
    return np.maximum(full(res.x), 0.0)                                  # a weight of -1e-17 is a 0 (no "-0.00%" on the page)
