"""Page 4 - analyses. Interface only: read inputs, call ``src/``, display."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from scipy.stats import norm

import ui
from src import backtest, risk, saa

ui.page_label("4 · Analyses")

if "profile" not in st.session_state:
    st.info("Start with the questionnaire: your analyses depend on your profile.")
    if st.button("Go to the questionnaire →", type="primary"):
        st.switch_page("app_pages/1_Profile.py")
    st.stop()

profile = st.session_state["profile"]
currency = st.session_state["currency"]


@st.cache_data(show_spinner="Computing the rolling backtests...")
def get_backtest_results(currency, profile):
    """Run the two client strategies and the 60/40 benchmark consistently."""
    raw_data = saa.load_returns()
    sector_weights = saa.load_sector_weights()
    held_returns, cash_returns = saa.client_returns(raw_data, currency)

    parameters = {
        "window_months": 60,
        "rebalance_every_months": 3,
        "cost_rate": 0.0,
    }
    saa_result = backtest.run_backtest(
        held_returns,
        cash_returns,
        backtest.make_saa_strategy(raw_data, sector_weights, currency, profile),
        **parameters,
    )
    bl_result = backtest.run_backtest(
        held_returns,
        cash_returns,
        backtest.make_saa_bl_momentum_strategy(
            raw_data,
            sector_weights,
            currency,
            profile,
        ),
        **parameters,
    )
    benchmark_returns, benchmark_cash_returns = backtest.benchmark_returns(
        raw_data,
        currency,
    )
    benchmark_result = backtest.run_backtest(
        benchmark_returns,
        benchmark_cash_returns,
        backtest.make_6040_strategy(),
        **parameters,
    )
    return (
        saa_result,
        bl_result,
        benchmark_result,
        cash_returns,
        benchmark_cash_returns,
        parameters,
    )


st.title("4 · Analyses")

# ---- Portfolio risk analysis -------------------------------------------------------------------
portfolio_saa = ui.get_saa(currency)
portfolio_views = ui.client_views(portfolio_saa)
portfolio_taa = ui.get_taa(currency, profile, tuple(portfolio_views))

st.write("")
st.subheader("Portfolio risk analysis")
st.caption(
    "Forward-looking estimates for your final portfolio, including your Black-Litterman views when present. "
    "They are conditional on the Black-Litterman assumptions and the hypothesis that returns are normally distributed."
)

risk_controls = st.columns(2)
horizon_label = risk_controls[0].selectbox(
    "Investment horizon",
    options=["1 month", "3 months", "1 year"],
    key="risk_horizon",
)
confidence_label = risk_controls[1].selectbox(
    "Confidence level",
    options=["95%", "99%"],
    key="risk_confidence",
)
horizon_years = {"1 month": 1 / 12, "3 months": 3 / 12, "1 year": 1.0}[horizon_label]
confidence = {"95%": 0.95, "99%": 0.99}[confidence_label]
mu_p = float(portfolio_taa["expected_return"]["With views"])
sigma_p = float(portfolio_taa["vol"]["With views"])
var_loss = risk.gaussian_var(mu_p, sigma_p, horizon_years, confidence)
es_loss = risk.gaussian_es(mu_p, sigma_p, horizon_years, confidence)
loss_prob = risk.loss_probability(mu_p, sigma_p, horizon_years)

risk_indicators = st.columns(3)
risk_indicators[0].metric("Value at Risk", f"{var_loss:.2%}")
risk_indicators[1].metric("Expected Shortfall", f"{es_loss:.2%}")
risk_indicators[2].metric("Probability of loss", f"{loss_prob:.2%}")
risk_indicators[0].caption(
    "Estimated loss threshold exceeded in the worst part of the selected confidence level."
)
risk_indicators[1].caption(
    "Average estimated loss when the return falls beyond the VaR threshold."
)
risk_indicators[2].caption(
    "Estimated probability that the portfolio return is below zero."
)

mu_horizon = mu_p * horizon_years
sigma_horizon = sigma_p * np.sqrt(horizon_years)
fig_risk = go.Figure()
if sigma_horizon > 0:
    z = norm.ppf(confidence)
    var_return_threshold = mu_horizon - z * sigma_horizon
    x_min = min(mu_horizon - 4 * sigma_horizon, var_return_threshold)
    x_max = max(mu_horizon + 4 * sigma_horizon, 0.0)
    x_values = np.linspace(x_min, x_max, 500)
    density = norm.pdf(x_values, loc=mu_horizon, scale=sigma_horizon)
    tail_x = np.linspace(x_min, var_return_threshold, 250)
    tail_density = norm.pdf(tail_x, loc=mu_horizon, scale=sigma_horizon)
    fig_risk.add_trace(
        go.Scatter(
            x=tail_x,
            y=tail_density,
            mode="lines",
            line=dict(color=ui.NEGATIVE, width=1),
            fill="tozeroy",
            fillcolor="rgba(255, 107, 107, 0.28)",
            name="Extreme-loss region",
            hoverinfo="skip",
        )
    )
    fig_risk.add_trace(
        go.Scatter(
            x=x_values,
            y=density,
            mode="lines",
            line=dict(color=ui.ACCENT, width=2),
            name="Normal distribution",
        )
    )
    fig_risk.add_vline(
        x=var_return_threshold,
        line=dict(color=ui.NEGATIVE, dash="dash"),
        annotation_text=f"VaR threshold: {var_return_threshold:.2%}",
        annotation_position="top left",
    )
else:
    fig_risk.add_trace(
        go.Scatter(
            x=[mu_horizon],
            y=[1.0],
            mode="markers",
            marker=dict(color=ui.ACCENT, size=10),
            name="Deterministic return",
        )
    )
fig_risk.add_vline(
    x=0.0,
    line=dict(color=ui.MUTED, dash="dot"),
    annotation_text="Zero return",
    annotation_position="bottom right",
)
fig_risk.update_layout(hovermode="x unified", showlegend=True)
fig_risk.update_xaxes(title="Portfolio return", tickformat=".1%", showgrid=False)
fig_risk.update_yaxes(title="Density", showgrid=False)
ui.plotly_layout(fig_risk, height=360)
st.plotly_chart(
    fig_risk,
    width="stretch",
    config=ui.PLOTLY_CONFIG,
    alt="Gaussian distribution of portfolio returns with the VaR threshold and extreme-loss region",
)

# ---- Portfolio diversification -----------------------------------------------------------------
st.write("")
st.subheader("Portfolio diversification")
st.caption(
    "Diversification is measured on the assets actually held, with the 11 US sectors kept separate, "
    "the aggregated US Large Cap Equity line excluded, and cash excluded. "
    "The portfolio below includes your Black-Litterman views when present."
)

risk_weights = portfolio_taa["weights_held"]["With views"].copy()
risk_covariance = portfolio_saa["S_held"].copy()
risk_weights = risk_weights.reindex(risk_covariance.index)
if risk_weights.isna().any():
    raise ValueError("portfolio weights and covariance labels are not aligned")
diversification_ratio = risk.diversification_ratio(risk_weights, risk_covariance)
relative_contributions = risk.risk_contributions(
    risk_weights,
    risk_covariance,
    relative=True,
)
concentration_index = risk.concentration_index(relative_contributions)

diversification_indicators = st.columns(2)
diversification_indicators[0].metric(
    "Diversification ratio",
    f"{diversification_ratio:.2f}",
)
diversification_indicators[0].caption(
    "A value above 1 means diversification lowers portfolio volatility relative to the weighted individual volatilities."
)
if pd.isna(concentration_index):
    concentration_display = "N/A"
    concentration_explanation = (
        "Not available because the relative risk contributions are not a non-negative probability distribution. "
        "They were not clipped or normalised."
    )
else:
    concentration_display = f"{concentration_index:.2f}"
    concentration_explanation = (
        "0 means equal risk contributions; 1 means that all portfolio risk is concentrated in one asset."
    )
diversification_indicators[1].metric(
    "Risk concentration index H*",
    concentration_display,
)
diversification_indicators[1].caption(concentration_explanation)

asset_volatilities = np.sqrt(np.diag(risk_covariance.to_numpy(dtype=float)))
weighted_individual_volatility = float(
    risk_weights.to_numpy(dtype=float) @ asset_volatilities
)
portfolio_volatility = risk.portfolio_vol(risk_weights, risk_covariance)
fig_diversification = go.Figure(
    go.Bar(
        x=["Weighted individual volatilities", "Portfolio volatility"],
        y=[weighted_individual_volatility, portfolio_volatility],
        marker_color=[ui.MUTED, ui.ACCENT],
        text=[f"{value:.2%}" for value in [weighted_individual_volatility, portfolio_volatility]],
        textposition="outside",
        hovertemplate="%{x}: %{y:.2%}<extra></extra>",
    )
)
fig_diversification.update_yaxes(title="Annualised volatility", tickformat=".1%", rangemode="tozero")
fig_diversification.update_xaxes(showgrid=False)
ui.plotly_layout(fig_diversification, height=320)
st.plotly_chart(
    fig_diversification,
    width="stretch",
    config=ui.PLOTLY_CONFIG,
    alt="Comparison of weighted individual volatilities and portfolio volatility",
)

# ---- Historical stress tests -------------------------------------------------------------------
st.write("")
st.subheader("Historical stress tests")
st.caption(
    "Today's final portfolio weights are applied to historical monthly returns in the client's currency, "
    "including cash and keeping the 11 US sectors separate. Weights stay constant during each episode. "
    "This is neither a genuine out-of-sample backtest nor a forecast."
)

stress_returns, stress_cash = saa.client_returns(saa.load_returns(), currency)
if "Cash" in stress_returns.columns or not stress_returns.index.equals(stress_cash.index):
    raise ValueError("stress-test asset and cash returns are not aligned")
stress_returns = stress_returns.copy()
stress_returns["Cash"] = stress_cash
stress_weights = portfolio_taa["weights_held"]["With views"].copy()
stress_weights["Cash"] = portfolio_taa["cash"]["With views"]
if set(stress_weights.index) != set(stress_returns.columns):
    raise ValueError("stress-test weights and returns do not contain the same labels")
stress_weights = stress_weights.reindex(stress_returns.columns)
if stress_weights.isna().any() or not np.isfinite(stress_weights.to_numpy(dtype=float)).all():
    raise ValueError("stress-test weights must be finite")
if not np.isclose(stress_weights.sum(), 1.0, rtol=0.0, atol=1e-10):
    raise ValueError("stress-test portfolio weights must sum to 1")

stress_episodes = {
    "Global Financial Crisis": ("2007-10", "2009-02"),
    "COVID-19": ("2020-02", "2020-03"),
    "2022 Market Downturn": ("2022-01", "2022-12"),
}
stress_results = risk.stress_test(stress_weights, stress_returns, stress_episodes)
stress_indicators = st.columns(3)
stress_descriptions = {
    "Global Financial Crisis": "Oct 2007 to Feb 2009",
    "COVID-19": "Feb 2020 to Mar 2020",
    "2022 Market Downturn": "Jan 2022 to Dec 2022",
}
for column, label in zip(stress_indicators, stress_episodes):
    column.metric(label, f"{stress_results[label]:.2%}")
    column.caption(
        f"{stress_descriptions[label]}. Cumulative return with fixed current weights."
    )

# ---- Backtest ----------------------------------------------------------------------------------
st.subheader(f"Backtest · {profile} profile in {currency}")
st.caption(
    "Rolling historical backtest using the assets actually held, including the 11 US sectors. "
    "SAA + BL uses the existing 12-1 momentum view only."
)

saa_result, bl_result, benchmark_result, cash_returns, benchmark_cash_returns, parameters = (
    get_backtest_results(currency, profile)
)

period_start = saa_result.index[0]
period_end = saa_result.index[-1]
period_label = f"{period_start} → {period_end}"
st.caption(
    f"Historical period: {period_label} · {parameters['window_months']}-month rolling window · "
    f"rebalancing every {parameters['rebalance_every_months']} months · "
    "transaction costs temporarily set to 0%. "
    "The benchmark is 60% MSCI ACWI and 40% local 7-10Y government bonds, "
    "independent of the client's risk profile."
)

# ---- Cumulative performance --------------------------------------------------------------------
wealth = pd.DataFrame(
    {
        "SAA": 100 * (1 + saa_result["net_return"]).cumprod(),
        "SAA + BL momentum": 100 * (1 + bl_result["net_return"]).cumprod(),
        "60/40 Benchmark": 100 * (1 + benchmark_result["net_return"]).cumprod(),
    }
)
wealth.index = wealth.index.to_timestamp(how="end").normalize()
wealth = pd.concat(
    [
        pd.DataFrame(
            {
                "SAA": 100.0,
                "SAA + BL momentum": 100.0,
                "60/40 Benchmark": 100.0,
            },
            index=[wealth.index[0] - pd.offsets.MonthEnd(1)],
        ),
        wealth,
    ]
)

fig = go.Figure()
fig.add_trace(
    go.Scatter(
        x=wealth.index,
        y=wealth["SAA"],
        mode="lines",
        name="SAA",
        line=dict(color=ui.KEPT, width=2),
    )
)
fig.add_trace(
    go.Scatter(
        x=wealth.index,
        y=wealth["60/40 Benchmark"],
        mode="lines",
        name="60/40 Benchmark",
        line=dict(color=ui.CLASS_COLORS["Gov. Bonds"], width=2),
    )
)
fig.add_trace(
    go.Scatter(
        x=wealth.index,
        y=wealth["SAA + BL momentum"],
        mode="lines",
        name="SAA + BL momentum",
        line=dict(color=ui.ACCENT, width=2),
    )
)
fig.update_layout(hovermode="x unified", showlegend=True)
fig.update_xaxes(showgrid=False, fixedrange=True)
fig.update_yaxes(rangemode="tozero", fixedrange=True)
ui.plotly_layout(fig, height=390, y_title="Value of 100")
st.plotly_chart(
    fig,
    width="stretch",
    config=ui.PLOTLY_CONFIG,
    alt="Cumulative performance of the SAA, SAA plus Black-Litterman momentum, and 60/40 benchmark backtests",
)

# ---- Comparative metrics -----------------------------------------------------------------------
def metrics(result, cash_series):
    values = backtest.performance_metrics(
        result["net_return"],
        cash_series.loc[result.index],
    )
    return {
        "Annualised return": values["annualised return"],
        "Annualised volatility": values["realised vol"],
        "Sharpe ratio": values["Sharpe"],
        "Maximum drawdown": values["max drawdown"],
        "Average monthly turnover": result["turnover"].mean(),
    }


saa_metrics = metrics(saa_result, cash_returns)
bl_metrics = metrics(bl_result, cash_returns)
benchmark_metrics = metrics(benchmark_result, benchmark_cash_returns)
comparison = pd.DataFrame(
    {
        "SAA": saa_metrics,
        "SAA + BL momentum": bl_metrics,
        "60/40 Benchmark": benchmark_metrics,
    }
)
comparison.loc["Tracking error vs SAA"] = [
    0.0,
    backtest.ex_post_tracking_error(
        bl_result["net_return"],
        saa_result["net_return"],
    ),
    backtest.ex_post_tracking_error(
        benchmark_result["net_return"],
        saa_result["net_return"],
    ),
]

percentage_rows = [
    "Annualised return",
    "Annualised volatility",
    "Maximum drawdown",
    "Average monthly turnover",
    "Tracking error vs SAA",
]
comparison_display = comparison.copy().astype(object)
comparison_display.loc[percentage_rows] = comparison.loc[percentage_rows].map(
    lambda value: f"{value:.2%}"
)
comparison_display.loc["Sharpe ratio"] = comparison.loc["Sharpe ratio"].map(
    lambda value: f"{value:.2f}"
)

st.subheader("Backtest comparison")
st.dataframe(
    comparison_display,
    width="stretch",
)
st.caption(
    "Turnover is calculated from the absolute differences between target weights and drifted weights. "
    "Tracking error is the annualised volatility of the monthly return difference versus the SAA reference."
)
