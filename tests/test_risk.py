"""Invariant tests for src/risk.py (docs/METHODOLOGY.md, "Tests de cohérence")."""

import numpy as np
import pandas as pd
import pytest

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


def test_diversification_ratio_rejects_empty_and_zero_volatility_inputs():
    with pytest.raises(ValueError, match="must not be empty"):
        risk.diversification_ratio(pd.Series(dtype=float), pd.DataFrame())
    zero_sigma = pd.DataFrame([[0.0]], index=["a"], columns=["a"])
    with pytest.raises(ValueError, match="strictly positive"):
        risk.diversification_ratio(pd.Series([1.0], index=["a"]), zero_sigma)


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


def test_concentration_index_rejects_invalid_probability_distributions():
    with pytest.raises(ValueError, match="sum to 1"):
        risk.concentration_index(pd.Series([0.6, 0.3]))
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


@pytest.mark.parametrize(
    "function, args",
    [
        (risk.gaussian_var, (0.03, 0.10, 1, 0.95)),
        (risk.gaussian_es, (0.03, 0.10, 1, 0.95)),
        (risk.loss_probability, (0.03, 0.10, 1)),
    ],
)
def test_gaussian_measures_validate_inputs(function, args):
    for position, bad_value in [(0, np.nan), (1, -0.01), (2, 0.0)]:
        invalid = list(args)
        invalid[position] = bad_value
        with pytest.raises(ValueError):
            function(*invalid)
    if len(args) == 4:
        for alpha in (0.0, 1.0, np.nan):
            invalid = list(args)
            invalid[3] = alpha
            with pytest.raises(ValueError):
                function(*invalid)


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


def test_stress_test_rejects_missing_interior_months():
    returns = pd.DataFrame(
        {"A": [0.10, -0.20]},
        index=pd.PeriodIndex(["2020-01", "2020-03"], freq="M"),
    )
    with pytest.raises(ValueError, match="incomplete historical coverage"):
        risk.stress_test(pd.Series({"A": 1.0}), returns, {"episode": ("2020-01", "2020-03")})


def test_stress_test_rejects_missing_boundary_months():
    returns = pd.DataFrame(
        {"A": [0.10]},
        index=pd.PeriodIndex(["2020-02"], freq="M"),
    )
    with pytest.raises(ValueError, match="incomplete historical coverage"):
        risk.stress_test(pd.Series({"A": 1.0}), returns, {"episode": ("2020-01", "2020-02")})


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


@pytest.mark.parametrize(
    "weights, returns, episodes, match",
    [
        (pd.Series(dtype=float), pd.DataFrame(), {"e": ("2020-01", "2020-01")}, "weights"),
        (pd.Series({"A": 1.0}), pd.DataFrame(index=pd.period_range("2020-01", periods=1, freq="M")), {"e": ("2020-01", "2020-01")}, "returns"),
        (pd.Series({"A": 1.0}), pd.DataFrame({"B": [0.1]}, index=pd.period_range("2020-01", periods=1, freq="M")), {"e": ("2020-01", "2020-01")}, "missing portfolio assets"),
        (pd.Series({"A": 1.0}), pd.DataFrame({"A": [np.nan]}, index=pd.period_range("2020-01", periods=1, freq="M")), {"e": ("2020-01", "2020-01")}, "missing or non-finite"),
        (pd.Series({"A": 1.0}), pd.DataFrame({"A": [0.1]}, index=pd.period_range("2020-01", periods=1, freq="M")), {"e": ("2020-02", "2020-01")}, "starts after"),
        (pd.Series({"A": 1.0}), pd.DataFrame({"A": [0.1]}, index=pd.period_range("2020-01", periods=1, freq="M")), {"e": ("2020-02", "2020-02")}, "incomplete historical coverage"),
        (pd.Series({"A": 1.0}), pd.DataFrame({"A": [0.1]}, index=pd.period_range("2020-01", periods=1, freq="M")), {"e": (None, "2020-01")}, "invalid dates"),
    ],
)
def test_stress_test_validates_inputs(weights, returns, episodes, match):
    with pytest.raises(ValueError, match=match):
        risk.stress_test(weights, returns, episodes)


def test_stress_test_rejects_empty_episodes_and_invalid_date_shape():
    returns = pd.DataFrame({"A": [0.1]}, index=pd.period_range("2020-01", periods=1, freq="M"))
    x = pd.Series({"A": 1.0})
    with pytest.raises(ValueError, match="episodes"):
        risk.stress_test(x, returns, {})
    with pytest.raises(ValueError, match="start and end"):
        risk.stress_test(x, returns, {"bad": ("2020-01",)})
