"""Risk of a portfolio: contributions, diversification, VaR/ES, probability of loss, stress tests (LN5, LN6).

The only copy of these formulas: saa.py, black_litterman.py and backtest.py import them. Weights x add up to 1
(the portfolio is fully invested), all figures are annualised. Worked by hand in notebooks/04_analyses.ipynb.
"""

import numpy as np
import pandas as pd
from scipy.stats import norm

# The three crises of the site, first and last month included: from the month-end peak of world equities to their trough.
# 2022 is the calendar year: for a CHF or EUR client the loss went on after the September trough, as the dollar fell
CRISES = {
    "Global Financial Crisis": ("2007-11", "2009-02"),
    "COVID-19": ("2020-02", "2020-03"),
    "2022 Market Downturn": ("2022-01", "2022-12"),
}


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


def compounded_outcomes(mu_p, sigma_p, horizon_years, alpha):
    """Value after T years of 1 invested, the returns compounded: the Gaussian VaR applied to log returns.

    The log of the value is normal, N(a, b^2) with a = m T and b = v sqrt(T), where m and v give one year the expected
    return mu_p and the volatility sigma_p. Returns the expected value (1 + mu_p)^T, the values reached in the worst
    and in the best 1 - alpha of cases (VaR and its mirror), the average value in the worst 1 - alpha of cases (ES)
    and the probability of ending below 1. T can be an array (a chart over the years).
    """
    T = np.asarray(horizon_years, dtype=float)
    v2 = np.log(1 + (sigma_p / (1 + mu_p)) ** 2)
    a, b, z = (np.log(1 + mu_p) - v2 / 2) * T, np.sqrt(v2 * T), norm.ppf(alpha)
    expected = (1 + mu_p) ** T
    with np.errstate(divide="ignore", invalid="ignore"):
        loss = np.where(b > 0, norm.cdf(-a / b), (a < 0).astype(float))
    return {"expected": expected, "worst": np.exp(a - z * b), "best": np.exp(a + z * b),
            "worst_average": expected * norm.cdf(-z - b) / (1 - alpha), "loss_probability": loss}


def stress_test(x, returns, episodes):
    """Return of the portfolio x, weights kept fixed, over each episode: prod_t (1 + x' R_t) - 1.

    episodes: {label: (first month, last month)}, both months included, e.g. {"2022": ("2022-01", "2022-12")}.
    """
    portfolio = returns[x.index] @ x
    return pd.Series({label: (1 + portfolio.loc[start:end]).prod() - 1 for label, (start, end) in episodes.items()})


def recovery_months(x, returns, start, end):
    """Months from the start of an episode until the portfolio x is back to its starting value, after its lowest point
    in the episode. 0 if it never lost money, None if it is still below at the end of the data."""
    wealth = (1 + returns.loc[start:, x.index] @ x).cumprod()
    trough = wealth.loc[:end].idxmin()
    if wealth[trough] >= 1:
        return 0
    back = wealth.loc[trough:] >= 1
    return int(wealth.index.get_loc(back.idxmax())) + 1 if back.any() else None


def max_drawdown(portfolio_returns):
    """Largest fall from a peak of the wealth V_t = prod (1 + R_u), starting at 1, as a negative number."""
    wealth = (1 + portfolio_returns).cumprod()
    return float((wealth / np.maximum(wealth.cummax(), 1) - 1).min())
