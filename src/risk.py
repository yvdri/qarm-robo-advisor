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

Implemented: ``portfolio_vol``, ``marginal_risk``, ``risk_contributions``,
``diversification_ratio``, ``concentration_index``, the Gaussian risk measures,
``stress_test`` and ``max_drawdown`` (the only copy: ``saa.py`` imports the risk
contribution primitives). The remaining function is the backtest signature.

Gaussian risk measures use the Black-Litterman posterior expected returns, with cash
remuneration included in the total portfolio expected return. Without active views,
the posterior equals the implied prior. These are forward-looking estimates conditional
on the Black-Litterman assumptions and client views; see docs/PROJECT_BRIEF.md decision n.5.
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd
from scipy.stats import norm


def portfolio_vol(x: pd.Series, Sigma: pd.DataFrame) -> float:
    """sigma(x) = sqrt(x' Sigma x) (annualised). Cash is not in ``x`` nor in ``Sigma``."""
    return float(np.sqrt(x @ Sigma @ x))


def _aligned_weights_and_covariance(x: pd.Series, Sigma: pd.DataFrame) -> tuple[pd.Series, pd.DataFrame]:
    """Validate and align labelled portfolio weights and covariance matrix."""
    if x.empty or Sigma.empty:
        raise ValueError("weights and covariance matrix must not be empty")
    if x.index.has_duplicates or Sigma.index.has_duplicates or Sigma.columns.has_duplicates:
        raise ValueError("weights and covariance labels must be unique")
    if not Sigma.index.equals(Sigma.columns):
        raise ValueError("covariance matrix index and columns must contain the same labels in the same order")
    if set(x.index) != set(Sigma.index):
        raise ValueError("weights and covariance matrix must contain the same asset labels")
    return x.reindex(Sigma.index), Sigma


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
    """DR(x) = (x' sigma) / sqrt(x' Sigma x): >= 1 for valid long-only portfolios (LN5/LN6)."""
    x, Sigma = _aligned_weights_and_covariance(x, Sigma)
    portfolio_volatility = portfolio_vol(x, Sigma)
    if not np.isfinite(portfolio_volatility) or portfolio_volatility <= 0:
        raise ValueError("portfolio volatility must be finite and strictly positive")
    if len(x) == 1:
        return 1.0

    variances = np.diag(Sigma.to_numpy(dtype=float))
    if not np.isfinite(variances).all() or (variances < 0).any():
        raise ValueError("covariance matrix must have finite, non-negative variances")
    asset_volatilities = np.sqrt(variances)
    return float(x.to_numpy(dtype=float) @ asset_volatilities / portfolio_volatility)


def concentration_index(rc_relative: pd.Series) -> float:
    """H* = (n * sum_i RC%_i^2 - 1) / (n - 1) (LN5/LN6).

    The normalized Herfindahl interpretation requires non-negative relative
    contributions summing to one. A single asset has a zero denominator, and
    materially negative contributions are not a probability distribution, so
    both cases return NaN because the standard concentration interpretation is
    unavailable.
    """
    if rc_relative.empty:
        raise ValueError("relative risk contributions must not be empty")

    rc = rc_relative.to_numpy(dtype=float)
    if not np.isfinite(rc).all():
        raise ValueError("relative risk contributions must be finite")
    if not np.isclose(rc.sum(), 1.0, rtol=0.0, atol=1e-10):
        raise ValueError("relative risk contributions must sum to 1")
    if len(rc) == 1:
        return float("nan")
    if (rc < -1e-10).any():
        return float("nan")
    return float((len(rc) * np.square(rc).sum() - 1.0) / (len(rc) - 1))


def _validate_gaussian_inputs(
    mu_p: float,
    sigma_p: float,
    horizon_years: float,
    alpha: float | None = None,
) -> tuple[float, ...]:
    """Validate annual Gaussian risk inputs and return them as floats."""
    values = (mu_p, sigma_p, horizon_years) if alpha is None else (mu_p, sigma_p, horizon_years, alpha)
    if not all(np.isfinite(value) for value in values):
        raise ValueError("Gaussian risk inputs must be finite")
    if sigma_p < 0:
        raise ValueError("portfolio volatility must be non-negative")
    if horizon_years <= 0:
        raise ValueError("investment horizon must be strictly positive")
    if alpha is not None and not 0 < alpha < 1:
        raise ValueError("confidence level must be strictly between 0 and 1")
    return tuple(float(value) for value in values)


def gaussian_var(mu_p: float, sigma_p: float, horizon_years: float, alpha: float) -> float:
    """VaR_a = -mu_p T + Phi^{-1}(a) sigma_p sqrt(T), with annual mu_p and sigma_p (LN6)."""
    mu_p, sigma_p, horizon_years, alpha = _validate_gaussian_inputs(
        mu_p, sigma_p, horizon_years, alpha
    )
    if sigma_p == 0:
        return float(-mu_p * horizon_years)
    return float(-mu_p * horizon_years + norm.ppf(alpha) * sigma_p * np.sqrt(horizon_years))


