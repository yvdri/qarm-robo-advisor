"""Rolling-window backtest with quarterly rebalancing, turnover and transaction costs.

Role
----
Replay the SAA, the SAA + Black-Litterman with momentum views, and the 60/40
benchmark on history. Only momentum views can be backtested: the client did
not hold these views in the past (limit to state during the presentation).

Procedure (docs/METHODOLOGY.md section 7, courses LN2 and LN3)
---------------------------------------------------------------
At each quarterly rebalancing date t:
1. estimate Sigma_t and mu_t ONLY on the previous 60 months (no look-ahead);
2. recompute the SAA and, optionally, BL with momentum views;
3. turnover TO_t = sum_i |x_{i,t} - x_{i,t-}|, where x_{t-} are the weights after drift since
   the last rebalancing; cost = c * TO_t; optional LN3 cap sum_i |x_{i,t} - x_{i,t-}| <= limit.

Net return: R_{p,t+1} = x_t' R_{t+1} + (1 - 1'x_t) r_{t+1} - costs.

Metrics: annualised return and volatility, Sharpe, max drawdown (``risk.max_drawdown``),
ex-post tracking error versus the SAA = std(e_t) * sqrt(12).
"""

from __future__ import annotations

from collections.abc import Callable
from numbers import Integral

import numpy as np
import pandas as pd

from src import black_litterman as bl
from src import risk, saa

# A strategy maps the estimation window (held-asset monthly returns, cash returns)
# to risky weights on exactly the same held-asset labels.
Strategy = Callable[[pd.DataFrame, pd.Series], pd.Series]

BENCHMARK_ACWI = "World Equity (ACWI)"
BENCHMARK_BOND = "Government Bonds 7-10Y"


def benchmark_returns(raw_data: pd.DataFrame, currency: str) -> tuple[pd.DataFrame, pd.Series]:
    """Return 60/40 benchmark asset returns and client-currency cash returns.

    The benchmark holds 60% MSCI ACWI and 40% government bonds with a 7-10Y
    maturity. ACWI is converted from USD into CHF or EUR with the project's
    existing FX-return convention. Local government-bond series are already in
    the client's currency. The returned cash series is passed to
    ``run_backtest`` for the common drift interface; the fully invested 60/40
    benchmark has no cash allocation.
    """
    if not isinstance(raw_data, pd.DataFrame) or raw_data.empty:
        raise ValueError("raw_data must be a non-empty DataFrame")
    if currency not in saa.CURRENCIES:
        raise ValueError(f"currency must be one of {saa.CURRENCIES}")
    _validate_monthly_data_index(raw_data.index, "raw_data")

    required = {BENCHMARK_ACWI, saa.CASH[currency]}
    bond_column = "US Treasuries 7-10Y" if currency == "USD" else saa.LOCAL_BONDS[currency]
    required.add(bond_column)
    if currency != "USD":
        required.add(saa.FX[currency])
    if required - set(raw_data.columns):
        raise ValueError("raw_data is missing benchmark columns")

    try:
        acwi = raw_data[BENCHMARK_ACWI].astype(float)
        bonds = raw_data[bond_column].astype(float)
        cash = raw_data[saa.CASH[currency]].astype(float)
        if currency != "USD":
            acwi = (1.0 + acwi) * (1.0 + raw_data[saa.FX[currency]].astype(float)) - 1.0
        values = pd.concat([acwi.rename(BENCHMARK_ACWI), bonds.rename(BENCHMARK_BOND), cash], axis=1)
    except (TypeError, ValueError) as exc:
        raise ValueError("benchmark data must be numeric") from exc
    if not np.isfinite(values.to_numpy(dtype=float)).all():
        raise ValueError("benchmark data must be finite")

    return values[[BENCHMARK_ACWI, BENCHMARK_BOND]], values.iloc[:, 2].rename(saa.CASH[currency])


def make_6040_strategy() -> Strategy:
    """Return the profile-independent quarterly 60/40 target strategy."""
    def strategy(estimation_returns: pd.DataFrame, estimation_cash: pd.Series) -> pd.Series:
        if not isinstance(estimation_returns, pd.DataFrame) or estimation_returns.empty:
            raise ValueError("estimation_returns must be a non-empty DataFrame")
        if list(estimation_returns.columns) != [BENCHMARK_ACWI, BENCHMARK_BOND]:
            raise ValueError("benchmark returns must contain ACWI and 7-10Y government bonds")
        if not isinstance(estimation_cash, pd.Series) or not estimation_cash.index.equals(estimation_returns.index):
            raise ValueError("benchmark estimation returns and cash must have matching dates")
        return pd.Series([0.60, 0.40], index=estimation_returns.columns, dtype=float)

    return strategy


