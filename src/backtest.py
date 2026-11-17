"""Rolling-window backtest with quarterly rebalancing, turnover and transaction costs.

Role
----
Replay the SAA, and the SAA + Black-Litterman with momentum views, on history, against a
simple benchmark (60/40 or equal-weight). Only momentum views can be backtested: the
client did not hold these views in the past (limit to state during the presentation).

Procedure (docs/METHODOLOGY.md section 7, courses LN2 and LN3)
---------------------------------------------------------------
At each quarterly rebalancing date t:
1. estimate Sigma_t and mu_t ONLY on the previous 60 months (no look-ahead);
2. recompute the SAA and, optionally, BL with momentum views;
3. turnover TO_t = sum_i |x_{i,t} - x_{i,t-}|, where x_{t-} are the weights after drift since
   the last rebalancing; cost = c * TO_t; optional LN3 cap sum_i |x_{i,t} - x_{i,t-}| <= limit.

Net return: R_{p,t+1} = x_t' R_{t+1} + (1 - 1'x_t) r_{t+1} - costs.

Metrics: annualised return and volatility, Sharpe, max drawdown
max_t (1 - V_t / max_{s<=t} V_s), ex-post tracking error versus the SAA = std(e_t) * sqrt(12).
"""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd

# A strategy maps the estimation window (monthly returns, cash returns) to risky weights.
Strategy = Callable[[pd.DataFrame, pd.Series], pd.Series]


def rebalance_dates(index: pd.DatetimeIndex, every_months: int = 3) -> pd.DatetimeIndex:
    """Subset of ``index`` on which the portfolio is rebalanced (quarterly by default)."""
    raise NotImplementedError


def drift_weights(x: pd.Series, period_returns: pd.Series) -> pd.Series:
    """Weights after one period of drift, x_{i,t-} = x_i (1 + R_i) / (1 + R_p).

    R_p is the portfolio return of the period, cash leg included.
    """
    raise NotImplementedError


def turnover(x_new: pd.Series, x_drifted: pd.Series) -> float:
    """TO_t = sum_i |x_{i,t} - x_{i,t-}| (LN3)."""
    raise NotImplementedError


def run_backtest(
    returns: pd.DataFrame,
    cash_returns: pd.Series,
    strategy: Strategy,
    window_months: int = 60,
    rebalance_every_months: int = 3,
    *,
    cost_rate: float,
) -> pd.DataFrame:
    """Run ``strategy`` over history and return a frame with net returns, weights and turnover.

    Uses only data strictly before each rebalancing date to compute the weights of that date.
    """
    raise NotImplementedError


def max_drawdown(portfolio_returns: pd.Series) -> float:
    """max_t (1 - V_t / max_{s<=t} V_s) on the wealth index V."""
    raise NotImplementedError


def ex_post_tracking_error(
    portfolio_returns: pd.Series, reference_returns: pd.Series
) -> float:
    """std(e_t) * sqrt(12), with e_t = portfolio return - reference (SAA) return (LN2)."""
    raise NotImplementedError


def performance_metrics(
    portfolio_returns: pd.Series, cash_returns: pd.Series
) -> pd.Series:
    """Annualised return and volatility, Sharpe ratio and max drawdown of a monthly series."""
    raise NotImplementedError
