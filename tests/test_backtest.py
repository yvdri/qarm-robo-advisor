"""Invariant tests for src/backtest.py (docs/METHODOLOGY.md, "Tests de cohérence")."""

import numpy as np
import pandas as pd
import pytest

from src import backtest, saa


def monthly_index(start="2020-01", periods=12):
    return pd.date_range(start, periods=periods, freq="ME")


def test_rebalance_dates_monthly_and_quarterly_schedules_are_anchored_to_first_date():
    index = monthly_index(periods=7)

    pd.testing.assert_index_equal(backtest.rebalance_dates(index, 1), index)
    pd.testing.assert_index_equal(backtest.rebalance_dates(index, 3), index[[0, 3, 6]])


@pytest.mark.parametrize("frequency", [0, -1, 1.5, True])
def test_rebalance_dates_rejects_invalid_frequency(frequency):
    with pytest.raises(ValueError, match="positive integer"):
        backtest.rebalance_dates(monthly_index(), frequency)


@pytest.mark.parametrize(
    "index, match",
    [
        (pd.DatetimeIndex([]), "non-empty"),
        (pd.DatetimeIndex(["2020-02-29", "2020-01-31"]), "chronological"),
        (pd.DatetimeIndex(["2020-01-31", "2020-01-31"]), "unique"),
        (pd.DatetimeIndex(["2020-01-31", "2020-03-31"]), "consecutive"),
        (pd.Index(["2020-01", "2020-02"]), "DatetimeIndex"),
    ],
)
def test_rebalance_dates_rejects_invalid_monthly_indices(index, match):
    with pytest.raises(ValueError, match=match):
        backtest.rebalance_dates(index)


def test_drift_weights_aligns_labels_and_uses_asset_returns():
    x = pd.Series([0.6, 0.4], index=["Equity", "Bond"])
    period_returns = pd.Series([-0.20, 0.10], index=["Bond", "Equity"])

    result = backtest.drift_weights(x, period_returns)

    expected = pd.Series(
        [0.6 * 1.10 / 0.98, 0.4 * 0.80 / 0.98],
        index=x.index,
    )
    pd.testing.assert_series_equal(result, expected)
    assert np.isclose(result.sum(), 1.0)


def test_drift_weights_includes_remunerated_cash_explicitly():
    x = pd.Series([0.5, 0.5], index=["Cash", "Equity"])
    period_returns = pd.Series([0.02, 0.10], index=["Cash", "Equity"])

    result = backtest.drift_weights(x, period_returns)

    expected = pd.Series(
        [0.5 * 1.02 / 1.06, 0.5 * 1.10 / 1.06],
        index=x.index,
    )
    pd.testing.assert_series_equal(result, expected)
    assert np.isclose(result.sum(), 1.0)


def test_turnover_is_zero_for_identical_portfolios():
    x = pd.Series([0.5, 0.5], index=["A", "B"])
    assert backtest.turnover(x, x.copy()) == 0.0


def test_turnover_aligns_labels_and_matches_ln3_example():
    x_new = pd.Series([0.8, 0.2], index=["A", "B"])
    x_drifted = pd.Series([0.5, 0.5], index=["B", "A"])

    assert np.isclose(backtest.turnover(x_new, x_drifted), 0.6)


@pytest.mark.parametrize(
    "function, args, match",
    [
        (
            backtest.drift_weights,
            (pd.Series({"A": 0.8}), pd.Series({"A": 0.1})),
            "fully invested",
        ),
        (
            backtest.drift_weights,
            (pd.Series({"A": 1.0}), pd.Series({"B": 0.1})),
            "matching labels",
        ),
        (
            backtest.drift_weights,
            (pd.Series({"A": 1.0}), pd.Series({"A": -1.0})),
            "positive",
        ),
        (
            backtest.drift_weights,
            (pd.Series({"A": np.nan}), pd.Series({"A": 0.1})),
            "finite",
        ),
        (
            backtest.turnover,
            (pd.Series({"A": 1.0}), pd.Series({"B": 1.0})),
            "matching labels",
        ),
        (
            backtest.turnover,
            (pd.Series({"A": np.nan}), pd.Series({"A": 1.0})),
            "finite",
        ),
    ],
)
def test_weight_functions_reject_invalid_inputs(function, args, match):
    with pytest.raises(ValueError, match=match):
        function(*args)


