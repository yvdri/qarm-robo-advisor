"""Black-Litterman: prior from the SAA, views (P, Q, Omega) and posterior returns.

Role
----
Invert the Markowitz solution to recover the returns implied by the SAA (prior), then
correct them with the client's views, or momentum views when the client has none.

Formulas (docs/METHODOLOGY.md sections 3 and 4, course LN4)
------------------------------------------------------------
Prior (with a risk-free asset, x* = phi * Sigma^{-1} (mu - r 1), assuming x0 optimal):
- Sharpe of the SAA     SR = (x_RB' mu_hat - r) / sigma(x_RB)   (cash does not change it)
- Risk aversion         gamma = 1 / phi = SR / sigma(x0), sigma(x0) = k * sigma(x_RB)
- Implied returns       mu_tilde = r 1 + gamma * Sigma x0 = r 1 + SR * Sigma x_RB / sigma(x_RB)
  mu_tilde does not depend on k; the Sharpe only shifts its level, not the asset ranking.

Views and posterior:
- Views                 P mu = Q + eps, eps ~ N(0, Omega)
  absolute "EM = 7%": row of P = e_EM', q = 7%.  relative "Europe - US = 2%": +1 / -1, q = 2%.
- Prior uncertainty     Gamma = tau * Sigma
- Confidence c_k in (0, 1] -> Omega = diag(omega_k),
  omega_k = (1 - c_k) / c_k * tau * p_k Sigma p_k'    (Idzorek-like form)
  One view: p' mu_bar = p' mu_tilde + c (q - p' mu_tilde); c = 100% gives Omega = 0.
- Posterior             mu_bar = mu_tilde + Gamma P' (P Gamma P' + Omega)^{-1} (Q - P mu_tilde)
- Momentum 12-1         m_i = prod_{s=t-12}^{t-2} (1 + R_{i,s}) - 1; relative view
  "top third beats bottom third" (+1/n_top, -1/n_bottom), moderate confidence 30-50%.

Open decisions (docs/PROJECT_BRIEF.md): n.1 with this Omega, tau cancels out of mu_bar
(TE budget as an optimisation constraint, or Omega = diag(varpi_k^2) and tau calibrated
on the TE); n.4 Sharpe of the prior; n.8 calibration of Q and of the momentum confidence.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class View:
    """One view: a row of P, its target return q and the client's confidence c in (0, 1].

    ``weights`` maps ETF names to their coefficient in the row of P: ``{"EM": 1.0}`` for
    an absolute view, ``{"Europe": 1.0, "US": -1.0}`` for a relative one.
    """

    weights: Mapping[str, float]
    q: float  # annualised
    confidence: float


def implied_sharpe(
    x_rb: pd.Series, mu_hat: pd.Series, Sigma: pd.DataFrame, r: float
) -> float:
    """SR = (x_RB' mu_hat - r) / sigma(x_RB) (LN4). Open decision n.4: historical or fixed."""
    raise NotImplementedError


def implied_risk_aversion(sharpe: float, sigma_x0: float) -> float:
    """gamma = 1 / phi = SR / sigma(x0) (LN4)."""
    raise NotImplementedError


def implied_returns(
    x_rb: pd.Series, Sigma: pd.DataFrame, sharpe: float, r: float
) -> pd.Series:
    """Prior mu_tilde = r 1 + SR * Sigma x_RB / sigma(x_RB) (LN4). Independent of k."""
    raise NotImplementedError


def build_views(
    views: Sequence[View], assets: Sequence[str]
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Stack views into ``(P, Q, confidences)``, with P of shape (K, n) indexed by ``assets``."""
    raise NotImplementedError


def omega_from_confidence(
    P: pd.DataFrame, Sigma: pd.DataFrame, tau: float, confidence: pd.Series
) -> pd.DataFrame:
    """Omega = diag(omega_k), omega_k = (1 - c_k) / c_k * tau * p_k Sigma p_k' (LN4).

    Open decision n.1: Omega is proportional to tau here, so tau cancels in the posterior.
    """
    raise NotImplementedError


def posterior_returns(
    mu_implied: pd.Series,
    Sigma: pd.DataFrame,
    P: pd.DataFrame,
    Q: pd.Series,
    Omega: pd.DataFrame,
    tau: float,
) -> pd.Series:
    """mu_bar = mu_tilde + Gamma P' (P Gamma P' + Omega)^{-1} (Q - P mu_tilde), Gamma = tau Sigma (LN4).

    Without views, returns ``mu_implied`` unchanged.
    """
    raise NotImplementedError


def momentum_12_1(returns: pd.DataFrame) -> pd.Series:
    """Momentum 12-1: m_i = prod_{s=t-12}^{t-2} (1 + R_{i,s}) - 1, at the last date (LN4)."""
    raise NotImplementedError


def momentum_views(
    returns: pd.DataFrame, top_share: float, q: float, confidence: float
) -> list[View]:
    """Relative view "top group beats bottom group" built from the 12-1 momentum ranking.

    +1/n_top on the best assets and -1/n_bottom on the worst. Open decision n.8:
    calibration of ``q`` and ``confidence`` (moderate, 30-50%).
    """
    raise NotImplementedError
