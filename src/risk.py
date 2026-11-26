"""Risk of a portfolio: contributions, diversification, VaR/ES, probability of loss, stress tests (LN5, LN6).

The only copy of these formulas: saa.py, black_litterman.py and backtest.py import them. Weights x hold the risky
lines only (cash has no risk), all figures are annualised. Worked by hand in notebooks/05_analyses.ipynb.
"""

import numpy as np
import pandas as pd
from scipy.stats import norm


def portfolio_vol(x, Sigma):
    """sigma(x) = sqrt(x' Sigma x)."""
    return float(np.sqrt(x @ Sigma @ x))


def marginal_risk(x, Sigma):
    """MR_i = (Sigma x)_i / sigma(x) (LN5)."""
    return (Sigma @ x) / portfolio_vol(x, Sigma)


def risk_contributions(x, Sigma, relative=True):
    """RC_i = x_i MR_i, they add up to sigma(x) (Euler, LN5). Relative: RC_i / sigma(x), they add up to 1."""
    if relative:
        return x * (Sigma @ x) / (x @ Sigma @ x)
    return x * marginal_risk(x, Sigma)


def diversification_ratio(x, Sigma):
    """DR(x) = x' sigma / sigma(x): the weighted volatilities of the lines over the volatility of the portfolio (LN6).

    1 without diversification (all lines perfectly correlated), above 1 otherwise.
    """
    x = x.reindex(Sigma.index)
    return float(x @ np.sqrt(np.diag(Sigma)) / portfolio_vol(x, Sigma))


def concentration_index(rc_relative):
    """H* = (n sum RC%_i^2 - 1) / (n - 1): 0 if every line has the same share of the risk, 1 if one line has it all (LN6).

    It reads the risk shares as a distribution, so it is not defined (NaN, "N/A" on the page) with a single line or
    when a line lowers the risk (negative contribution).
    """
    rc = np.asarray(rc_relative, dtype=float)
    n = len(rc)
    if n == 1 or (rc < -1e-10).any():
        return float("nan")
    return float((n * np.sum(rc ** 2) - 1) / (n - 1))


def gaussian_var(mu_p, sigma_p, horizon_years, alpha):
    """VaR_a = -mu T + Phi^-1(a) sigma sqrt(T): the loss not exceeded with probability a over T years (LN6)."""
    return float(-mu_p * horizon_years + norm.ppf(alpha) * sigma_p * np.sqrt(horizon_years))


def gaussian_es(mu_p, sigma_p, horizon_years, alpha):
    """ES_a = -mu T + sigma sqrt(T) phi(Phi^-1(a)) / (1 - a): the average loss beyond the VaR (LN6)."""
    return float(-mu_p * horizon_years + sigma_p * np.sqrt(horizon_years) * norm.pdf(norm.ppf(alpha)) / (1 - alpha))


def loss_probability(mu_p, sigma_p, horizon_years):
    """P(return over T years < 0) = Phi(-mu sqrt(T) / sigma), returns assumed normal."""
    if sigma_p == 0:                                                     # no risk: a loss only if the return is negative
        return float(mu_p < 0)
    return float(norm.cdf(-mu_p * np.sqrt(horizon_years) / sigma_p))


def stress_test(x, returns, episodes):
    """Return of the portfolio x, weights kept fixed, over each episode: prod_t (1 + x' R_t) - 1.

    episodes: {label: (first month, last month)}, both months included, e.g. {"2022": ("2022-01", "2022-12")}.
    Cash is a column of returns like the others, so x must add up to 1 with it.
    """
    portfolio = returns[x.index] @ x
    return pd.Series({label: (1 + portfolio.loc[start:end]).prod() - 1 for label, (start, end) in episodes.items()})


def max_drawdown(portfolio_returns):
    """Largest fall from a peak of the wealth V_t = prod (1 + R_u), starting at 1, as a negative number."""
    wealth = (1 + portfolio_returns).cumprod()
    return float((wealth / np.maximum(wealth.cummax(), 1) - 1).min())