def test_performance_metrics_use_project_annualization_and_cash_adjusted_sharpe():
    portfolio_returns = pd.Series(
        [0.10, -0.05, 0.02],
        index=pd.period_range("2020-01", periods=3, freq="M"),
    )
    cash_returns = pd.Series(
        [0.01, 0.01, 0.01],
        index=pd.period_range("2020-01", periods=3, freq="M"),
    )

    result = backtest.performance_metrics(portfolio_returns, cash_returns)
    annualised_volatility = portfolio_returns.std() * np.sqrt(12)

    assert np.isclose(result["annualised return"], 12 * portfolio_returns.mean())
    assert np.isclose(result["realised vol"], annualised_volatility)
    assert np.isclose(
        result["Sharpe"],
        12 * (portfolio_returns - cash_returns).mean() / annualised_volatility,
    )
    assert np.isclose(result["max drawdown"], -0.05)
    assert len(result) == 4


def test_performance_metrics_align_cash_labels():
    portfolio_returns = pd.Series([0.04, -0.02, 0.03], index=["m1", "m2", "m3"])
    cash_returns = pd.Series([0.01, 0.01, 0.01], index=["m3", "m1", "m2"])

    result = backtest.performance_metrics(portfolio_returns, cash_returns)

    expected_sharpe = 12 * (portfolio_returns - 0.01).mean() / (portfolio_returns.std() * np.sqrt(12))
    assert np.isclose(result["Sharpe"], expected_sharpe)


def test_ex_post_tracking_error_aligns_reference_labels():
    portfolio_returns = pd.Series([0.10, -0.02, 0.03], index=["m1", "m2", "m3"])
    reference_returns = pd.Series([0.01, 0.04, -0.01], index=["m3", "m1", "m2"])
    active_returns = pd.Series([0.06, -0.01, 0.02], index=portfolio_returns.index)

    expected = active_returns.std() * np.sqrt(12)
    assert np.isclose(
        backtest.ex_post_tracking_error(portfolio_returns, reference_returns),
        expected,
    )


@pytest.mark.parametrize("function", [backtest.performance_metrics, backtest.ex_post_tracking_error])
def test_return_metrics_reject_mismatched_or_non_finite_inputs(function):
    first = pd.Series([0.01, 0.02], index=["m1", "m2"])
    mismatched = pd.Series([0.01, 0.02], index=["m1", "m3"])
    non_finite = pd.Series([0.01, np.nan], index=["m1", "m2"])

    with pytest.raises(ValueError, match="matching labels"):
        function(first, mismatched)
    with pytest.raises(ValueError, match="finite"):
        function(first, non_finite)


def test_performance_metrics_reject_zero_or_uncalculable_volatility():
    constant = pd.Series([0.01, 0.01], index=["m1", "m2"])

    with pytest.raises(ValueError, match="strictly positive"):
        backtest.performance_metrics(constant, constant.copy())

    with pytest.raises(ValueError, match="at least two"):
        backtest.ex_post_tracking_error(
            pd.Series([0.01], index=["m1"]),
            pd.Series([0.00], index=["m1"]),
        )


def test_run_backtest_uses_only_strictly_prior_observations():
    index = pd.period_range("2015-01", periods=66, freq="M")
    returns = pd.DataFrame({"Equity": np.arange(66, dtype=float) / 1000}, index=index)
    cash_returns = pd.Series(0.01, index=index)
    calls = []

    def strategy(estimation_returns, estimation_cash):
        calls.append((estimation_returns.index.copy(), estimation_cash.index.copy()))
        return pd.Series({"Equity": 0.6})

    result = backtest.run_backtest(
        returns,
        cash_returns,
        strategy,
        window_months=60,
        rebalance_every_months=3,
        cost_rate=0.0,
    )

    assert result.index.equals(index[60:])
    assert len(calls) == 2
    for call_number, (estimation_index, cash_index) in enumerate(calls):
        assert estimation_index.equals(cash_index)
        assert estimation_index[-1] < result.index[call_number * 3]
    assert calls[0][0][-1] == index[59]
    assert calls[0][0][0] == index[0]
    assert calls[1][0][-1] == index[62]