def gaussian_es(mu_p: float, sigma_p: float, horizon_years: float, alpha: float) -> float:
    """ES_a = -mu_p T + sigma_p sqrt(T) * phi(Phi^{-1}(a)) / (1 - a) (LN6)."""
    mu_p, sigma_p, horizon_years, alpha = _validate_gaussian_inputs(
        mu_p, sigma_p, horizon_years, alpha
    )
    if sigma_p == 0:
        return float(-mu_p * horizon_years)
    z_alpha = norm.ppf(alpha)
    return float(-mu_p * horizon_years + sigma_p * np.sqrt(horizon_years) * norm.pdf(z_alpha) / (1 - alpha))


def loss_probability(mu_p: float, sigma_p: float, horizon_years: float) -> float:
    """P(loss over T) = Phi(-mu_p sqrt(T) / sigma_p), normal hypothesis."""
    mu_p, sigma_p, horizon_years = _validate_gaussian_inputs(mu_p, sigma_p, horizon_years)
    if sigma_p == 0:
        # With zero volatility the terminal return is deterministic: a loss
        # occurs exactly when the annual expected return is negative.
        return float(mu_p < 0)
    return float(norm.cdf(-mu_p * np.sqrt(horizon_years) / sigma_p))


def stress_test(
    x: pd.Series,
    returns: pd.DataFrame,
    episodes: Mapping[str, tuple[str, str]],
) -> pd.Series:
    """Cumulative return prod_t (1 + x' R_t) - 1 of fixed weights over each episode.

    ``episodes`` maps a label to ``(start, end)`` dates, e.g. the 2008 financial crisis
    (Oct 2007 - Feb 2009), Covid (Feb - Mar 2020) and 2022.
    """
    if x.empty:
        raise ValueError("portfolio weights must not be empty")
    if returns.empty:
        raise ValueError("historical returns must not be empty")
    if not episodes:
        raise ValueError("stress-test episodes must not be empty")
    if x.index.has_duplicates:
        raise ValueError("portfolio weight labels must be unique")
    if returns.columns.has_duplicates:
        raise ValueError("historical return labels must be unique")

    try:
        weights = x.to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("portfolio weights must be numeric") from exc
    if not np.isfinite(weights).all():
        raise ValueError("portfolio weights must be finite")

    missing_assets = [asset for asset in x.index if asset not in returns.columns]
    if missing_assets:
        raise ValueError(f"historical returns are missing portfolio assets: {missing_assets}")

    try:
        aligned_returns = returns.loc[:, x.index].to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("historical returns must be numeric") from exc

    if isinstance(returns.index, pd.PeriodIndex):
        monthly_index = returns.index.asfreq("M")
    elif isinstance(returns.index, pd.DatetimeIndex):
        monthly_index = returns.index.to_period("M")
    else:
        raise ValueError("historical returns must have a DatetimeIndex or PeriodIndex")
    if monthly_index.has_duplicates:
        raise ValueError("historical returns must contain at most one observation per month")

    results: dict[str, float] = {}
    for label, bounds in episodes.items():
        if not isinstance(bounds, (tuple, list)) or len(bounds) != 2:
            raise ValueError(f"episode {label!r} must contain a start and end date")
        if any(value is None or pd.isna(value) for value in bounds):
            raise ValueError(f"episode {label!r} has invalid dates")
        try:
            start = pd.Period(bounds[0], freq="M")
            end = pd.Period(bounds[1], freq="M")
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"episode {label!r} has invalid dates") from exc
        if pd.isna(start) or pd.isna(end):
            raise ValueError(f"episode {label!r} has invalid dates")
        if start > end:
            raise ValueError(f"episode {label!r} starts after it ends")

        mask = (monthly_index >= start) & (monthly_index <= end)
        episode_months = monthly_index[mask]
        expected_months = pd.period_range(start, end, freq="M")
        missing_months = expected_months[~expected_months.isin(episode_months)]
        if len(missing_months):
            raise ValueError(
                f"episode {label!r} has incomplete historical coverage: missing months {list(missing_months)}"
            )
        episode_values = aligned_returns[mask]
        if not np.isfinite(episode_values).all():
            raise ValueError(f"historical returns are missing or non-finite in episode {label!r}")

        monthly_portfolio_returns = episode_values @ weights
        results[label] = float((1.0 + monthly_portfolio_returns).prod() - 1.0)

    return pd.Series(results, dtype=float)


def max_drawdown(portfolio_returns: pd.Series) -> float:
    """Largest fall from a peak of the cumulative wealth (starting at 1), as a negative number.

    min_t (V_t / max_{s<=t} V_s - 1), with V_t = prod_{u<=t} (1 + R_u).
    """
    wealth = (1 + portfolio_returns).cumprod()
    return float((wealth / np.maximum(wealth.cummax(), 1) - 1).min())
