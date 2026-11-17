"""Strategic asset allocation (SAA) by risk budgeting, with a target volatility.

Role
----
Turn the covariance matrix and the risk budgets of a profile into the client's SAA
``x0``, built from the covariance only (no return forecast). ``x0`` then plays three
roles: long-term allocation, Black-Litterman prior and tracking-error reference.

Formulas (docs/METHODOLOGY.md section 2, courses LN5 and LN6)
--------------------------------------------------------------
- Unbounded exact RB (LN6): y* = argmin_y sigma(y) s.t. sum_i b_i ln(y_i) >= c, y >= 0,
  then x_RB = y* / (1' y*). Result: RC%_i(x_RB) = b_i (ERC when b_i = 1/n).
- Bounded RB, approximate: x_RB = argmin_x sum_i (RC%_i(x) - b_i)^2 s.t. 1'x = 1, class
  bounds and client limits. Contributions no longer match the budgets exactly: the app
  displays target budget vs obtained budget.
- Target volatility with cash: k = min(1, sigma_target / sigma(x_RB));
  x0 = k * x_RB on the risky assets and 1 - k in cash.

Risk primitives (sigma, RC%) live in ``risk.py``. Per-ETF budgets b_i = B_g / n_g and the
renormalisation after exclusions belong to the profile -> parameters step (``profile.py``).

Open decision (docs/PROJECT_BRIEF.md): n.2, calibration of the class risk budgets
(risk-budgeting over-weights low-vol assets; an aggressive target vol may be unreachable).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class SAAResult:
    """Output of the SAA step."""

    x_rb: pd.Series  # risky-only RB weights, sum to 1
    x0: pd.Series  # SAA risky weights after the target-vol scaling, sum to k
    k: float  # risky factor, in (0, 1]
    cash: float  # 1 - k


def risk_budgeting_exact(Sigma: pd.DataFrame, b: pd.Series) -> pd.Series:
    """Exact RB without bounds via the log-barrier program (LN6).

    y* = argmin_y sigma(y) s.t. sum_i b_i ln(y_i) >= c, y >= 0, then x_RB = y* / (1' y*).
    Guarantees RC%_i(x_RB) = b_i.
    """
    raise NotImplementedError


def risk_budgeting_constrained(
    Sigma: pd.DataFrame,
    b: pd.Series,
    asset_class: pd.Series,
    class_bounds: Mapping[str, tuple[float, float]],
) -> pd.Series:
    """Approximate RB under class bounds and client limits (LN5/LN6).

    x_RB = argmin_x sum_i (RC%_i(x) - b_i)^2 s.t. 1'x = 1, x >= 0 and, for each class g,
    lower_g <= sum_{i in g} x_i <= upper_g.
    """
    raise NotImplementedError


def apply_target_volatility(
    x_rb: pd.Series, Sigma: pd.DataFrame, sigma_target: float
) -> tuple[pd.Series, float]:
    """Mix the risky RB portfolio with cash to reach the target volatility.

    k = min(1, sigma_target / sigma(x_RB)); returns ``(x0, k)`` with x0 = k * x_RB and
    cash = 1 - k. Postcondition: sigma(x0) = min(sigma_target, sigma(x_RB)).
    """
    raise NotImplementedError


def build_saa(
    Sigma: pd.DataFrame,
    b: pd.Series,
    sigma_target: float,
    asset_class: pd.Series,
    class_bounds: Mapping[str, tuple[float, float]],
) -> SAAResult:
    """Full SAA step: constrained risk budgeting, then target-volatility scaling."""
    raise NotImplementedError
