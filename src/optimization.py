"""Final portfolio: Markowitz optimisation with the posterior returns, long only, with a tracking-error budget.

Same problem and same names as the lab LN4 (``QP``, ``minimize``, ``LinearConstraint``), explained
and checked in ``notebooks/04_black_litterman.ipynb``. No Streamlit import here.

Differences with the lab, because the SAA keeps some cash:
- the weights sum to AT MOST 1 (cash = 1 - sum >= 0), so the objective uses the excess returns mu_bar - rf;
- short selling is prohibited (as in the lab);
- tracking-error budget (ours, not in the course): sigma(x - x0) <= te_max, written as a
  NonlinearConstraint on the squared tracking error. It replaces the calibration of tau of the
  lab (open decision n.1, option A of docs/PROJECT_BRIEF.md).

Formulas (docs/METHODOLOGY.md section 5, courses LN4 and LN2)
--------------------------------------------------------------
- x* = argmin 1/2 x' Sigma x - gamma x' (mu_bar - r),  gamma = 1 / phi, phi = implied risk aversion
  of the SAA (slide 6), under x >= 0, 1'x <= 1 and sigma(x - x0) <= te_max.
- Sigma, not Sigma_bar ("Choice of covariance matrices" slide, LN4).
- Without views mu_bar = mu_tilde, hence x* = x0: main consistency test.
- Tracking error sigma(x | x0) = sqrt((x - x0)' Sigma (x - x0)); active return (x - x0)' (mu_bar - r),
  which counts the difference of cash; information ratio = active return / tracking error (LN2).
"""

import numpy as np
from scipy.optimize import minimize, LinearConstraint, NonlinearConstraint


def QP(x, sigma, mu, gamma):
    v = 0.5 * x.T @ sigma @ x - gamma * x.T @ mu             # same function as LN1 / LN3 / LN4
    return v


def tracking_error(x, x0, cov_matrix):
    """sigma(x | x0) = sqrt((x - x0)' Sigma (x - x0)), annualised (LN2)."""
    return np.sqrt((x - x0) @ cov_matrix @ (x - x0))


def active_metrics(x, x0, mu_bar, cov_matrix, rf):
    """Ex-ante active return, tracking error and information ratio of x against x0 (LN2).

    The active return uses the excess returns mu_bar - rf, so that the cash held by each portfolio is counted.
    """
    active_return = (x - x0) @ (mu_bar - rf)
    te = tracking_error(x, x0, cov_matrix)
    information_ratio = active_return / te if te > 1e-12 else 0.0        # no active bet: ratio set to 0
    return {"active return": active_return, "tracking error": te, "information ratio": information_ratio}


def solve_QP(mu_bar, cov_matrix, rf, gam, x0, te_max = None):
    """Risky weights x* of the final portfolio (the cash is 1 - x*.sum()).

    ``gam = 1 / implied_phi`` keeps the risk aversion of the SAA; ``x0`` is the SAA (starting point of the
    solver and centre of the tracking-error budget ``te_max``; no budget if ``te_max`` is None).
    """
    # 1. the weights sum to at most 1 (cash >= 0) and 2. short selling prohibited
    constraints = [LinearConstraint(np.ones(x0.shape), ub = 1), LinearConstraint(np.eye(x0.shape[0]), 0)]
    if te_max is not None:
        constraints = constraints + [NonlinearConstraint(lambda x: (x - x0) @ cov_matrix @ (x - x0), 0, te_max ** 2)]
    res = minimize(QP, x0, args = (cov_matrix, mu_bar - rf, gam), options = {'disp': False, 'ftol': 1e-12}, constraints = constraints)
    optimized_weights = res.x
    return optimized_weights
