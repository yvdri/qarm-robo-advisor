"""Client profile -> engine parameters.

Role
----
Translate what the client tells us (questionnaire answers, declared profile, horizon,
class limits, exclusions) into the parameters the engine needs: risk budgets, target
volatility, class bounds and tracking-error budget. Also raises the profile-related alerts.

Rules (docs/METHODOLOGY.md section 1)
-------------------------------------
- Questionnaire: a capacity score (horizon, share of wealth, income) and a tolerance score
  (reaction to a 20% drop, maximum acceptable loss). Recommended profile = the most
  prudent of the two.
- Profile x horizon -> class risk budgets B_g, target volatility sigma_target, min/max
  bounds per class, tracking-error budget TE*.
- Per-ETF budgets: b_i = B_g / n_g within each class g, with sum_i b_i = 1.
- Exclusions: excluded ETFs are REMOVED from the universe and the budgets renormalised
  (a weight forced to 0 with b_i > 0 is incompatible with the log barrier of the RB program).

Alerts handled here (docs/PROJECT_BRIEF.md):
1. the declared profile is more aggressive than the questionnaire score;
2. the limits typed by the client contradict the bounds of the profile.
Alert 3 (ex-ante volatility of the final portfolio above the target) needs the final
portfolio, so it is not computed here.

Open decisions (docs/PROJECT_BRIEF.md): n.1 and n.2, the TE budget and the calibration of the
class risk budgets, which fill ``profile_parameters``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

import pandas as pd

Profile = Literal["conservative", "neutral", "aggressive"]
Horizon = Literal["short", "medium", "long"]  # 1-3 years, 3-8 years, 8+ years


@dataclass(frozen=True)
class ProfileParams:
    """Engine parameters derived from a (profile, horizon) pair."""

    class_budgets: Mapping[str, float]  # B_g, risk budget per asset class, sums to 1
    sigma_target: float  # annualised target volatility of the SAA
    class_bounds: Mapping[str, tuple[float, float]]  # (min, max) weight per class
    te_max: float  # TE*, annualised tracking-error budget around the SAA


def capacity_score(answers: Mapping[str, int]) -> float:
    """Capacity to bear risk from the questionnaire (horizon, share of wealth, income)."""
    raise NotImplementedError


def tolerance_score(answers: Mapping[str, int]) -> float:
    """Tolerance to risk from the questionnaire (reaction to a 20% drop, maximum acceptable loss)."""
    raise NotImplementedError


def recommended_profile(capacity: float, tolerance: float) -> Profile:
    """Recommended profile = the most prudent of the capacity and tolerance scores."""
    raise NotImplementedError


def profile_parameters(profile: Profile, horizon: Horizon) -> ProfileParams:
    """Class budgets B_g, target vol, class bounds and TE* for a profile and an horizon.

    Open decisions n.1 (TE budget) and n.2 (calibration of the class risk budgets).
    """
    raise NotImplementedError


def etf_budgets(class_budgets: Mapping[str, float], asset_class: pd.Series) -> pd.Series:
    """Per-ETF risk budgets b_i = B_g / n_g, renormalised so that sum_i b_i = 1.

    ``asset_class`` maps each ETF of the (already filtered) universe to its class. Classes
    with no remaining ETF drop out and the other budgets are renormalised.
    """
    raise NotImplementedError


def profile_mismatch_alert(declared: Profile, recommended: Profile) -> str | None:
    """Alert 1: message if the declared profile is more aggressive than the recommended one."""
    raise NotImplementedError


def limits_alerts(
    client_limits: Mapping[str, tuple[float, float]],
    profile_bounds: Mapping[str, tuple[float, float]],
) -> list[str]:
    """Alert 2: one message per class whose client limits fall outside the profile's bounds."""
    raise NotImplementedError