def test_run_backtest_handles_period_index_cash_and_transaction_costs():
    index = pd.period_range("2020-01", periods=64, freq="M")
    returns = pd.DataFrame(
        {"Equity": np.full(64, 0.02), "Bond": np.full(64, 0.01)},
        index=index,
    )
    cash_returns = pd.Series(0.005, index=index)

    def strategy(estimation_returns, estimation_cash):
        return pd.Series({"Equity": 0.6, "Bond": 0.3})

    result = backtest.run_backtest(
        returns,
        cash_returns,
        strategy,
        window_months=60,
        rebalance_every_months=3,
        cost_rate=0.1,
    )

    assert result.index.equals(index[60:])
    assert list(result.columns) == ["net_return", "turnover", "Equity", "Bond", "Cash"]
    assert np.isclose(result.iloc[0]["turnover"], 0.0)
    assert np.isclose(result.iloc[0]["net_return"], 0.6 * 0.02 + 0.3 * 0.01 + 0.1 * 0.005)
    assert np.allclose(result[["Equity", "Bond", "Cash"]].sum(axis=1), 1.0)
    assert result.iloc[3]["turnover"] > 0.0


def test_run_backtest_applies_turnover_cost_once_after_rebalance():
    index = pd.period_range("2020-01", periods=65, freq="M")
    returns = pd.DataFrame({"Equity": 0.0}, index=index)
    cash_returns = pd.Series(0.0, index=index)
    calls = 0

    def strategy(estimation_returns, estimation_cash):
        nonlocal calls
        calls += 1
        return pd.Series({"Equity": 0.5 if calls == 1 else 0.8})

    result = backtest.run_backtest(
        returns,
        cash_returns,
        strategy,
        window_months=60,
        rebalance_every_months=3,
        cost_rate=0.1,
    )

    assert np.isclose(result.iloc[0]["turnover"], 0.0)
    assert np.isclose(result.iloc[3]["turnover"], 0.3)
    assert np.isclose(result.iloc[3]["net_return"], -0.03)
    assert np.isclose(result.iloc[4]["turnover"], 0.0)


def test_run_backtest_rejects_incompatible_inputs():
    index = pd.period_range("2020-01", periods=61, freq="M")
    returns = pd.DataFrame({"Equity": 0.01}, index=index)

    def strategy(estimation_returns, estimation_cash):
        return pd.Series({"Equity": 1.0})

    with pytest.raises(ValueError, match="matching dates"):
        backtest.run_backtest(
            returns,
            pd.Series(0.0, index=index[:-1]),
            strategy,
            cost_rate=0.0,
        )
    with pytest.raises(ValueError, match="after the estimation window"):
        backtest.run_backtest(
            returns.iloc[:60],
            pd.Series(0.0, index=index[:60]),
            strategy,
            cost_rate=0.0,
        )


def _saa_backtest_fixture(periods=63):
    index = pd.period_range("2015-01", periods=periods, freq="M")
    raw_columns = saa.USD_LINES + [saa.CASH["USD"]]
    raw_data = pd.DataFrame(0.001, index=index, columns=raw_columns)
    sector_weights = pd.DataFrame(
        1.0 / len(saa.SECTORS),
        index=index,
        columns=saa.SECTORS,
    )
    held_returns, cash_returns = saa.client_returns(raw_data, "USD")
    return raw_data, sector_weights, held_returns, cash_returns


