"""Final portfolio: mean-variance under constraints, with a tracking-error constraint.

Role
----
Re-optimise with the posterior returns mu_bar, keeping the SAA's risk aversion, under the
same bounds, limits and exclusions as the SAA. Provides the ex-ante active metrics.

Formulas (docs/METHODOLOGY.md section 5, courses LN4 and LN2)
--------------------------------------------------------------
- x* = argmin_x 1/2 x' Sigma x - phi x' (mu_bar - r 1)
  s.t. 1'x <= 1 (cash = 1 - 1'x >= 0), x >= 0, class bounds and client limits,
  and (option A of open decision n.1) sqrt((x - x0)' Sigma (x - x0)) <= TE*.
- Use Sigma, not Sigma_bar ("Choice of covariance matrices" slide, LN4).
- Without views mu_bar = mu_tilde, hence x* = x0: main consistency test.
- Active return mu(x* | x0) = (x* - x0)' mu_bar; tracking error sigma(x* | x0) =
  sqrt((x* - x0)' Sigma (x* - x0)); information ratio IR = mu(x* | x0) / sigma(x* | x0) (LN2).

Open decision (docs/PROJECT_BRIEF.md): n.1, TE as an explicit constraint (option A,
recommended) or through the calibration of tau (option B).
"""

from __future__ import annotations

from collections.abc import Mapping

import pandas as pd


def tracking_error(x: pd.Series, x0: pd.Series, Sigma: pd.DataFrame) -> float:
    """sigma(x | x0) = sqrt((x - x0)' Sigma (x - x0)) (LN2), annualised."""
    raise NotImplementedError


def active_metrics(
    x: pd.Series, x0: pd.Series, mu_bar: pd.Series, Sigma: pd.DataFrame
) -> dict[str, float]:
    """Ex-ante active return, tracking error and information ratio of x versus x0 (LN2)."""
    raise NotImplementedError


def solve_final_portfolio(
    mu_bar: pd.Series,
    Sigma: pd.DataFrame,
    r: float,
    phi: float,
    asset_class: pd.Series,
    class_bounds: Mapping[str, tuple[float, float]],
    x0: pd.Series | None = None,
    te_max: float | None = None,
) -> pd.Series:
    """Constrained mean-variance solution x* (LN4), with an optional TE <= ``te_max`` around ``x0``.

    ``phi = 1 / gamma`` is the risk tolerance inherited from the SAA. Returns the risky
    weights; cash is ``1 - x.sum()``.
    """
    raise NotImplementedError
