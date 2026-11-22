"""Final portfolio: the best portfolio for the new expected returns, within some limits.

We look for the weights with the best balance between return and risk for the new expected returns (the ones
that include the views), with the same risk aversion as the SAA. Without views we get the SAA back.

The limits:
- no short selling, and the weights add up to at most 1 (what is left is cash), so we work with the returns above cash;
- the portfolio cannot move further away from the SAA than the tracking error limit of the profile.
"""

import numpy as np
from scipy.optimize import minimize, LinearConstraint, NonlinearConstraint


def QP(x, sigma, mu, gamma):
    """What we minimise: half the variance of the portfolio, minus gamma times its expected return."""
    v = 0.5 * x.T @ sigma @ x - gamma * x.T @ mu
    return v


def tracking_error(x, x0, cov_matrix):
    """How far portfolio x is from the SAA x0: the volatility of the gap between their returns, per year."""
    return np.sqrt((x - x0) @ cov_matrix @ (x - x0))


def active_metrics(x, x0, mu_bar, cov_matrix, rf):
    """What the views are expected to bring: the extra return against the SAA, the tracking error, and the
    information ratio (extra return per unit of tracking error).

    The extra return is counted above cash, so that the difference of cash between the two portfolios is included.
    """
    active_return = (x - x0) @ (mu_bar - rf)
    te = tracking_error(x, x0, cov_matrix)
    information_ratio = active_return / te if te > 1e-12 else 0.0        # no gap with the SAA: ratio set to 0
    return {"active return": active_return, "tracking error": te, "information ratio": information_ratio}


def solve_QP(mu_bar, cov_matrix, rf, gam, x0, te_max = None):
    """Finds the weights of the final portfolio (the cash is what is left: 1 minus the sum of the weights).

    gam keeps the risk aversion of the SAA. x0 is the SAA: we start from it, and te_max is how far from it we
    may go (no limit if te_max is None).
    """
    # no short selling, and the weights add up to at most 1 (the rest is cash)
    constraints = [LinearConstraint(np.ones(x0.shape), ub = 1), LinearConstraint(np.eye(x0.shape[0]), 0)]
    if te_max is not None:
        constraints = constraints + [NonlinearConstraint(lambda x: (x - x0) @ cov_matrix @ (x - x0), 0, te_max ** 2)]
    res = minimize(QP, x0, args = (cov_matrix, mu_bar - rf, gam), options = {'disp': False, 'ftol': 1e-12}, constraints = constraints)
    optimized_weights = res.x
    return optimized_weights