def _validate_monthly_data_index(index: pd.Index, name: str) -> None:
    """Validate an ordered, unique and consecutive monthly index."""
    if not isinstance(index, (pd.PeriodIndex, pd.DatetimeIndex)) or index.empty:
        raise ValueError(f"{name} must use a non-empty PeriodIndex or DatetimeIndex")
    if index.has_duplicates:
        raise ValueError(f"{name} dates must be unique")
    if not index.is_monotonic_increasing:
        raise ValueError(f"{name} dates must be chronological")

    monthly = index.asfreq("M") if isinstance(index, pd.PeriodIndex) else index.to_period("M")
    if monthly.has_duplicates:
        raise ValueError(f"{name} must contain one observation per month")
    expected = pd.period_range(monthly[0], monthly[-1], freq="M")
    if not monthly.equals(expected):
        raise ValueError(f"{name} must contain consecutive monthly observations")


def _saa_required_columns(currency: str) -> set[str]:
    """Return the raw data columns required by ``saa.client_returns``."""
    required = set(saa.USD_LINES) | {saa.CASH[currency]}
    if currency != "USD":
        required |= {saa.FX[currency], saa.LOCAL_BONDS[currency]}
    return required


def _make_saa_strategy_builder(
    raw_data: pd.DataFrame,
    sector_weights: pd.DataFrame,
    currency: str,
    profile: str,
    return_saa_result: bool = False,
) -> Strategy:
    """Create a rolling-window SAA strategy or SAA-result builder.

    The backtest input returns must be the detailed client-currency held-asset
    returns produced by ``saa.client_returns``. At each call, this wrapper
    selects the exact raw-data window supplied by the engine and passes only
    that window to ``saa.build_saa``. Sector weights must contain the month
    immediately before the first return in each window because the SAA history
    uses ``sector_weights.shift(1)``. No sector-weight observation after the
    last estimation month is passed to the SAA.

    The existing static ``saa.EQUITY_CAPS`` are deliberately preserved. Thus,
    this is a rolling historical SAA conditional on the project's static
    market-cap inputs, not a reconstruction using historical market caps.
    """
    if not isinstance(raw_data, pd.DataFrame) or raw_data.empty:
        raise ValueError("raw_data must be a non-empty DataFrame")
    if not isinstance(sector_weights, pd.DataFrame) or sector_weights.empty:
        raise ValueError("sector_weights must be a non-empty DataFrame")
    if currency not in saa.CURRENCIES:
        raise ValueError(f"currency must be one of {saa.CURRENCIES}")
    if profile not in saa.PROFILES:
        raise ValueError(f"profile must be one of {saa.PROFILES}")

    _validate_monthly_data_index(raw_data.index, "raw_data")
    _validate_monthly_data_index(sector_weights.index, "sector_weights")
    if not isinstance(sector_weights.index, type(raw_data.index)):
        raise ValueError("raw_data and sector_weights must use the same index type")
    if sector_weights.columns.has_duplicates:
        raise ValueError("sector weight labels must be unique")
    if set(saa.SECTORS) - set(sector_weights.columns):
        raise ValueError("sector_weights is missing required sector labels")
    if _saa_required_columns(currency) - set(raw_data.columns):
        raise ValueError("raw_data is missing required SAA columns")

    try:
        raw_values = raw_data.to_numpy(dtype=float)
        sector_values = sector_weights[saa.SECTORS].to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("raw_data and sector_weights must be numeric") from exc
    if not np.isfinite(raw_values).all() or not np.isfinite(sector_values).all():
        raise ValueError("raw_data and sector_weights must be finite")

    def strategy(estimation_returns: pd.DataFrame, estimation_cash: pd.Series) -> pd.Series:
        if not isinstance(estimation_returns, pd.DataFrame) or estimation_returns.empty:
            raise ValueError("estimation_returns must be a non-empty DataFrame")
        if not isinstance(estimation_cash, pd.Series) or estimation_cash.empty:
            raise ValueError("estimation_cash must be a non-empty Series")
        if not estimation_returns.index.equals(estimation_cash.index):
            raise ValueError("estimation returns and cash must have matching dates")
        if not estimation_returns.index.isin(raw_data.index).all():
            raise ValueError("estimation dates must be available in raw_data")

        raw_window = raw_data.loc[estimation_returns.index]
        last_estimation_date = estimation_returns.index[-1]
        available_sector_weights = sector_weights.loc[
            sector_weights.index <= last_estimation_date,
            saa.SECTORS,
        ]
        if len(available_sector_weights) < len(estimation_returns.index) + 1:
            raise ValueError("sector_weights must include the month before the estimation window")
        sector_window = available_sector_weights.tail(len(estimation_returns.index) + 1)
        if sector_window.index[-1] != last_estimation_date:
            raise ValueError("sector_weights must be available through the last estimation month")
        if sector_window.shift(1).reindex(estimation_returns.index).isna().any().any():
            raise ValueError("sector_weights must provide the prior month for every return")

        held_returns, expected_cash = saa.client_returns(raw_window, currency)
        if not held_returns.index.equals(estimation_returns.index):
            raise ValueError("SAA held returns and estimation dates must match")
        if set(held_returns.columns) != set(estimation_returns.columns):
            raise ValueError("SAA held returns and estimation labels must match")
        try:
            supplied_values = estimation_returns[held_returns.columns].to_numpy(dtype=float)
            expected_values = held_returns.to_numpy(dtype=float)
            supplied_cash = estimation_cash.reindex(expected_cash.index).to_numpy(dtype=float)
            expected_cash_values = expected_cash.to_numpy(dtype=float)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("estimation returns and cash must be numeric and aligned") from exc
        if not np.isfinite(supplied_values).all() or not np.isfinite(supplied_cash).all():
            raise ValueError("estimation returns and cash must be finite")
        if not np.allclose(supplied_values, expected_values, rtol=0.0, atol=1e-12):
            raise ValueError("estimation returns do not match client-currency held returns")
        if not np.allclose(supplied_cash, expected_cash_values, rtol=0.0, atol=1e-12):
            raise ValueError("estimation cash does not match the selected client currency")

        saa_result = saa.build_saa(
            currency,
            data=raw_window,
            sector_weights=sector_window,
            include_crisis_stats=False,
        )
        held_weights = saa_result["held_weights"]
        line_weights = saa_result["line_weights"]
        if profile not in held_weights.index or "Cash" not in line_weights.columns:
            raise ValueError("SAA output is missing the requested profile or cash weight")
        risky_weights = held_weights.loc[profile]
        if set(risky_weights.index) != set(estimation_returns.columns):
            raise ValueError("SAA weights and estimation return labels must match")
        risky_weights = risky_weights.reindex(estimation_returns.columns)
        cash_weight = float(line_weights.loc[profile, "Cash"])
        if not np.isfinite(risky_weights.to_numpy(dtype=float)).all() or not np.isfinite(cash_weight):
            raise ValueError("SAA weights must be finite")
        if not np.isclose(risky_weights.sum() + cash_weight, 1.0, rtol=0.0, atol=1e-10):
            raise ValueError("SAA risky and cash weights must be fully invested")
        return saa_result if return_saa_result else risky_weights

    return strategy