def test_make_saa_strategy_uses_only_prior_raw_data_and_sector_weights(monkeypatch):
    raw_data, sector_weights, held_returns, cash_returns = _saa_backtest_fixture()
    estimation_index = raw_data.index[1:61]
    estimation_returns = held_returns.loc[estimation_index]
    estimation_cash = cash_returns.loc[estimation_index]
    seen = {}

    held_labels = list(estimation_returns.columns)
    fake_held_weights = pd.DataFrame(
        0.9 / len(held_labels),
        index=saa.PROFILES,
        columns=held_labels,
    )
    fake_line_weights = fake_held_weights.copy()
    fake_line_weights.insert(0, "Cash", 0.1)

    def fake_build_saa(currency, data, sector_weights, include_crisis_stats):
        seen["currency"] = currency
        seen["data"] = data.copy()
        seen["sector_weights"] = sector_weights.copy()
        seen["include_crisis_stats"] = include_crisis_stats
        return {
            "line_weights": fake_line_weights.copy(),
            "held_weights": fake_held_weights.copy(),
        }

    monkeypatch.setattr(backtest.saa, "build_saa", fake_build_saa)
    strategy = backtest.make_saa_strategy(raw_data, sector_weights, "USD", "Balanced")
    result = strategy(estimation_returns, estimation_cash)

    assert seen["currency"] == "USD"
    assert seen["data"].index.equals(estimation_index)
    assert seen["sector_weights"].index[-1] == estimation_index[-1]
    assert seen["sector_weights"].index[0] == estimation_index[0] - 1
    assert seen["sector_weights"].index[-1] < raw_data.index[-1]
    assert seen["include_crisis_stats"] is False
    assert result.index.equals(estimation_returns.columns)
    assert np.isclose(result.sum() + 0.1, 0.9 + 0.1)


def test_make_saa_strategy_rejects_wrong_currency_or_labels():
    raw_data, sector_weights, held_returns, cash_returns = _saa_backtest_fixture()
    estimation_index = raw_data.index[1:61]
    estimation_returns = held_returns.loc[estimation_index]
    estimation_cash = cash_returns.loc[estimation_index]
    strategy = backtest.make_saa_strategy(raw_data, sector_weights, "USD", "Balanced")

    with pytest.raises(ValueError, match="labels"):
        strategy(estimation_returns.assign(**{"US Large Cap Equity": 0.002}), estimation_cash)

    with pytest.raises(ValueError, match="labels"):
        strategy(
            estimation_returns.rename(columns={estimation_returns.columns[0]: "Unknown"}),
            estimation_cash,
        )


def test_make_saa_strategy_requires_the_prior_sector_weight_month():
    raw_data, sector_weights, held_returns, cash_returns = _saa_backtest_fixture()
    estimation_index = raw_data.index[1:61]
    strategy = backtest.make_saa_strategy(
        raw_data,
        sector_weights.loc[estimation_index],
        "USD",
        "Balanced",
    )

    with pytest.raises(ValueError, match="month before"):
        strategy(held_returns.loc[estimation_index], cash_returns.loc[estimation_index])


def test_real_saa_backtest_uses_project_data_without_lookahead():
    raw_data = saa.load_returns()
    sector_weights = saa.load_sector_weights()
    held_returns, cash_returns = saa.client_returns(raw_data, "USD")
    strategy = backtest.make_saa_strategy(raw_data, sector_weights, "USD", "Balanced")

    result = backtest.run_backtest(
        held_returns,
        cash_returns,
        strategy,
        window_months=60,
        rebalance_every_months=3,
        cost_rate=0.0,
    )

    assert len(result) == len(held_returns) - 60
    assert result.index.equals(held_returns.index[60:])
    assert result.columns.tolist() == [
        "net_return",
        "turnover",
        *held_returns.columns,
        "Cash",
    ]
    assert np.isfinite(result.to_numpy(dtype=float)).all()
    assert np.allclose(result[[*held_returns.columns, "Cash"]].sum(axis=1), 1.0)


