"""Data layer: prices -> monthly returns in the client's currency -> Sigma_hat, mu_hat.

Role
----
Load the pre-downloaded ETF prices (CSV in ``data/``), build the estimation and
implementation universes, convert returns into the client's currency and estimate
the moments every other module relies on. This module never calls yfinance: the
download is done once, offline, by ``scripts/download_data.py`` and stored as CSV.

Formulas (docs/METHODOLOGY.md section 0, course LN3)
----------------------------------------------------
- R_{i,t} = P_{i,t} / P_{i,t-1} - 1                         (monthly simple returns)
- r^CHF_{i,t} = (1 + r^USD_{i,t}) * (1 + r^USDCHF_t) - 1    (r^USDCHF = monthly change of the
  CHF price of 1 USD; check the direction of the yfinance pair, inversion is the classic bug)
- mu_hat_i = 12 * (1/T) * sum_t R_{i,t}
- S = 12 / (T - 1) * sum_t (R_t - Rbar)(R_t - Rbar)^T
- Sigma_hat = delta * F + (1 - delta) * S, with F_ii = sigma_i^2 and
  F_ij = rho_bar * sigma_i * sigma_j                         (LN3, constant-correlation target)

Cash is kept OUT of Sigma_hat (constant return, zero volatility), otherwise Sigma_hat
would be singular.

Open decisions (docs/PROJECT_BRIEF.md): n.3 equity granularity, n.6 final ETF list and
SIX/Xetra histories, n.7 short rate per currency.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pandas as pd


def load_prices(path: str | Path) -> pd.DataFrame:
    """Load a CSV of prices (dates as index, one column per ETF) from ``data/``."""
    raise NotImplementedError


def to_monthly_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Monthly simple returns, R_t = P_t / P_{t-1} - 1 (LN3)."""
    raise NotImplementedError


def convert_returns_to_currency(
    returns_usd: pd.DataFrame, fx_returns: pd.Series
) -> pd.DataFrame:
    """Convert USD returns into the client's currency (LN3).

    r^client_t = (1 + r^USD_t) * (1 + fx_t) - 1, where ``fx_returns`` is the monthly
    change of the price of 1 USD expressed in the client's currency. Must leave the
    returns unchanged when the client currency is USD (consistency test).
    """
    raise NotImplementedError


def get_universe(currency: str, exclusions: Sequence[str] = ()) -> pd.DataFrame:
    """Return the ETF universe metadata for a client currency.

    One row per ETF: estimation ticker (long-history US ETF), implementation ticker
    (equivalent listed in the client currency, shown as "investment vehicle"), asset
    class and attributes (region, sector, size) used for exclusions. Excluded ETFs are
    removed from the universe (budgets are renormalised downstream), never kept at 0.
    """
    raise NotImplementedError


def cash_rate(currency: str) -> float:
    """Constant annual short rate of the client's currency (cash return). Open decision n.7."""
    raise NotImplementedError


def estimate_mu_hat(returns: pd.DataFrame) -> pd.Series:
    """Annualised historical mean, mu_hat_i = 12 * mean_t(R_{i,t}) (LN3)."""
    raise NotImplementedError


def sample_covariance(returns: pd.DataFrame) -> pd.DataFrame:
    """Annualised sample covariance S = 12 / (T - 1) * sum_t (R_t - Rbar)(R_t - Rbar)^T (LN3)."""
    raise NotImplementedError


def shrink_covariance(returns: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Ledoit-Wolf shrinkage towards a constant-correlation target (LN3).

    Sigma_hat = delta * F + (1 - delta) * S. Returns ``(Sigma_hat, delta)``. The LN3
    slides refer to an "Appendix B" for delta that is not in the deck: use the
    Ledoit-Wolf (2004) estimator, e.g. via
    ``pypfopt.risk_models.CovarianceShrinkage(...).ledoit_wolf("constant_correlation")``.
    """
    raise NotImplementedError


def load_market_inputs(
    currency: str, exclusions: Sequence[str] = ()
) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """Entry point for the pages: ``(returns, mu_hat, Sigma_hat)`` for a client.

    Chains universe selection, currency conversion and estimation. Meant to be wrapped
    in ``st.cache_data`` on the page side.
    """
    raise NotImplementedError