def make_saa_strategy(
    raw_data: pd.DataFrame,
    sector_weights: pd.DataFrame,
    currency: str,
    profile: str,
) -> Strategy:
    """Create the rolling-window SAA strategy used by ``run_backtest``."""
    return _make_saa_strategy_builder(
        raw_data,
        sector_weights,
        currency,
        profile,
        return_saa_result=False,
    )


def make_saa_bl_momentum_strategy(
    raw_data: pd.DataFrame,
    sector_weights: pd.DataFrame,
    currency: str,
    profile: str,
) -> Strategy:
    """Create a rolling SAA + Black-Litterman momentum strategy.

    The wrapper recomputes the SAA on each estimation window, creates only the
    existing 12-1 momentum view with the existing size and confidence, and
    applies ``build_taa`` with the profile's existing tracking-error constraint.
    Client view specifications are intentionally not accepted or used.
    """
    saa_result_builder = _make_saa_strategy_builder(
        raw_data,
        sector_weights,
        currency,
        profile,
        return_saa_result=True,
    )

    def strategy(estimation_returns: pd.DataFrame, estimation_cash: pd.Series) -> pd.Series:
        saa_result = saa_result_builder(estimation_returns, estimation_cash)
        baskets = bl.view_baskets(saa_result)
        views = bl.views_from_specs(
            [],
            baskets,
            momentum_confidence=bl.MOMENTUM_CONFIDENCE,
            R=saa_result["returns"],
        )
        taa_result = bl.build_taa(saa_result, profile, views)
        if len(views) != 1 or not views[0].label.startswith("Momentum:"):
            raise ValueError("the backtest must use exactly one momentum view")

        risky_weights = taa_result["weights_held"]["With views"]
        if set(risky_weights.index) != set(estimation_returns.columns):
            raise ValueError("Black-Litterman weights and return labels must match")
        risky_weights = risky_weights.reindex(estimation_returns.columns)
        cash_weight = float(taa_result["cash"]["With views"])
        if not np.isfinite(risky_weights.to_numpy(dtype=float)).all() or not np.isfinite(cash_weight):
            raise ValueError("Black-Litterman weights must be finite")
        if not np.isclose(risky_weights.sum() + cash_weight, 1.0, rtol=0.0, atol=1e-10):
            raise ValueError("Black-Litterman risky and cash weights must be fully invested")
        return risky_weights

    return strategy


