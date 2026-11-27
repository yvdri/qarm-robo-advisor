"""Tests for src/saa.py: the SAA must give back the target portfolios, in every currency."""

import numpy as np
import pandas as pd
import pytest

from src import risk, saa


@pytest.fixture(scope="module")
def results():
    data = saa.load_returns()
    return {cur: saa.build_saa(cur, data) for cur in saa.CURRENCIES}


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_weights_sum_to_one(results, cur):
    assert np.allclose(results[cur]["weights"].sum(axis=1), 1)
    assert np.allclose(results[cur]["line_weights"].sum(axis=1), 1)


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_volatility_reaches_the_target(results, cur):
    """Cash is added until the volatility equals the target of the profile. Without leverage: if the target is out of
    reach (Dynamic EUR, 11.8% fully invested), the cash is 0 and the volatility stays below the target."""
    res = results[cur]
    x = res["line_weights"].drop(columns="Cash")
    for p in saa.PROFILES:
        vol = np.sqrt(x.loc[p] @ res["S_lines"] @ x.loc[p])
        if res["weights"].loc[p, "Cash"] > 1e-9:
            assert np.isclose(vol, saa.TARGET_VOL[p])
        else:
            assert vol <= saa.TARGET_VOL[p] + 1e-9
    assert (res["weights"] >= -1e-9).all().all()


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_cash_falls_with_the_profile(results, cur):
    """The riskier the profile, the less cash."""
    cash = results[cur]["weights"]["Cash"]
    assert cash["Conservative"] > cash["Balanced"] > cash["Dynamic"]


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_risk_contributions_match_the_budgets(results, cur):
    """Without weights set by hand, the risk contributions of the classes are the budgets (cash has no risk)."""
    rc = results[cur]["risk_classes"][saa.CLASSES]
    for p in ["Conservative", "Balanced"]:
        assert np.allclose(rc.loc[p], saa.BUDGETS.loc[p], atol=1e-6)


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_alternatives_have_equal_risk_contributions(results, cur):
    """ERC inside the alternatives: gold, commodities and real estate carry the same risk in the class."""
    res = results[cur]
    w = res["A"].loc[saa.ALTERNATIVES, "Alternatives"]
    rc = risk.risk_contributions(w.values, res["S_lines"].loc[saa.ALTERNATIVES, saa.ALTERNATIVES].values)
    assert np.allclose(rc, 1 / 3, atol=1e-6)


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_risk_contributions_sum_to_one(results, cur):
    assert np.allclose(results[cur]["risk_classes"].sum(axis=1), 1)
    assert np.allclose(results[cur]["risk_lines"].sum(axis=1), 1)


def test_risk_budgeting_matches_budgets():
    """Without bounds, RC_i = b_i; b_i = 1/n gives the ERC portfolio (LN5)."""
    S = pd.DataFrame([[0.04, 0.006, 0.0], [0.006, 0.01, 0.002], [0.0, 0.002, 0.0225]])
    for b in [np.ones(3) / 3, np.array([0.5, 0.3, 0.2])]:
        x = saa.risk_budgeting(S, b)
        assert np.allclose(risk.risk_contributions(x, S.values), b, atol=1e-6)


def test_usd_client_has_no_local_bonds(results):
    assert "Swiss Gov Bonds 7-10Y" not in results["USD"]["line_weights"].columns
    assert "Swiss Gov Bonds 7-10Y" in results["CHF"]["line_weights"].columns


def test_usd_client_returns_are_unchanged():
    """A client in USD gets the USD returns of the lines unchanged (no conversion)."""
    data = saa.load_returns()
    R, _ = saa.client_returns(data, "USD")
    assert np.allclose(R.values, data[saa.USD_LINES].values)


