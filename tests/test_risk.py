"""Tests of src/risk.py."""

import numpy as np
import pandas as pd

from src import risk

SIGMA = pd.DataFrame(
    [[0.04, 0.006, 0.0], [0.006, 0.01, 0.002], [0.0, 0.002, 0.0225]],
    index=list("abc"), columns=list("abc"),
)
X = pd.Series([0.5, 0.3, 0.2], index=list("abc"))


def test_euler_risk_contributions_sum_to_volatility():
    """sum_i RC_i = sigma(x)."""
    rc = risk.risk_contributions(X, SIGMA, relative=False)
    assert np.isclose(rc.sum(), risk.portfolio_vol(X, SIGMA))


def test_relative_risk_contributions_sum_to_one():
    assert np.isclose(risk.risk_contributions(X, SIGMA).sum(), 1)


def test_volatility_of_a_single_asset_is_its_own_volatility():
    x = pd.Series([1.0, 0.0, 0.0], index=SIGMA.index)
    assert np.isclose(risk.portfolio_vol(x, SIGMA), 0.2)   # sqrt(0.04)


def test_diversification_ratio_aligns_asset_labels():
    x = pd.Series([0.3, 0.2, 0.5], index=["c", "a", "b"])
    sigma = SIGMA.reindex(index=["a", "b", "c"], columns=["a", "b", "c"])
    expected = float(x.reindex(sigma.index) @ np.sqrt(np.diag(sigma)) / risk.portfolio_vol(x, sigma))
    assert np.isclose(risk.diversification_ratio(x, sigma), expected)


def test_diversification_ratio_is_one_for_a_single_asset():
    x = pd.Series([1.0], index=["a"])
    sigma = SIGMA.loc[["a"], ["a"]]
    assert risk.diversification_ratio(x, sigma) == 1.0


def test_diversification_ratio_is_greater_than_one_for_diversified_assets():
    sigma = pd.DataFrame(np.diag([0.04, 0.01, 0.0225]), index=list("abc"), columns=list("abc"))
    x = pd.Series([0.5, 0.3, 0.2], index=list("abc"))
    expected = 0.16 / np.sqrt(0.0118)
    assert np.isclose(risk.diversification_ratio(x, sigma), expected)
    assert risk.diversification_ratio(x, sigma) > 1.0


def test_diversification_ratio_is_one_for_perfectly_correlated_assets():
    sigma = pd.DataFrame([[0.04, 0.02], [0.02, 0.01]], index=["a", "b"], columns=["a", "b"])
    x = pd.Series([0.6, 0.4], index=["a", "b"])
    assert np.isclose(risk.diversification_ratio(x, sigma), 1.0)


def test_concentration_index_is_zero_for_equal_risk_contributions():
    rc = pd.Series([1 / 3, 1 / 3, 1 / 3], index=list("abc"))
    assert np.isclose(risk.concentration_index(rc), 0.0)


def test_concentration_index_is_one_for_maximum_concentration():
    assert np.isclose(risk.concentration_index(pd.Series([1.0, 0.0, 0.0])), 1.0)


def test_concentration_index_is_intermediate_for_intermediate_concentration():
    rc = pd.Series([0.5, 0.3, 0.2])
    assert np.isclose(risk.concentration_index(rc), 0.07)


def test_concentration_index_handles_single_asset_explicitly():
    assert np.isnan(risk.concentration_index(pd.Series([1.0])))


def test_concentration_index_is_not_defined_with_a_negative_contribution():
    assert np.isnan(risk.concentration_index(pd.Series([1.1, -0.1])))


def test_concentration_index_returns_nan_for_negative_long_only_risk_contribution():
    sigma = pd.DataFrame([[0.04, -0.015], [-0.015, 0.01]], index=["a", "b"], columns=["a", "b"])
    x = pd.Series([0.5, 0.5], index=["a", "b"])
    rc = risk.risk_contributions(x, sigma)
    assert rc.iloc[0] > 0
    assert rc.iloc[1] < 0
    assert np.isnan(risk.concentration_index(rc))


