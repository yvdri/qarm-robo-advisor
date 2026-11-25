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
    parameters = {"window_months": 60, "rebalance_every_months": 3, "cost_rate": 0.0}
    saa_result = backtest.run_backtest(
        held_returns,
        cash_returns,
        backtest.make_saa_strategy(raw_data, sector_weights, currency, profile),
        **parameters,
    )
    bl_result = backtest.run_backtest(
        held_returns,
        cash_returns,
        backtest.make_saa_bl_momentum_strategy(raw_data, sector_weights, currency, profile),
        **parameters,
    )
    benchmark_returns, benchmark_cash_returns = backtest.benchmark_returns(raw_data, currency)
    benchmark_result = backtest.run_backtest(
        benchmark_returns,
        benchmark_cash_returns,
        backtest.make_6040_strategy(),
        **parameters,
    )
    return saa_result, bl_result, benchmark_result, cash_returns, benchmark_cash_returns, parameters


st.markdown(
    "<div id='analysis-top'></div><div class='analysis-heading'>"
    "<div class='analysis-eyebrow'>YOUR PORTFOLIO ANALYTICS</div>"
    "<h1>Understand your portfolio.</h1>"
    "<p>Explore the risks, diversification and historical performance of your investments.</p>"
    f"<span class='portfolio-meta'>{profile} profile · {currency}</span></div>",
    unsafe_allow_html=True,
)
st.markdown(
    "<script>window.parent.scrollTo({top: 0, behavior: 'instant'});</script>",
    unsafe_allow_html=True,
)
st.markdown(
    """
    <style>
    .analysis-heading { margin: -0.55rem 0 0.85rem; }
    .analysis-eyebrow { color: #B59AFF; font-size: 0.72rem; letter-spacing: 0.16em; font-weight: 700; }
    .analysis-heading h1 { margin: 0.2rem 0 0.2rem; }
    .analysis-heading p { color: #AAA0BD; margin: 0; }
    [data-testid="stMetric"] { min-height: 112px; }
    [data-testid="stRadio"] > div { gap: 0.35rem; }
    [data-testid="stRadio"] label { border: 1px solid #302440; border-radius: 10px; padding: 0.38rem 0.65rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

portfolio_saa = ui.get_saa(currency)
portfolio_views = ui.client_views(portfolio_saa)
portfolio_taa = ui.get_taa(currency, profile, tuple(portfolio_views))

analysis_tab = st.radio(
    "Portfolio analytics",
    ["Risk analysis", "Diversification", "Stress tests", "Backtest"],
    key="analysis_tab",
    horizontal=True,
    label_visibility="collapsed",
)

if analysis_tab == "Risk analysis":
    st.subheader("Understand your downside.")
    st.caption(
        "Forward-looking estimates for your final portfolio, including your Black-Litterman views when present. "
        "They are conditional on the model assumptions and normally distributed returns."
    )
    controls = st.columns(2)
    horizon_label = controls[0].selectbox("Investment horizon", ["1 month", "3 months", "1 year"], key="risk_horizon")
    confidence_label = controls[1].selectbox("Confidence level", ["95%", "99%"], key="risk_confidence")
    horizon_years = {"1 month": 1 / 12, "3 months": 3 / 12, "1 year": 1.0}[horizon_label]
    confidence = {"95%": 0.95, "99%": 0.99}[confidence_label]
    mu_p = float(portfolio_taa["expected_return"]["With views"])
    sigma_p = float(portfolio_taa["vol"]["With views"])
    values = [
        risk.gaussian_var(mu_p, sigma_p, horizon_years, confidence),
        risk.gaussian_es(mu_p, sigma_p, horizon_years, confidence),
        risk.loss_probability(mu_p, sigma_p, horizon_years),
    ]
    risk_indicators = st.columns(3)
    descriptions = [
        "Estimated loss threshold at the selected confidence level.",
        "Average estimated loss beyond the VaR threshold.",
        "Estimated probability that the portfolio return is below zero.",
    ]
    for column, title, value, description in zip(
        risk_indicators,
        ["Value at Risk", "Expected Shortfall", "Probability of loss"],
        values,
        descriptions,
    ):
        column.metric(title, f"{value:.2%}", help=description)

    mu_horizon = mu_p * horizon_years
    sigma_horizon = sigma_p * np.sqrt(horizon_years)
    fig_risk = go.Figure()
    if sigma_horizon > 0:
        z = norm.ppf(confidence)
        var_return_threshold = mu_horizon - z * sigma_horizon
        x_min = min(mu_horizon - 4 * sigma_horizon, var_return_threshold)
        x_max = max(mu_horizon + 4 * sigma_horizon, 0.0)
        x_values = np.linspace(x_min, x_max, 500)
        tail_x = np.linspace(x_min, var_return_threshold, 250)
        fig_risk.add_trace(go.Scatter(
            x=tail_x,
            y=norm.pdf(tail_x, loc=mu_horizon, scale=sigma_horizon),
            mode="lines", line=dict(color=ui.NEGATIVE, width=1), fill="tozeroy",
            fillcolor="rgba(255, 107, 107, 0.28)", name="Extreme-loss region", hoverinfo="skip",
        ))
        fig_risk.add_trace(go.Scatter(
            x=x_values, y=norm.pdf(x_values, loc=mu_horizon, scale=sigma_horizon),
            mode="lines", line=dict(color=ui.ACCENT, width=2), name="Normal distribution",
        ))
        fig_risk.add_vline(
            x=var_return_threshold, line=dict(color=ui.NEGATIVE, dash="dash"),
            annotation_text=f"VaR threshold: {var_return_threshold:.2%}", annotation_position="top left",
        )
    else:
        fig_risk.add_trace(go.Scatter(
            x=[mu_horizon], y=[1.0], mode="markers", marker=dict(color=ui.ACCENT, size=10),
            name="Deterministic return",
        ))
    fig_risk.add_vline(x=0.0, line=dict(color=ui.MUTED, dash="dot"), annotation_text="Zero return", annotation_position="bottom right")
    fig_risk.update_layout(hovermode="x unified", showlegend=True)
    fig_risk.update_xaxes(title="Portfolio return", tickformat=".1%", showgrid=False)
    fig_risk.update_yaxes(title="Density", showgrid=False)
    ui.plotly_layout(fig_risk, height=330)
    st.plotly_chart(fig_risk, width="stretch", config=ui.PLOTLY_CONFIG, alt="Gaussian distribution of portfolio returns with the VaR threshold and extreme-loss region")
    st.caption("Inputs are annualised and scaled to the selected horizon. Normality is an explicit model assumption.")

elif analysis_tab == "Diversification":
    st.subheader("See how diversification works.")
    st.caption(
        "Measured on the assets actually held, with the 11 US sectors kept separate. "
        "The aggregated US Large Cap Equity line and cash are excluded from concentration."
    )
    risk_weights = portfolio_taa["weights_held"]["With views"].copy()
    risk_covariance = portfolio_saa["S_held"].copy()
    risk_weights = risk_weights.reindex(risk_covariance.index)
    if risk_weights.isna().any():
        raise ValueError("portfolio weights and covariance labels are not aligned")
    diversification_ratio = risk.diversification_ratio(risk_weights, risk_covariance)
    relative_contributions = risk.risk_contributions(risk_weights, risk_covariance, relative=True)
    concentration_index = risk.concentration_index(relative_contributions)
    cards = st.columns(2)
    cards[0].metric("Diversification ratio", f"{diversification_ratio:.2f}", help="A value above 1 means diversification lowers portfolio volatility relative to weighted individual volatilities.")
    if pd.isna(concentration_index):
        concentration_display = "N/A"
        concentration_help = "Unavailable because relative risk contributions are not a non-negative probability distribution."
    else:
        concentration_display = f"{concentration_index:.2f}"
        concentration_help = "0 means equal risk contributions; 1 means risk is fully concentrated in one asset."
    cards[1].metric("Risk concentration index H*", concentration_display, help=concentration_help)

    asset_volatilities = np.sqrt(np.diag(risk_covariance.to_numpy(dtype=float)))
    weighted_individual_volatility = float(risk_weights.to_numpy(dtype=float) @ asset_volatilities)
    portfolio_volatility = risk.portfolio_vol(risk_weights, risk_covariance)
    scale_max = max(weighted_individual_volatility, portfolio_volatility, 1e-12)
    for label, value, color in [
        ("Weighted individual volatilities", weighted_individual_volatility, ui.MUTED),
        ("Portfolio volatility", portfolio_volatility, ui.ACCENT),
    ]:
        st.markdown(
            f"<div style='display:flex;align-items:center;gap:.7rem;margin:.55rem 0;'>"
            f"<span style='width:190px;font-size:.82rem;color:#AAA0BD'>{label}</span>"
            f"<span style='flex:1;height:10px;background:#302440;border-radius:99px;overflow:hidden;'>"
            f"<span style='display:block;width:{100 * value / scale_max:.1f}%;height:100%;background:{color};border-radius:99px;'></span></span>"
            f"<strong style='width:58px;text-align:right'>{value:.2%}</strong></div>",
            unsafe_allow_html=True,
        )
    st.caption("Common annualised-volatility scale. Negative risk contributions are not clipped or normalised.")

elif analysis_tab == "Stress tests":
    st.subheader("When markets turn against you.")
    st.caption(
        "Today's final portfolio weights are applied to historical monthly returns in the client's currency, "
        "including cash and keeping the 11 US sectors separate. This is neither a genuine out-of-sample backtest nor a forecast."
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
    descriptions = {
        "Global Financial Crisis": "Oct 2007 to Feb 2009",
        "COVID-19": "Feb 2020 to Mar 2020",
        "2022 Market Downturn": "Jan 2022 to Dec 2022",
    }
    indicators = st.columns(3)
    for column, label in zip(indicators, stress_episodes):
        column.metric(label, f"{stress_results[label]:.2%}")
        column.caption(f"{descriptions[label]}. Fixed current weights.")
    fig_stress = go.Figure(go.Bar(
        x=[float(stress_results[label]) for label in stress_episodes], y=list(stress_episodes), orientation="h",
        marker_color=[ui.NEGATIVE if stress_results[label] < 0 else ui.ACCENT for label in stress_episodes],
        text=[f"{stress_results[label]:.2%}" for label in stress_episodes], textposition="outside",
        hovertemplate="%{y}: %{x:.2%}<extra></extra>",
    ))
    fig_stress.add_vline(x=0.0, line=dict(color=ui.MUTED, dash="dot"))
    fig_stress.update_xaxes(title="Cumulative return", tickformat=".0%", showgrid=False)
    fig_stress.update_yaxes(showgrid=False)
    ui.plotly_layout(fig_stress, height=260)
    st.plotly_chart(fig_stress, width="stretch", config=ui.PLOTLY_CONFIG, alt="Historical stress-test cumulative returns")
    st.caption("Historical illustration using today's weights, not a forecast or an out-of-sample backtest.")

else:
    st.subheader("Put your strategy to the test.")
    st.caption(
        "Rolling historical backtest using the assets actually held, including the 11 US sectors. "
        "SAA + BL uses systematic 12-1 momentum views only, never your current convictions."
    )
    saa_result, bl_result, benchmark_result, cash_returns, benchmark_cash_returns, parameters = get_backtest_results(currency, profile)
    period_label = f"{saa_result.index[0]} → {saa_result.index[-1]}"
    st.caption(
        f"Historical period: {period_label} · {parameters['window_months']}-month rolling window · "
        f"rebalancing every {parameters['rebalance_every_months']} months · transaction costs temporarily set to 0%. "
        "Benchmark: 60% MSCI ACWI and 40% local 7-10Y government bonds, independent of risk profile."
    )
    wealth = pd.DataFrame({
        "SAA": 100 * (1 + saa_result["net_return"]).cumprod(),
        "SAA + BL momentum": 100 * (1 + bl_result["net_return"]).cumprod(),
        "60/40 Benchmark": 100 * (1 + benchmark_result["net_return"]).cumprod(),
    })
    wealth.index = wealth.index.to_timestamp(how="end").normalize()
    wealth = pd.concat([
        pd.DataFrame({name: 100.0 for name in wealth.columns}, index=[wealth.index[0] - pd.offsets.MonthEnd(1)]),
        wealth,
    ])
    fig = go.Figure()
    for name, color in [("SAA", "#AAA0BD"), ("SAA + BL momentum", "#8B5CF6"), ("60/40 Benchmark", "#38BDF8")]:
        fig.add_trace(go.Scatter(x=wealth.index, y=wealth[name], mode="lines", name=name, line=dict(color=color, width=2)))
    fig.update_layout(hovermode="x unified", showlegend=True)
    fig.update_xaxes(showgrid=False, fixedrange=True)
    fig.update_yaxes(rangemode="tozero", fixedrange=True)
    ui.plotly_layout(fig, height=330, y_title="Value of 100")
    st.plotly_chart(fig, width="stretch", config=ui.PLOTLY_CONFIG, alt="Cumulative performance of the three backtests")

    def metrics(result, cash_series):
        values = backtest.performance_metrics(result["net_return"], cash_series.loc[result.index])
        return {
            "Annualised return": values["annualised return"],
            "Annualised volatility": values["realised vol"],
            "Sharpe ratio": values["Sharpe"],
            "Maximum drawdown": values["max drawdown"],
            "Average monthly turnover": result["turnover"].mean(),
        }

    comparison = pd.DataFrame({
        "SAA": metrics(saa_result, cash_returns),
        "SAA + BL momentum": metrics(bl_result, cash_returns),
        "60/40 Benchmark": metrics(benchmark_result, benchmark_cash_returns),
    })
    comparison.loc["Tracking error vs SAA"] = [
        0.0,
        backtest.ex_post_tracking_error(bl_result["net_return"], saa_result["net_return"]),
        backtest.ex_post_tracking_error(benchmark_result["net_return"], saa_result["net_return"]),
    ]
    percentage_rows = ["Annualised return", "Annualised volatility", "Maximum drawdown", "Average monthly turnover", "Tracking error vs SAA"]
    comparison_display = comparison.copy().astype(object)
    comparison_display.loc[percentage_rows] = comparison.loc[percentage_rows].map(lambda value: f"{value:.2%}")
    comparison_display.loc["Sharpe ratio"] = comparison.loc["Sharpe ratio"].map(lambda value: f"{value:.2f}")
    st.dataframe(comparison_display, width="stretch")
    st.caption(
        "Turnover is calculated from target weights minus drifted weights. Tracking error is annualised monthly return volatility versus SAA."
    )