def test_currency_conversion_formula():
    """r_client = (1 + r_USD)(1 + fx) - 1, with fx the change in the price of 1 USD in the client's currency."""
    data = saa.load_returns()
    R, _ = saa.client_returns(data, "CHF")
    expected = (1 + data["Gold"]) * (1 + data[saa.FX["CHF"]]) - 1
    assert np.allclose(R["Gold"], expected)


def test_ledoit_wolf_covariance_is_symmetric_positive_definite():
    R, _ = saa.client_returns(saa.load_returns(), "CHF")
    S = saa.ledoit_wolf(R)
    assert np.allclose(S, S.T)
    assert np.linalg.eigvalsh(S.values).min() > 0


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_us_line_is_shown_once(results, cur):
    """The 11 sectors are held but shown as one line "US Large Cap Equity", everywhere the pages and Black-Litterman read."""
    res = results[cur]
    for lines in [res["line_weights"].columns, res["risk_lines"].columns, res["S_lines"].columns, res["A"].index, res["returns"].columns]:
        assert saa.US_LINE in lines
        assert not set(saa.SECTORS) & set(lines)
    assert np.isclose(res["us_weights"].sum(), 1)


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_shown_covariance_gives_the_target_vol(results, cur):
    """S_lines = G' Sigma G: the lines shown give the same volatility as the classes."""
    res = results[cur]
    x = res["line_weights"].drop(columns="Cash")
    cov_classes = res["A_held"].T @ res["S_held"] @ res["A_held"]
    for p in saa.PROFILES:
        w = res["weights"].loc[p, saa.CLASSES]
        assert np.isclose(np.sqrt(x.loc[p] @ res["S_lines"] @ x.loc[p]), np.sqrt(w @ cov_classes @ w))


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_risk_of_lines_adds_up_to_classes(results, cur):
    res = results[cur]
    in_class = (res["A"] > 0).astype(float)
    assert np.allclose(res["risk_lines"].drop(columns="Cash") @ in_class, res["risk_classes"][saa.CLASSES])


def test_history_of_us_line_follows_sp500():
    """With each month's sector weights, the US line replicates the S&P 500 TR (no hindsight)."""
    data = saa.load_returns()
    R = saa.history_returns(data[saa.SECTORS], saa.load_sector_weights())
    gap = R[saa.US_LINE] - data[saa.US_LINE]
    assert gap.std() * np.sqrt(12) < 0.001   # tracking error below 0.1% a year


def test_crisis_stats_flag_preserves_default_results_and_weights():
    data = saa.load_returns()
    default = saa.build_saa("USD", data=data)
    explicit_default = saa.build_saa("USD", data=data, include_crisis_stats=True)
    without_crisis_stats = saa.build_saa("USD", data=data, include_crisis_stats=False)

    for key in default:
        if isinstance(default[key], pd.DataFrame):
            pd.testing.assert_frame_equal(default[key], explicit_default[key])
        elif isinstance(default[key], pd.Series):
            pd.testing.assert_series_equal(default[key], explicit_default[key])
        else:
            assert default[key] == explicit_default[key]

    pd.testing.assert_frame_equal(default["weights"], without_crisis_stats["weights"])
    pd.testing.assert_frame_equal(default["line_weights"], without_crisis_stats["line_weights"])
    assert list(without_crisis_stats["stats"].columns) == [
        "annualised return",
        "realised vol",
        "max drawdown",
    ]
    assert not {"2008", "March 2020", "2022"} & set(without_crisis_stats["stats"].columns)


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_the_lines_held_add_up_to_the_lines_shown(cur):
    """The weights and the covariance of the lines held (sectors apart) give back the ones shown (one US line)."""
    res = saa.build_saa(cur)
    held = res["held_weights"]
    shown = saa.by_line(held)
    assert np.allclose(shown, res["line_weights"][shown.columns])
    x = held.loc["Balanced", res["S_held"].columns].values
    y = res["line_weights"].loc["Balanced", res["S_lines"].columns].values
    assert np.isclose(x @ res["S_held"].values @ x, y @ res["S_lines"].values @ y)