def test_gaussian_var_matches_independent_reference_values():
    # mu=6%, sigma=15%, T=2, alpha=95%; z_95 is hard-coded independently.
    expected = -0.06 * 2 + 1.6448536269514722 * 0.15 * np.sqrt(2)
    assert np.isclose(risk.gaussian_var(0.06, 0.15, 2, 0.95), expected)


def test_gaussian_es_matches_independent_reference_values():
    # phi(z_95) is hard-coded independently from the implementation.
    z_95 = 1.6448536269514722
    phi_z_95 = 0.1031355196892775
    expected = -0.06 * 2 + 0.15 * np.sqrt(2) * phi_z_95 / (1 - 0.95)
    assert np.isclose(risk.gaussian_es(0.06, 0.15, 2, 0.95), expected)


def test_gaussian_measures_match_independent_reference_values():
    assert np.isclose(risk.gaussian_var(0.05, 0.10, 1, 0.95), 0.11448536, atol=1e-8)
    assert np.isclose(risk.gaussian_es(0.05, 0.10, 1, 0.95), 0.15627128, atol=1e-8)
    assert np.isclose(risk.loss_probability(0.05, 0.10, 1), 0.30853754, atol=1e-8)


def test_gaussian_es_is_greater_than_var_for_positive_volatility():
    assert risk.gaussian_es(0.04, 0.12, 1, 0.95) > risk.gaussian_var(0.04, 0.12, 1, 0.95)


def test_loss_probability_matches_independent_reference_values():
    # Phi(-mu*sqrt(T)/sigma) with mu=4%, sigma=12%, T=4.
    expected = 0.2524925375469229
    assert np.isclose(risk.loss_probability(0.04, 0.12, 4), expected)


def test_gaussian_measures_change_with_horizon_and_confidence():
    var_one_year = risk.gaussian_var(0.03, 0.10, 1, 0.90)
    var_four_years = risk.gaussian_var(0.03, 0.10, 4, 0.90)
    assert not np.isclose(var_one_year, var_four_years)
    assert risk.gaussian_var(0.03, 0.10, 1, 0.99) > var_one_year


def test_gaussian_measures_handle_zero_volatility_deterministically():
    assert risk.gaussian_var(0.03, 0.0, 2, 0.95) == -0.06
    assert risk.gaussian_es(0.03, 0.0, 2, 0.95) == -0.06
    assert risk.loss_probability(0.03, 0.0, 2) == 0.0
    assert risk.loss_probability(-0.03, 0.0, 2) == 1.0
    assert risk.loss_probability(0.0, 0.0, 2) == 0.0


def test_max_drawdown():
    r = pd.Series([0.10, -0.20, 0.05])        # wealth 1.10, 0.88, 0.924: a fall of 20% from the peak
    assert np.isclose(risk.max_drawdown(r), -0.20)
    assert risk.max_drawdown(pd.Series([0.01, 0.02])) == 0   # never below its peak


def test_stress_test_aligns_assets_and_includes_both_episode_endpoints():
    returns = pd.DataFrame(
        {"A": [0.10, 0.00, -0.20], "B": [0.00, 0.10, 0.05]},
        index=pd.period_range("2020-01", periods=3, freq="M"),
    )
    x = pd.Series([0.6, 0.4], index=["B", "A"])

    result = risk.stress_test(x, returns, {"first_two_months": ("2020-01", "2020-02")})

    # Portfolio returns are 0.04 and 0.06, so the end month must be included.
    assert np.isclose(result.loc["first_two_months"], 1.04 * 1.06 - 1.0)