def _aligned_return_series(
    first: pd.Series,
    second: pd.Series,
    first_name: str,
    second_name: str,
) -> tuple[pd.Series, pd.Series]:
    """Validate and align two labelled finite return series."""
    if not isinstance(first, pd.Series) or not isinstance(second, pd.Series):
        raise ValueError(f"{first_name} and {second_name} must be pandas Series")
    if first.empty or second.empty:
        raise ValueError(f"{first_name} and {second_name} must not be empty")
    if first.index.has_duplicates or second.index.has_duplicates:
        raise ValueError("return labels must be unique")
    if set(first.index) != set(second.index):
        raise ValueError(f"{first_name} and {second_name} must have matching labels")

    try:
        first_values = first.to_numpy(dtype=float)
        second_values = second.reindex(first.index).to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("returns must be numeric") from exc
    if not np.isfinite(first_values).all() or not np.isfinite(second_values).all():
        raise ValueError("returns must be finite")
    return (
        pd.Series(first_values, index=first.index),
        pd.Series(second_values, index=first.index),
    )


def rebalance_dates(index: pd.DatetimeIndex, every_months: int = 3) -> pd.DatetimeIndex:
    """Return dates rebalance every ``every_months`` observations from the first date.

    The caller supplies the eligible monthly dates. The schedule is anchored to
    the first supplied date, not to calendar quarter or year boundaries.
    """
    if not isinstance(index, pd.DatetimeIndex) or index.empty:
        raise ValueError("index must be a non-empty DatetimeIndex")
    if not isinstance(every_months, Integral) or isinstance(every_months, bool) or every_months <= 0:
        raise ValueError("every_months must be a positive integer")
    if not index.is_monotonic_increasing:
        raise ValueError("index must be chronological")
    if index.has_duplicates:
        raise ValueError("index dates must be unique")

    monthly_index = index.to_period("M")
    if monthly_index.has_duplicates:
        raise ValueError("index must contain one observation per month")
    expected_months = pd.period_range(monthly_index[0], monthly_index[-1], freq="M")
    if not monthly_index.equals(expected_months):
        raise ValueError("index must contain consecutive monthly observations")

    return index[::int(every_months)]