def test_make_saa_bl_momentum_strategy_uses_only_existing_momentum_view(monkeypatch):
    raw_data, sector_weights, held_returns, cash_returns = _saa_backtest_fixture()
    estimation_index = raw_data.index[1:61]
    estimation_returns = held_returns.loc[estimation_index]
    estimation_cash = cash_returns.loc[estimation_index]
    calls = {}

    held_labels = list(estimation_returns.columns)
    fake_held_weights = pd.DataFrame(
        0.9 / len(held_labels),
        index=saa.PROFILES,
        columns=held_labels,
    )
    fake_line_weights = fake_held_weights.copy()
    fake_line_weights.insert(0, "Cash", 0.1)
    fake_saa_result = {
        "line_weights": fake_line_weights,
        "held_weights": fake_held_weights,
        "returns": estimation_returns,
    }

    def fake_build_saa(currency, data, sector_weights, include_crisis_stats):
        return fake_saa_result

    def fake_view_baskets(saa_result):
        calls["saa_result"] = saa_result
        return "baskets"

    def fake_views_from_specs(specs, baskets, momentum_confidence, R):
        calls["specs"] = specs
        calls["baskets"] = baskets
        calls["confidence"] = momentum_confidence
        calls["returns"] = R
        return [type("View", (), {"label": "Momentum: test"})()]

    def fake_build_taa(saa_result, profile, views):
        calls["profile"] = profile
        calls["views"] = views
        return {
            "weights_held": pd.DataFrame(
                {"With views": 0.9 / len(held_labels)},
                index=held_labels,
            ),
            "cash": pd.Series({"With views": 0.1}),
        }

    monkeypatch.setattr(backtest.saa, "build_saa", fake_build_saa)
    monkeypatch.setattr(backtest.bl, "view_baskets", fake_view_baskets)
    monkeypatch.setattr(backtest.bl, "views_from_specs", fake_views_from_specs)
    monkeypatch.setattr(backtest.bl, "build_taa", fake_build_taa)

    strategy = backtest.make_saa_bl_momentum_strategy(
        raw_data,
        sector_weights,
        "USD",
        "Balanced",
    )
    result = strategy(estimation_returns, estimation_cash)

    assert calls["specs"] == []
    assert calls["baskets"] == "baskets"
    assert calls["confidence"] == backtest.bl.MOMENTUM_CONFIDENCE
    assert calls["returns"].equals(estimation_returns)
    assert calls["profile"] == "Balanced"
    assert len(calls["views"]) == 1
    assert result.index.equals(estimation_returns.columns)
    assert np.isclose(result.sum() + 0.1, 1.0)


def test_real_saa_and_bl_momentum_backtests_share_period_and_parameters():
    raw_data = saa.load_returns()
    sector_weights = saa.load_sector_weights()
    held_returns, cash_returns = saa.client_returns(raw_data, "USD")

    saa_result = backtest.run_backtest(
        held_returns,
        cash_returns,
        backtest.make_saa_strategy(raw_data, sector_weights, "USD", "Balanced"),
        window_months=60,
        rebalance_every_months=3,
        cost_rate=0.0,
    )
    bl_result = backtest.run_backtest(
        held_returns,
        cash_returns,
        backtest.make_saa_bl_momentum_strategy(
            raw_data,
            sector_weights,
            "USD",
            "Balanced",
        ),
        window_months=60,
        rebalance_every_months=3,
        cost_rate=0.0,
    )

    assert saa_result.index.equals(bl_result.index)
    assert saa_result.index.equals(held_returns.index[60:])
    assert np.isfinite(saa_result.to_numpy(dtype=float)).all()
    assert np.isfinite(bl_result.to_numpy(dtype=float)).all()
    assert np.allclose(
        saa_result[[*held_returns.columns, "Cash"]].sum(axis=1),
        1.0,
    )
    assert np.allclose(
        bl_result[[*held_returns.columns, "Cash"]].sum(axis=1),
        1.0,
    )

    for result in (saa_result, bl_result):
        first_date = result.index[0]
        expected_return = (
            result.loc[first_date, held_returns.columns].to_numpy(dtype=float)
            @ held_returns.loc[first_date].to_numpy(dtype=float)
            + result.loc[first_date, "Cash"] * cash_returns.loc[first_date]
        )
        assert np.isclose(result.loc[first_date, "net_return"], expected_return)


def test_saa_and_bl_use_detailed_held_asset_labels_without_us_double_counting():
    raw_data = saa.load_returns()
    sector_weights = saa.load_sector_weights()
    held_returns, cash_returns = saa.client_returns(raw_data, "USD")

    assert set(saa.SECTORS).issubset(held_returns.columns)
    assert saa.US_LINE not in held_returns.columns

    estimation_returns = held_returns.iloc[1:61]
    estimation_cash = cash_returns.iloc[1:61]
    saa_weights = backtest.make_saa_strategy(
        raw_data,
        sector_weights,
        "USD",
        "Balanced",
    )(estimation_returns, estimation_cash)
    bl_weights = backtest.make_saa_bl_momentum_strategy(
        raw_data,
        sector_weights,
        "USD",
        "Balanced",
    )(estimation_returns, estimation_cash)

    for weights in (saa_weights, bl_weights):
        assert weights.index.equals(held_returns.columns)
        assert set(saa.SECTORS).issubset(weights.index)
        assert saa.US_LINE not in weights.index


