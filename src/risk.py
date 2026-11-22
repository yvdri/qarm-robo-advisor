"""Risk analytics: contributions, diversification, VaR/ES, loss probability, stress tests.

Role
----
Explain a portfolio's risk to the client and provide the risk primitives that
``saa.py`` and ``optimization.py`` build on.

Formulas (docs/METHODOLOGY.md sections 2 and 6, courses LN5 and LN6)
---------------------------------------------------------------------
- sigma(x) = sqrt(x' Sigma x)
- Marginal risk       MR_i  = (Sigma x)_i / sigma(x)                    (LN5)
- Risk contribution   RC_i  = x_i * MR_i, with sum_i RC_i = sigma(x)      (LN5, Euler)
- Relative            RC%_i = x_i (Sigma x)_i / (x' Sigma x)
- Diversification ratio DR(x) = (x' sigma) / sqrt(x' Sigma x)             (LN5/LN6)
- Concentration       H* = (n * sum_i RC%_i^2 - 1) / (n - 1)              (LN5/LN6)
- Gaussian VaR_a = -mu_p T + Phi^{-1}(a) sigma_p sqrt(T)                  (LN6)
- Gaussian ES_a  = -mu_p T + sigma_p sqrt(T) * phi(Phi^{-1}(a)) / (1 - a) (LN6)
- P(loss over T) = Phi(-mu_p sqrt(T) / sigma_p)   (normal hypothesis)
- Stress test: prod_t (1 + x' R_t) - 1 over a historical episode
- Max drawdown: min_t (V_t / max_{s<=t} V_s - 1) on the wealth index V (starting at 1)

Implemented: ``portfolio_vol``, ``marginal_risk``, ``risk_contributions`` and ``max_drawdown``
(the only copy: ``saa.py`` imports them). The other functions are signatures for the
Analyses page, the optimisation and the backtest.

Open decision (docs/PROJECT_BRIEF.md): n.5, which expected return mu_p to use for the
VaR, ES and loss probability (posterior mu_bar, historical mu_hat, other).
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd


def portfolio_vol(x: pd.Series, Sigma: pd.DataFrame) -> float:
    """sigma(x) = sqrt(x' Sigma x) (annualised). Cash is not in ``x`` nor in ``Sigma``."""
    return float(np.sqrt(x @ Sigma @ x))


def marginal_risk(x: pd.Series, Sigma: pd.DataFrame) -> pd.Series:
    """MR_i = (Sigma x)_i / sigma(x) (LN5)."""
    return (Sigma @ x) / portfolio_vol(x, Sigma)


def risk_contributions(
    x: pd.Series, Sigma: pd.DataFrame, relative: bool = True
) -> pd.Series:
    """RC_i = x_i * MR_i (absolute) or RC%_i = x_i (Sigma x)_i / (x' Sigma x) (relative) (LN5).

    The absolute contributions sum to sigma(x), the relative ones to 1 (Euler).
    """
    if relative:
        return x * (Sigma @ x) / (x @ Sigma @ x)
    return x * marginal_risk(x, Sigma)


def diversification_ratio(x: pd.Series, Sigma: pd.DataFrame) -> float:
    """DR(x) = (x' sigma) / sqrt(x' Sigma x): 1 for a single asset, > 1 otherwise (LN5/LN6)."""
    raise NotImplementedError


def concentration_index(rc_relative: pd.Series) -> float:
    """H* = (n * sum_i RC%_i^2 - 1) / (n - 1) (LN5/LN6)."""
    raise NotImplementedError


def gaussian_var(mu_p: float, sigma_p: float, horizon_years: float, alpha: float) -> float:
    """VaR_a = -mu_p T + Phi^{-1}(a) sigma_p sqrt(T), with annual mu_p and sigma_p (LN6)."""
    raise NotImplementedError


def gaussian_es(mu_p: float, sigma_p: float, horizon_years: float, alpha: float) -> float:
    """ES_a = -mu_p T + sigma_p sqrt(T) * phi(Phi^{-1}(a)) / (1 - a) (LN6)."""
    raise NotImplementedError


def loss_probability(mu_p: float, sigma_p: float, horizon_years: float) -> float:
    """P(loss over T) = Phi(-mu_p sqrt(T) / sigma_p), normal hypothesis."""
    raise NotImplementedError


def stress_test(
    x: pd.Series,
    returns: pd.DataFrame,
    episodes: Mapping[str, tuple[str, str]],
) -> pd.Series:
    """Cumulative return prod_t (1 + x' R_t) - 1 of fixed weights over each episode.

    ``episodes`` maps a label to ``(start, end)`` dates, e.g. the 2008 financial crisis
    (Oct 2007 - Feb 2009), Covid (Feb - Mar 2020) and 2022.
    """
    raise NotImplementedError


def max_drawdown(portfolio_returns: pd.Series) -> float:
    """Largest fall from a peak of the cumulative wealth (starting at 1), as a negative number.

    min_t (V_t / max_{s<=t} V_s - 1), with V_t = prod_{u<=t} (1 + R_u).
    """
    wealth = (1 + portfolio_returns).cumprod()
    return float((wealth / np.maximum(wealth.cummax(), 1) - 1).min())