def test_stress_test_returns_multiple_episode_results():
    returns = pd.DataFrame(
        {"A": [0.10, 0.00, -0.20], "B": [0.00, 0.10, 0.05]},
        index=pd.period_range("2020-01", periods=3, freq="M"),
    )
    x = pd.Series([0.6, 0.4], index=["B", "A"])
    episodes = {"jan": ("2020-01", "2020-01"), "feb_mar": ("2020-02", "2020-03")}

    result = risk.stress_test(x, returns, episodes)

    expected = pd.Series({"jan": 1.04 - 1.0, "feb_mar": 1.06 * 0.95 - 1.0})
    pd.testing.assert_series_equal(result, expected)


def test_stress_test_includes_cash_and_does_not_normalize_weights():
    returns = pd.DataFrame(
        {"Equity": [0.10, -0.20], "Cash": [0.02, 0.03]},
        index=pd.period_range("2020-01", periods=2, freq="M"),
    )
    x = pd.Series({"Cash": 0.25, "Equity": 0.25})

    result = risk.stress_test(x, returns, {"episode": ("2020-01", "2020-02")})

    # The 50% invested portfolio is kept as supplied, rather than normalized to 100%.
    expected = (1.0 + 0.25 * 0.10 + 0.25 * 0.02) * (1.0 - 0.25 * 0.20 + 0.25 * 0.03) - 1.0
    assert np.isclose(result.loc["episode"], expected)


def test_recovery_months_counts_from_the_start_of_the_episode():
    returns = pd.DataFrame({"A": [-0.10, -0.10, 0.10, 0.10, 0.05, 0.0]}, index=pd.period_range("2020-01", periods=6, freq="M"))
    x = pd.Series({"A": 1.0})
    # wealth 0.90, 0.81, 0.891, 0.980, 1.029: back above 1 in the 5th month
    assert risk.recovery_months(x, returns, "2020-01", "2020-02") == 5
    assert risk.recovery_months(x, returns, "2020-05", "2020-06") == 0      # never below its starting value
    assert risk.recovery_months(x, returns.iloc[:4], "2020-01", "2020-02") is None   # still below at the end of the data


def test_compounded_outcomes_match_a_simulation():
    """Expected value (1 + mu)^T, VaR, ES and probability of loss of the compounded value, against 2 million draws of a
    lognormal law with the same yearly mean and volatility."""
    mu, sigma, T, alpha = 0.07, 0.08, 10, 0.95
    out = risk.compounded_outcomes(mu, sigma, T, alpha)
    v2 = np.log(1 + (sigma / (1 + mu)) ** 2)
    one_year = np.exp(np.random.default_rng(0).normal(np.log(1 + mu) - v2 / 2, np.sqrt(v2), 2_000_000))
    assert np.isclose(one_year.mean(), 1 + mu, atol=1e-3) and np.isclose(one_year.std(), sigma, atol=1e-3)
    value = np.exp(np.random.default_rng(1).normal((np.log(1 + mu) - v2 / 2) * T, np.sqrt(v2 * T), 2_000_000))
    worst = np.quantile(value, 1 - alpha)
    assert np.isclose(out["expected"], (1 + mu) ** T) and np.isclose(value.mean(), out["expected"], rtol=1e-3)
    assert np.isclose(out["worst"], worst, rtol=1e-3) and np.isclose(out["worst_average"], value[value <= worst].mean(), rtol=1e-3)
    assert np.isclose(out["loss_probability"], (value < 1).mean(), atol=1e-3)


def test_compounded_outcomes_stay_close_to_the_gaussian_ones_over_one_year():
    """For a portfolio like ours (7% expected, 7.7% volatility), one year of compounding changes the Gaussian figures of LN6 by less than 1 point."""
    out = risk.compounded_outcomes(0.07, 0.077, 1, 0.95)
    assert abs((1 - out["worst"]) - risk.gaussian_var(0.07, 0.077, 1, 0.95)) < 0.01
    assert abs(out["loss_probability"] - risk.loss_probability(0.07, 0.077, 1)) < 0.01