def drift_weights(x: pd.Series, period_returns: pd.Series) -> pd.Series:
    """Weights after one period of drift, x_{i,t-} = x_i (1 + R_i) / (1 + R_p).

    Both labelled Series must contain the same assets, including an explicit
    cash component and its remuneration. No cash return is assumed implicitly.
    ``R_p`` is the portfolio return of the period, cash leg included.
    """
    if x.empty or period_returns.empty:
        raise ValueError("weights and period returns must not be empty")
    if x.index.has_duplicates or period_returns.index.has_duplicates:
        raise ValueError("weights and return labels must be unique")
    if set(x.index) != set(period_returns.index):
        raise ValueError("weights and period returns must have matching labels")

    try:
        weights = x.to_numpy(dtype=float)
        returns = period_returns.reindex(x.index).to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("weights and period returns must be numeric") from exc
    if not np.isfinite(weights).all() or not np.isfinite(returns).all():
        raise ValueError("weights and period returns must be finite")
    if not np.isclose(weights.sum(), 1.0, rtol=0.0, atol=1e-10):
        raise ValueError("weights must be fully invested")

    remaining_wealth = float(np.dot(weights, 1.0 + returns))
    if not np.isfinite(remaining_wealth) or remaining_wealth <= 0:
        raise ValueError("remaining portfolio wealth must be finite and positive")
    return pd.Series(weights * (1.0 + returns) / remaining_wealth, index=x.index)


