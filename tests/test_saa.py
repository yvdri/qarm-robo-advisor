"""Tests of src/saa.py: risk budgeting, currencies, hedging and exclusions."""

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
def test_risk_rises_with_the_profile(results, cur):
    """Fully invested, long only: the riskier the profile, the more equity and the higher the volatility."""
    res = results[cur]
    assert (res["weights"] >= -1e-9).all().all()
    for column in [res["weights"]["Equity"], res["vol"]]:
        assert column["Conservative"] < column["Balanced"] < column["Dynamic"]


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_risk_contributions_match_the_budgets(results, cur):
    """The risk contributions of the classes are the budgets, in every profile (0 for a class that is not held)."""
    rc = results[cur]["risk_classes"][saa.CLASSES]
    for p in saa.PROFILES:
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


def test_us_treasuries_are_hedged_for_chf_and_eur_clients():
    """Hedged return = USD return + client's cash rate - US cash rate: the dollar does not move it."""
    data = saa.load_returns()
    for cur in ["CHF", "EUR"]:
        R, cash = saa.client_returns(data, cur)
        assert np.allclose(R[saa.HEDGED_LINE], data[saa.HEDGED_LINE] + cash - data[saa.CASH["USD"]])
        unhedged = (1 + data[saa.HEDGED_LINE]) * (1 + data[saa.FX[cur]]) - 1
        assert R[saa.HEDGED_LINE].std() < 0.7 * unhedged.std()             # about 6.7% a year against 10%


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
def test_shown_covariance_gives_the_volatility_of_the_classes(results, cur):
    """S_lines = G' Sigma G: the lines shown give the same volatility as the classes."""
    res = results[cur]
    x = res["line_weights"]
    for p in saa.PROFILES:
        assert np.isclose(np.sqrt(x.loc[p] @ res["S_lines"] @ x.loc[p]), res["vol"][p])


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_risk_of_lines_adds_up_to_classes(results, cur):
    res = results[cur]
    in_class = (res["A"] > 0).astype(float)
    assert np.allclose(res["risk_lines"] @ in_class, res["risk_classes"])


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
    assert not set(risk.CRISES) & set(without_crisis_stats["stats"].columns)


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


EXCLUDED = ["US Energy Sector", "Emerging Markets Equity", "Gold", "US High Yield Bonds"]


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_excluded_lines_get_no_weight_and_the_budgets_stay(cur):
    """An excluded line gets 0, its class keeps its share of the risk, and the weights still add up to 1."""
    res = saa.build_saa(cur, exclude=EXCLUDED)
    held = res["held_weights"]
    assert np.allclose(held[EXCLUDED], 0)
    assert np.allclose(held.sum(axis=1), 1)
    assert np.allclose(res["risk_classes"], saa.BUDGETS, atol=1e-6)


def test_the_weight_of_an_excluded_line_stays_in_its_class():
    """Without energy, the US line keeps its share of equity and the other sectors share the weight of energy (S&P 500
    weights); without gold, commodities and real estate carry the same risk in the alternatives."""
    base, res = saa.build_saa("USD"), saa.build_saa("USD", exclude=["US Energy Sector", "Gold"])
    assert np.allclose(base["A"].loc[saa.US_LINE, "Equity"], res["A"].loc[saa.US_LINE, "Equity"])
    assert np.isclose(res["us_weights"]["US Energy Sector"], 0) and np.isclose(res["us_weights"].sum(), 1)
    w = res["A"].loc[["Commodities", "Global Real Estate"], "Alternatives"]
    S = res["S_lines"].loc[w.index, w.index]
    assert np.isclose(w.sum(), 1) and np.allclose(risk.risk_contributions(w.values, S.values), 0.5, atol=1e-6)


def test_some_exclusions_are_refused():
    for exclude in [["US Treasuries 7-10Y"], saa.SECTORS, saa.ALTERNATIVES]:
        with pytest.raises(ValueError):
            saa.build_saa("USD", exclude=exclude)


def test_hedge_all_hedges_every_line_in_dollars_and_nothing_else():
    """For the currency tab: every USD line hedged the same way as the Treasuries; the local bonds do not move."""
    data = saa.load_returns()
    R, cash = saa.client_returns(data, "CHF", hedge_all=True)
    assert np.allclose(R[saa.USD_LINES], data[saa.USD_LINES].add(cash - data[saa.CASH["USD"]], axis=0))
    assert np.allclose(R[saa.LOCAL_BONDS["CHF"]], data[saa.LOCAL_BONDS["CHF"]])
    assert np.allclose(saa.client_returns(data, "USD", hedge_all=True)[0], saa.client_returns(data, "USD")[0])


def test_the_crisis_stats_use_the_crisis_windows_of_risk():
    """The Portfolio page and the stress tests of the Analyses page show the same three crises, over the same months."""
    res = saa.build_saa("EUR")
    for label, (start, end) in risk.CRISES.items():
        assert np.allclose(res["stats"][label], (1 + res["history"].loc[start:end]).prod() - 1)


@pytest.mark.parametrize("cur", saa.CURRENCIES)
def test_portfolio_history_of_the_saa_is_the_history_of_the_portfolio_page(cur):
    res = saa.build_saa(cur)
    R, _ = saa.client_returns(saa.load_returns(), cur)
    for profile in saa.PROFILES:
        x = res["held_weights"].loc[profile, R.columns]
        assert np.allclose(saa.portfolio_history(x, R, saa.load_sector_weights()), res["history"][profile])


def test_portfolio_history_keeps_the_tilt_of_a_sector_view():
    """Twice its S&P 500 weight in Information Technology today: twice its weight of the time in every month."""
    res = saa.build_saa("USD")
    R, _ = saa.client_returns(saa.load_returns(), "USD")
    sector_weights = saa.load_sector_weights()
    x = res["held_weights"].loc["Balanced", R.columns].copy()
    it, others = "US Information Technology Sector", [s for s in saa.SECTORS if s != "US Information Technology Sector"]
    us = x[saa.SECTORS].sum()
    x[it] *= 2
    x[others] *= (us - x[it]) / x[others].sum()                                  # same total in the sectors
    history = saa.portfolio_history(x, R, sector_weights)
    month_id = pd.Period("2005-01", "M")
    past = sector_weights.shift(1).loc[month_id]
    tilt = past * (x[saa.SECTORS] / sector_weights.iloc[-1])
    w = us * tilt / tilt.sum()
    month = R.loc[month_id]
    assert np.isclose(history.loc[month_id], month[saa.SECTORS] @ w + month[x.index.drop(saa.SECTORS)] @ x.drop(saa.SECTORS))