def test_run_backtest_rejects_sector_and_us_line_double_counting():
    index = pd.period_range("2020-01", periods=61, freq="M")
    returns = pd.DataFrame(
        {
            saa.US_LINE: 0.01,
            saa.SECTORS[0]: 0.01,
            saa.SECTORS[1]: 0.01,
        },
        index=index,
    )

    with pytest.raises(ValueError, match="both US Large Cap Equity and its sectors"):
        backtest.run_backtest(
            returns,
            pd.Series(0.0, index=index),
            lambda estimation_returns, estimation_cash: pd.Series(
                1.0 / len(estimation_returns.columns),
                index=estimation_returns.columns,
            ),
            cost_rate=0.0,
        )


def test_run_backtest_drifts_held_sector_weights_between_rebalances():
    index = pd.period_range("2020-01", periods=64, freq="M")
    returns = pd.DataFrame(
        {
            saa.SECTORS[0]: 0.10,
            saa.SECTORS[1]: 0.00,
        },
        index=index,
    )
    cash_returns = pd.Series(0.0, index=index)

    def strategy(estimation_returns, estimation_cash):
        return pd.Series(0.5, index=estimation_returns.columns)

    result = backtest.run_backtest(
        returns,
        cash_returns,
        strategy,
        window_months=60,
        rebalance_every_months=3,
        cost_rate=0.0,
    )

    assert np.isclose(result.iloc[0][saa.SECTORS[0]], 0.5)
    assert np.isclose(result.iloc[1][saa.SECTORS[0]], 0.5 * 1.10 / 1.05)
    assert np.isclose(result.iloc[1][saa.SECTORS[1]], 0.5 / 1.05)
    assert np.allclose(
        result.iloc[1][[saa.SECTORS[0], saa.SECTORS[1], "Cash"]].sum(),
        1.0,
    )


def test_run_backtest_charges_turnover_on_held_sector_labels():
    index = pd.period_range("2020-01", periods=64, freq="M")
    returns = pd.DataFrame(
        {
            saa.SECTORS[0]: 0.0,
            saa.SECTORS[1]: 0.0,
        },
        index=index,
    )
    cash_returns = pd.Series(0.0, index=index)
    calls = 0

    def strategy(estimation_returns, estimation_cash):
        nonlocal calls
        calls += 1
        first_weight = 0.5 if calls == 1 else 0.8
        return pd.Series(
            [first_weight, 1.0 - first_weight],
            index=estimation_returns.columns,
        )

    result = backtest.run_backtest(
        returns,
        cash_returns,
        strategy,
        window_months=60,
        rebalance_every_months=3,
        cost_rate=1.0,
    )

    assert np.isclose(
        result.iloc[3]["turnover"],
        abs(0.8 - 0.5) + abs(0.2 - 0.5),
    )


def test_saa_and_bl_handle_all_client_currencies_with_cash():
    raw_data = saa.load_returns()
    sector_weights = saa.load_sector_weights()

    for currency in saa.CURRENCIES:
        held_returns, cash_returns = saa.client_returns(raw_data, currency)
        estimation_returns = held_returns.iloc[1:61]
        estimation_cash = cash_returns.iloc[1:61]

        for factory in (
            backtest.make_saa_strategy,
            backtest.make_saa_bl_momentum_strategy,
        ):
            weights = factory(
                raw_data,
                sector_weights,
                currency,
                "Balanced",
            )(estimation_returns, estimation_cash)
            cash_weight = 1.0 - weights.sum()
            assert weights.index.equals(held_returns.columns)
            assert np.isfinite(cash_weight)
            assert np.isclose(weights.sum() + cash_weight, 1.0)