def turnover(x_new: pd.Series, x_drifted: pd.Series) -> float:
    """TO_t = sum_i |x_{i,t} - x_{i,t-}| (LN3)."""
    if x_new.empty or x_drifted.empty:
        raise ValueError("portfolio weights must not be empty")
    if x_new.index.has_duplicates or x_drifted.index.has_duplicates:
        raise ValueError("portfolio weight labels must be unique")
    if set(x_new.index) != set(x_drifted.index):
        raise ValueError("portfolio weights must have matching labels")

    try:
        new_weights = x_new.to_numpy(dtype=float)
        drifted_weights = x_drifted.reindex(x_new.index).to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("portfolio weights must be numeric") from exc
    if not np.isfinite(new_weights).all() or not np.isfinite(drifted_weights).all():
        raise ValueError("portfolio weights must be finite")
    return float(np.abs(new_weights - drifted_weights).sum())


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

    The first eligible date is after ``window_months`` observations. Initial
    turnover and initial transaction cost are zero. Cash is included in gross
    returns and weight drift, but excluded from billed turnover. A transaction
    cost is deducted once from the first monthly net return following each
    rebalancing. The returned frame is indexed by the out-of-sample monthly
    dates and contains ``net_return``, ``turnover`` and one weight column per
    risky asset plus ``Cash``.
    """
    if not isinstance(returns, pd.DataFrame) or returns.empty:
        raise ValueError("returns must be a non-empty DataFrame")
    if not isinstance(cash_returns, pd.Series) or cash_returns.empty:
        raise ValueError("cash_returns must be a non-empty Series")
    if not callable(strategy):
        raise ValueError("strategy must be callable")
    if not isinstance(window_months, Integral) or isinstance(window_months, bool) or window_months <= 0:
        raise ValueError("window_months must be a positive integer")
    if not isinstance(rebalance_every_months, Integral) or isinstance(rebalance_every_months, bool) or rebalance_every_months <= 0:
        raise ValueError("rebalance_every_months must be a positive integer")
    if not np.isfinite(cost_rate) or cost_rate < 0:
        raise ValueError("cost_rate must be finite and non-negative")
    if returns.columns.has_duplicates:
        raise ValueError("return asset labels must be unique")
    if "Cash" in returns.columns:
        raise ValueError("returns must contain risky assets only; cash is supplied separately")
    if saa.US_LINE in returns.columns and set(saa.SECTORS) & set(returns.columns):
        raise ValueError(
            "returns must not contain both US Large Cap Equity and its sectors"
        )
    if returns.index.has_duplicates or cash_returns.index.has_duplicates:
        raise ValueError("return dates must be unique")
    if not isinstance(returns.index, (pd.PeriodIndex, pd.DatetimeIndex)):
        raise ValueError("returns must have a PeriodIndex or DatetimeIndex")
    if not isinstance(cash_returns.index, type(returns.index)):
        raise ValueError("cash_returns must use the same index type as returns")
    if not returns.index.equals(cash_returns.index):
        raise ValueError("returns and cash_returns must have matching dates")

    try:
        return_values = returns.to_numpy(dtype=float)
        cash_values = cash_returns.to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("returns and cash_returns must be numeric") from exc
    if not np.isfinite(return_values).all() or not np.isfinite(cash_values).all():
        raise ValueError("returns and cash_returns must be finite")

    if isinstance(returns.index, pd.PeriodIndex):
        monthly_index = returns.index.asfreq("M")
        date_index = monthly_index.to_timestamp(how="end").normalize()
    else:
        monthly_index = returns.index.to_period("M")
        date_index = returns.index
    if monthly_index.has_duplicates:
        raise ValueError("returns must contain one observation per month")
    expected_months = pd.period_range(monthly_index[0], monthly_index[-1], freq="M")
    if not monthly_index.equals(expected_months):
        raise ValueError("returns must contain consecutive monthly observations")

    if len(returns) <= window_months:
        raise ValueError("returns must contain observations after the estimation window")
    eligible_dates = date_index[window_months:]
    rebalance_schedule = set(rebalance_dates(eligible_dates, rebalance_every_months))

    asset_labels = returns.columns
    output_index = returns.index[window_months:]
    output = pd.DataFrame(index=output_index, columns=["net_return", "turnover", *asset_labels, "Cash"], dtype=float)
    current_weights: pd.Series | None = None

    for position in range(window_months, len(returns)):
        current_date = date_index[position]
        transaction_turnover = 0.0
        transaction_cost = 0.0

        if current_date in rebalance_schedule:
            estimation_returns = returns.iloc[position - window_months:position]
            estimation_cash = cash_returns.iloc[position - window_months:position]
            risky_weights = strategy(estimation_returns, estimation_cash)
            if not isinstance(risky_weights, pd.Series) or risky_weights.empty:
                raise ValueError("strategy must return a non-empty pandas Series")
            if risky_weights.index.has_duplicates or set(risky_weights.index) != set(asset_labels):
                raise ValueError("strategy weights must match risky return labels")
            try:
                risky_values = risky_weights.reindex(asset_labels).to_numpy(dtype=float)
            except (TypeError, ValueError) as exc:
                raise ValueError("strategy weights must be numeric") from exc
            if not np.isfinite(risky_values).all():
                raise ValueError("strategy weights must be finite")

            new_weights = pd.Series(risky_values, index=asset_labels)
            new_weights.loc["Cash"] = 1.0 - new_weights.sum()
            if current_weights is not None:
                transaction_turnover = turnover(
                    new_weights.drop(index="Cash"),
                    current_weights.drop(index="Cash"),
                )
                transaction_cost = float(cost_rate) * transaction_turnover
            current_weights = new_weights

        if current_weights is None:
            raise ValueError("no portfolio weights available before the first return")

        period_returns = pd.Series(
            np.r_[return_values[position], cash_values[position]],
            index=[*asset_labels, "Cash"],
        )
        gross_return = float(current_weights @ period_returns)
        output.loc[output_index[position - window_months], "net_return"] = gross_return - transaction_cost
        output.loc[output_index[position - window_months], "turnover"] = transaction_turnover
        output.loc[output_index[position - window_months], [*asset_labels, "Cash"]] = current_weights
        current_weights = drift_weights(current_weights, period_returns)

    return output


def ex_post_tracking_error(
    portfolio_returns: pd.Series, reference_returns: pd.Series
) -> float:
    """std(e_t) * sqrt(12), with e_t = portfolio return - reference (SAA) return (LN2)."""
    portfolio, reference = _aligned_return_series(
        portfolio_returns,
        reference_returns,
        "portfolio returns",
        "reference returns",
    )
    active_returns = portfolio - reference
    tracking_error = active_returns.std() * np.sqrt(12)
    if not np.isfinite(tracking_error):
        raise ValueError("tracking error must be calculable from at least two observations")
    return float(tracking_error)


def performance_metrics(
    portfolio_returns: pd.Series, cash_returns: pd.Series
) -> pd.Series:
    """Annualised return and volatility, Sharpe ratio and max drawdown of a monthly series."""
    portfolio, cash = _aligned_return_series(
        portfolio_returns,
        cash_returns,
        "portfolio returns",
        "cash returns",
    )
    annualised_return = 12 * portfolio.mean()
    annualised_volatility = portfolio.std() * np.sqrt(12)
    if not np.isfinite(annualised_volatility) or annualised_volatility <= 0:
        raise ValueError("portfolio annualised volatility must be finite and strictly positive")

    annualised_excess_return = 12 * (portfolio - cash).mean()
    return pd.Series(
        {
            "annualised return": float(annualised_return),
            "realised vol": float(annualised_volatility),
            "Sharpe": float(annualised_excess_return / annualised_volatility),
            "max drawdown": risk.max_drawdown(portfolio),
        }
    )
