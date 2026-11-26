"""Final portfolio: the best one for the new expected returns, with some limits (see solve_QP).

It has the same risk aversion as the SAA, so without views we get the SAA back. Why the cash is fixed and why the
tracking error is a limit are explained at the end of notebooks/04_black_litterman.ipynb (section 7).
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
    active_return = (x - x0) @ (mu_bar - rf)                             # above cash, so a difference of cash is counted
    te = tracking_error(x, x0, cov_matrix)
    information_ratio = active_return / te if te > 1e-12 else 0.0        # no gap with the SAA: ratio set to 0
    return {"active return": active_return, "tracking error": te, "information ratio": information_ratio}


def solve_QP(mu_bar, cov_matrix, rf, gam, x0, te_max = None, fixed = None):
    """Finds the weights of the final portfolio. They add up to the same total as x0, so the cash is the SAA's.

    gam is the risk aversion of the SAA, x0 the SAA, te_max the tracking error limit (none if None), and fixed
    the lines that keep their SAA weight.
    """
    x0 = np.asarray(x0, dtype = float)
    free = np.ones(len(x0), dtype = bool) if fixed is None else ~np.asarray(fixed, dtype = bool)
    if not free.any():                                                   # a fixed line keeps its SAA weight
        return x0.copy()

    def full(y):                                                         # the whole portfolio, from the weights of the free lines
        x = x0.copy()
        x[free] = y
        return x

    y0 = x0[free]
    # the cash comes from the SAA only, so a view can't change it: the total stays the same as in the SAA and a view buys
    # A by selling B (this is why every view is relative and adds up to 0). And no short selling
    constraints = [LinearConstraint(np.ones(len(y0)), lb = y0.sum(), ub = y0.sum()), LinearConstraint(np.eye(len(y0)), 0)]
    # the tracking error is a limit set by the profile, not a target to reach. tau does not matter here (see omega), so there
    # is nothing to calibrate: the views give the direction, the confidence gives the size, the limit only protects
    if te_max is not None:
        # only an upper bound: a lower bound at 0 would be active at the start (the SAA) and stop the solver there.
        # jac: the gradient of TE^2, 2 Sigma (x - x0), given to the solver so that it does not estimate it
        constraints.append(NonlinearConstraint(lambda y: tracking_error(full(y), x0, cov_matrix) ** 2, -np.inf, te_max ** 2,
                                               jac = lambda y: 2 * (cov_matrix @ (full(y) - x0))[free]))
    # gradient of QP: Sigma x - gam (mu_bar - rf), on the free lines
    res = minimize(lambda y: QP(full(y), cov_matrix, mu_bar - rf, gam), y0, jac = lambda y: (cov_matrix @ full(y) - gam * (mu_bar - rf))[free],
                   options = {'disp': False, 'ftol': 1e-12, 'maxiter': 1000}, constraints = constraints)
    if not res.success:                                                  # never show a portfolio the solver did not finish
        raise RuntimeError(f"The final portfolio could not be computed: {res.message}")
    return full(res.x)
