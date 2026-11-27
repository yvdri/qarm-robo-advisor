"""Invariant tests for src/backtest.py (docs/METHODOLOGY.md, "Tests de cohérence")."""

import numpy as np
import pandas as pd

from src import backtest, saa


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

    def fake_build_saa(currency, data, sector_weights, include_crisis_stats, exclude=()):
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


def test_real_saa_backtest_adds_up_and_starts_after_the_first_window():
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

    assert saa_result.index.equals(held_returns.index[60:])
    assert np.isfinite(saa_result.to_numpy(dtype=float)).all()
    assert np.allclose(saa_result[[*held_returns.columns, "Cash"]].sum(axis=1), 1.0)
    assert np.allclose(saa_result["Cash"].iloc[[0, 3, 6]], 0.0, atol=1e-8)           # fully invested on rebalancing dates
    first_date = saa_result.index[0]
    expected_return = saa_result.loc[first_date, held_returns.columns].to_numpy(dtype=float) @ held_returns.loc[first_date].to_numpy(dtype=float)
    assert np.isclose(saa_result.loc[first_date, "net_return"], expected_return, atol=1e-10)


def test_saa_uses_detailed_held_asset_labels_without_us_double_counting():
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
    for weights in (saa_weights,):
        assert weights.index.equals(held_returns.columns)
        assert set(saa.SECTORS).issubset(weights.index)
        assert saa.US_LINE not in weights.index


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


def test_saa_handles_all_client_currencies():
    raw_data = saa.load_returns()
    sector_weights = saa.load_sector_weights()

    for currency in saa.CURRENCIES:
        held_returns, cash_returns = saa.client_returns(raw_data, currency)
        estimation_returns = held_returns.iloc[1:61]
        estimation_cash = cash_returns.iloc[1:61]

        for factory in (backtest.make_saa_strategy,):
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


def test_benchmark_strategy_targets_allocation_and_drifts_between_rebalances():
    e = backtest.BENCHMARK_EQUITY["Balanced"]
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
        backtest.make_benchmark_strategy("Balanced"),
        window_months=60,
        rebalance_every_months=3,
        cost_rate=0.0,
    )

    assert np.isclose(result.iloc[0][backtest.BENCHMARK_ACWI], e)
    assert np.isclose(result.iloc[0][backtest.BENCHMARK_BOND], 1 - e)
    assert np.isclose(result.iloc[1][backtest.BENCHMARK_ACWI], e * 1.10 / (e * 1.10 + 1 - e))
    assert np.isclose(result.iloc[3][backtest.BENCHMARK_ACWI], e)
    assert np.isclose(result.iloc[3][backtest.BENCHMARK_BOND], 1 - e)
    assert np.isclose(result.iloc[3]["turnover"], 2 * abs(e - (e * 1.10**3) / (e * 1.10**3 + 1 - e)))


def test_benchmark_strategy_uses_only_prior_data():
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
        return backtest.make_benchmark_strategy("Balanced")(estimation_returns, estimation_cash)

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
    for profile, equity in backtest.BENCHMARK_EQUITY.items():
        assert backtest.make_benchmark_strategy(profile)(returns.iloc[:60], cash_returns.iloc[:60]).tolist() == [equity, 1 - equity]


def test_real_benchmark_backtests_align_with_saa_period_for_all_currencies():
    raw_data = saa.load_returns()

    for currency in saa.CURRENCIES:
        benchmark_returns, cash_returns = backtest.benchmark_returns(raw_data, currency)
        result = backtest.run_backtest(
            benchmark_returns,
            cash_returns,
            backtest.make_benchmark_strategy("Dynamic"),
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
