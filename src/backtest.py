"""Rolling backtest: the SAA, the SAA + Black-Litterman with the momentum view, and a 60/40 benchmark (LN2, LN3).

At each rebalancing date t (every 3 months, after a first window of 60 months):
1. the weights are computed ONLY from the 60 previous months (no look-ahead);
2. turnover TO_t = sum_i |x_i,t - x_i,t-|, where x_t- are the weights after their drift since the last rebalancing
   (cash is not billed); cost = c TO_t, taken from the next monthly return. No cap on the turnover.
Between two dates the weights drift with the returns. Net return of month t+1: x_t' R_t+1 + (1 - 1'x_t) r_t+1 - cost.

Only the momentum view can be replayed: the client did not hold their views in the past. A strategy is a function
(estimation returns, estimation cash returns) -> risky weights. Worked by hand in notebooks/05_analyses.ipynb.
"""

import numpy as np
import pandas as pd

from src import black_litterman as bl
from src import risk, saa

BENCHMARK_ACWI = "World Equity (ACWI)"
BENCHMARK_BOND = "Government Bonds 7-10Y"


def benchmark_returns(raw_data, currency):
    """Returns of the 60/40 lines (MSCI ACWI, government bonds 7-10Y) and of cash, in the client's currency.

    ACWI is in USD, so it is converted like the other lines (no hedging); the local bonds are already in the currency.
    """
    acwi = raw_data[BENCHMARK_ACWI]
    if currency != "USD":
        acwi = (1 + acwi) * (1 + raw_data[saa.FX[currency]]) - 1
    bonds = raw_data["US Treasuries 7-10Y" if currency == "USD" else saa.LOCAL_BONDS[currency]]
    return pd.DataFrame({BENCHMARK_ACWI: acwi, BENCHMARK_BOND: bonds}), raw_data[saa.CASH[currency]]


def make_6040_strategy():
    """60% world equity and 40% government bonds at each rebalancing, whatever the profile and the past."""
    return lambda estimation_returns, estimation_cash: pd.Series([0.60, 0.40], index=[BENCHMARK_ACWI, BENCHMARK_BOND])


def saa_on_window(raw_data, sector_weights, currency, dates, exclude=()):
    """SAA computed only on the months of the estimation window.

    The sector weights start one month earlier (the US line of month t uses the S&P 500 weights of t-1) and stop at
    the last month of the window. The equity market caps stay the ones of today (saa.EQUITY_CAPS).
    """
    sector_window = sector_weights.loc[:dates[-1]].tail(len(dates) + 1)
    return saa.build_saa(currency, data=raw_data.loc[dates], sector_weights=sector_window, include_crisis_stats=False,
                         exclude=exclude)


def make_saa_strategy(raw_data, sector_weights, currency, profile, exclude=()):
    """The SAA of the profile, recomputed on each window. raw_data is the file of saa.load_returns."""
    def strategy(estimation_returns, estimation_cash):
        saa_result = saa_on_window(raw_data, sector_weights, currency, estimation_returns.index, exclude)
        return saa_result["held_weights"].loc[profile, estimation_returns.columns]
    return strategy


def make_saa_bl_momentum_strategy(raw_data, sector_weights, currency, profile, exclude=()):
    """The SAA of each window, tilted by the momentum view only (bl.momentum_view), under the TE limit of the profile."""
    def strategy(estimation_returns, estimation_cash):
        saa_result = saa_on_window(raw_data, sector_weights, currency, estimation_returns.index, exclude)
        view = bl.momentum_view(saa_result["returns"], bl.view_baskets(saa_result))
        taa_result = bl.build_taa(saa_result, profile, [view])
        return taa_result["weights_held"]["With views"].reindex(estimation_returns.columns)
    return strategy


def drift_weights(x, period_returns):
    """Weights after one month: x_i (1 + R_i) / (1 + R_p). Cash is one of the lines, with its own return."""
    grown = x * (1 + period_returns.reindex(x.index))
    return grown / grown.sum()


def turnover(x_new, x_drifted):
    """TO = sum_i |x_new,i - x_drifted,i| (LN3)."""
    return float((x_new - x_drifted).abs().sum())


def run_backtest(returns, cash_returns, strategy, window_months=60, rebalance_every_months=3, *, cost_rate):
    """Replays the strategy month by month after the first window.

    Returns one row per month: the net return, the turnover of the month (0 except on rebalancing dates, and 0 at the
    start) and the weights held during the month (risky lines, then Cash).
    """
    lines = list(returns.columns)
    R = returns.assign(Cash=cash_returns)                                # cash is one more line, with its own return
    rows = []
    x = None
    for t in range(window_months, len(R)):
        to, cost = 0.0, 0.0
        if (t - window_months) % rebalance_every_months == 0:
            window = slice(t - window_months, t)                         # the 60 months before t, t excluded
            x_new = strategy(returns.iloc[window], cash_returns.iloc[window]).reindex(lines)
            x_new["Cash"] = 1 - x_new.sum()
            if x is not None:
                to = turnover(x_new[lines], x[lines])                    # cash is not billed
                cost = cost_rate * to
            x = x_new
        r = R.iloc[t]
        rows.append({"net_return": x @ r - cost, "turnover": to, **x})
        x = drift_weights(x, r)
    return pd.DataFrame(rows, index=returns.index[window_months:])


def ex_post_tracking_error(portfolio_returns, reference_returns):
    """std(e_t) sqrt(12), with e_t the monthly return of the portfolio minus the one of the reference (LN2)."""
    return float((portfolio_returns - reference_returns).std() * np.sqrt(12))


def performance_metrics(portfolio_returns, cash_returns):
    """Annualised return and volatility, Sharpe ratio (above cash) and max drawdown of monthly returns."""
    vol = portfolio_returns.std() * np.sqrt(12)
    return pd.Series({
        "annualised return": 12 * portfolio_returns.mean(),
        "realised vol": vol,
        "Sharpe": 12 * (portfolio_returns - cash_returns).mean() / vol,
        "max drawdown": risk.max_drawdown(portfolio_returns),
    })
