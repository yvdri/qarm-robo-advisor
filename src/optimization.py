"""Final portfolio: the best portfolio for the new expected returns, within some limits.

We look for the weights with the best balance between return and risk for the new expected returns (the ones
that include the views), with the same risk aversion as the SAA. Without views we get the SAA back.

The limits:
- no short selling, and the weights add up to the same total as the SAA: the cash stays the one of the SAA, so a view
  moves weight from one line to another (the "cash neutral" constraint of LN3, applied to the gap with the SAA);
- the lines that no view is about keep their SAA weight: a view moves only the markets it names (if the market sold
  reaches 0, the one bought stops there instead of being paid by other lines);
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


def solve_QP(mu_bar, cov_matrix, rf, gam, x0, te_max = None, fixed = None):
    """Finds the weights of the final portfolio. They add up to the same total as x0, so the cash is the one of the SAA.

    gam keeps the risk aversion of the SAA. x0 is the SAA: we start from it, and te_max is how far from it we
    may go (no limit if te_max is None). fixed: True for the lines that keep their SAA weight (none if None).
    """
    fixed = np.zeros(x0.shape, dtype = bool) if fixed is None else np.asarray(fixed, dtype = bool)
    free = ~fixed
    optimized_weights = x0.astype(float).copy()                          # a fixed line keeps its SAA weight
    if not free.any():
        return optimized_weights

    def full(y):                                                         # the whole portfolio, from the weights of the free lines
        x = x0.astype(float).copy()
        x[free] = y
        return x

    y0 = x0[free]
    # no short selling, and the free lines add up to the same total as in the SAA: the cash stays the one of the SAA
    constraints = [LinearConstraint(np.ones(y0.shape), lb = y0.sum(), ub = y0.sum()), LinearConstraint(np.eye(y0.shape[0]), 0)]
    if te_max is not None:
        # only an upper bound: a lower bound at 0 would be active at the start (the SAA) and stop the solver there
        constraints = constraints + [NonlinearConstraint(lambda y: (full(y) - x0) @ cov_matrix @ (full(y) - x0), -np.inf, te_max ** 2)]
    res = minimize(lambda y: QP(full(y), cov_matrix, mu_bar - rf, gam), y0, options = {'disp': False, 'ftol': 1e-12}, constraints = constraints)
    optimized_weights = full(res.x)
    return optimized_weights