def test_benchmark_returns_use_acwi_and_7_10y_government_bonds_in_client_currency():
    raw_data = saa.load_returns().iloc[:61]

    for currency in saa.CURRENCIES:
        benchmark, cash = backtest.benchmark_returns(raw_data, currency)
        assert benchmark.columns.tolist() == [
            backtest.BENCHMARK_ACWI,
            backtest.BENCHMARK_BOND,
        ]
        assert benchmark.index.equals(raw_data.index)
        assert cash.index.equals(raw_data.index)
        assert np.isclose(
            benchmark.iloc[0][backtest.BENCHMARK_BOND],
            raw_data.iloc[0][
                "US Treasuries 7-10Y"
                if currency == "USD"
                else saa.LOCAL_BONDS[currency]
            ],
        )
        expected_acwi = raw_data.iloc[0][backtest.BENCHMARK_ACWI]
        if currency != "USD":
            expected_acwi = (
                (1.0 + expected_acwi)
                * (1.0 + raw_data.iloc[0][saa.FX[currency]])
                - 1.0
            )
        assert np.isclose(benchmark.iloc[0][backtest.BENCHMARK_ACWI], expected_acwi)


def test_6040_strategy_targets_allocation_and_drifts_between_rebalances():
    index = pd.period_range("2020-01", periods=64, freq="M")
    returns = pd.DataFrame(
        {
            backtest.BENCHMARK_ACWI: 0.10,
            backtest.BENCHMARK_BOND: 0.00,
        },
        index=index,
    )
    cash_returns = pd.Series(0.0, index=index)

    result = backtest.run_backtest(
        returns,
        cash_returns,
        backtest.make_6040_strategy(),
        window_months=60,
        rebalance_every_months=3,
        cost_rate=0.0,
    )

    assert np.isclose(result.iloc[0][backtest.BENCHMARK_ACWI], 0.60)
    assert np.isclose(result.iloc[0][backtest.BENCHMARK_BOND], 0.40)
    assert np.isclose(
        result.iloc[1][backtest.BENCHMARK_ACWI],
        0.60 * 1.10 / 1.06,
    )
    assert np.isclose(result.iloc[3][backtest.BENCHMARK_ACWI], 0.60)
    assert np.isclose(result.iloc[3][backtest.BENCHMARK_BOND], 0.40)
    assert np.isclose(result.iloc[3]["turnover"], 2 * abs(
        0.60
        - (0.60 * 1.10**3) / (0.60 * 1.10**3 + 0.40)
    ))


def test_6040_strategy_is_profile_independent_and_uses_only_prior_data():
    index = pd.period_range("2020-01", periods=64, freq="M")
    returns = pd.DataFrame(
        {
            backtest.BENCHMARK_ACWI: 0.01,
            backtest.BENCHMARK_BOND: 0.02,
        },
        index=index,
    )
    cash_returns = pd.Series(0.0, index=index)
    calls = []

    def strategy(estimation_returns, estimation_cash):
        calls.append(estimation_returns.index.copy())
        return backtest.make_6040_strategy()(estimation_returns, estimation_cash)

    result = backtest.run_backtest(
        returns,
        cash_returns,
        strategy,
        window_months=60,
        rebalance_every_months=3,
        cost_rate=0.0,
    )

    assert result.index.equals(index[60:])
    assert len(calls) == 2
    assert calls[0][-1] < result.index[0]
    assert calls[1][-1] < result.index[3]
    assert backtest.make_6040_strategy()(returns.iloc[:60], cash_returns.iloc[:60]).equals(
        backtest.make_6040_strategy()(returns.iloc[:60], cash_returns.iloc[:60])
    )


def test_real_6040_backtests_align_with_saa_period_for_all_currencies():
    raw_data = saa.load_returns()

    for currency in saa.CURRENCIES:
        benchmark_returns, cash_returns = backtest.benchmark_returns(raw_data, currency)
        result = backtest.run_backtest(
            benchmark_returns,
            cash_returns,
            backtest.make_6040_strategy(),
            window_months=60,
            rebalance_every_months=3,
            cost_rate=0.0,
        )

        assert result.index.equals(raw_data.index[60:])
        assert np.isfinite(result.to_numpy(dtype=float)).all()
        assert np.allclose(
            result[[backtest.BENCHMARK_ACWI, backtest.BENCHMARK_BOND, "Cash"]].sum(axis=1),
            1.0,
        )
