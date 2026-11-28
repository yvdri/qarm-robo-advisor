"""Page 4 - analyses. Interface only: read inputs, call ``src/``, display.

Every figure is shown for an investment of 100 in the client's currency, as on the Portfolio page, with one sentence of conclusion at the top
of each tab.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from scipy.stats import norm

import ui
from src import backtest, risk, saa

ui.page_label("4 · Analyses")

ui.require_profile()

profile = st.session_state["profile"]
currency = st.session_state["currency"]

AMOUNT = 100                                                 # every figure is shown for this amount, as on the Portfolio page
HORIZONS = [1, 2, 3, 5, 7, 10, 15, 20]
FIRST_HORIZON = {"In less than 3 years": 2, "In 3 to 7 years": 5, "In more than 7 years": 10}   # answer of the questionnaire
CHANCES = {"95%": 0.95, "99%": 0.99}  # confidence level of the VaR and ES
STRESS_EPISODES = risk.CRISES                                # the same three crises as on the Portfolio page
STRESS_DESCRIPTIONS = ui.CRISIS_TEXT
BENCHMARK = backtest.benchmark_name(profile)
BENCHMARK_EQUITY = backtest.BENCHMARK_EQUITY[profile]


def money(value):
    return f"{value:,.0f} {currency}"


def years_text(years):
    return f"{years} year" + ("s" if years > 1 else "")


def months_text(months):
    """How long the portfolio took to get back to its starting value."""
    if months == 0:
        return "it never fell below its starting value"
    if months is None:
        return "it has not recovered yet"
    return f"it took {months} months to get back to {money(AMOUNT)}"


def takeaway(text):
    """The sentence an investor should remember from the tab."""
    st.markdown(f"<div class='analysis-takeaway'>{text}</div>", unsafe_allow_html=True)


@st.cache_data(show_spinner="Computing the rolling backtest...")
def get_backtest_results(currency, profile, exclude):
    """The SAA of the profile and the benchmark of the profile, over the same months and with the same costs."""
    raw_data = saa.load_returns()
    sector_weights = saa.load_sector_weights()
    held_returns, cash_returns = saa.client_returns(raw_data, currency)
    parameters = {"window_months": 60, "rebalance_every_months": 3, "cost_rate": 0.001}   # 10 bps of the amount traded (LN3)
    saa_result = backtest.run_backtest(
        held_returns, cash_returns, backtest.make_saa_strategy(raw_data, sector_weights, currency, profile, exclude), **parameters
    )
    benchmark_returns, benchmark_cash_returns = backtest.benchmark_returns(raw_data, currency)
    benchmark_result = backtest.run_backtest(
        benchmark_returns, benchmark_cash_returns, backtest.make_benchmark_strategy(profile), **parameters
    )
    return saa_result, benchmark_result, cash_returns, benchmark_cash_returns, parameters


st.markdown(
    "<div id='analysis-top'></div><div class='analysis-heading'><div class='analysis-title-row'>"
    "<h1>Understand your portfolio.</h1>"
    f"<span class='portfolio-meta'>{profile} profile · {currency}</span></div></div>",
    unsafe_allow_html=True,
)
st.markdown(
    f"""
    <style>
    .analysis-heading {{ margin: -0.4rem 0 0.2rem; }}
    .analysis-title-row {{ display: flex; align-items: baseline; justify-content: space-between; gap: 1rem; }}
    .analysis-heading h1 {{ margin: 0; font-size: clamp(1.9rem, 3vw, 2.55rem); line-height: 1.05; }}
    .analysis-heading .portfolio-meta {{ color: #AAA0BD; font-size: 0.86rem; white-space: nowrap; }}
    .analysis-heading p {{ color: #AAA0BD; margin: 0; }}
    .analysis-takeaway {{ background: {ui.PANEL}; border: 1px solid {ui.LINE}; border-left: 4px solid {ui.ACCENT};
        border-radius: 14px; padding: 0.9rem 1.1rem; margin: 0.4rem 0 1rem; line-height: 1.55; }}
    .analysis-takeaway b {{ color: {ui.TEXT}; }}
    .section-heading {{ margin: -0.25rem 0 0.35rem; }}
    .section-heading h2 {{ margin: 0 0 0.1rem; font-size: 1.45rem; line-height: 1.15; }}
    .section-heading p {{ color: {ui.MUTED}; margin: 0; line-height: 1.4; }}
    .analysis-card {{ background: {ui.PANEL}; border: 1px solid {ui.LINE}; border-radius: 14px; box-sizing: border-box; }}
    .stress-card-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.75rem; margin: 0.3rem 0 0.55rem; }}
    .stress-card {{ min-height: 226px; padding: 0.8rem 0.95rem; }}
    .stress-card-title {{ color: {ui.TEXT}; font-weight: 650; font-size: 0.95rem; }}
    .stress-card-dates {{ color: {ui.MUTED}; font-size: 0.8rem; margin-top: 0.3rem; }}
    .stress-value {{ color: {ui.TEXT}; font-size: 2.05rem; font-weight: 700; line-height: 1.05; margin-top: 0.8rem; }}
    .stress-return {{ font-size: 1.5rem; font-weight: 700; margin-top: 0.2rem; }}
    .stress-divider {{ border-top: 1px solid {ui.LINE}; margin: 0.65rem 0 0.5rem; }}
    .stress-label {{ color: {ui.MUTED}; font-size: 0.78rem; margin-top: 0.42rem; }}
    .stress-detail {{ color: {ui.TEXT}; font-size: 0.88rem; font-weight: 600; margin-top: 0.08rem; }}
    .backtest-card-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.9rem; margin: 0.3rem 0 0.55rem; }}
    .backtest-card {{ min-height: 164px; padding: 0.85rem 1rem; }}
    .backtest-card-title {{ font-size: 0.9rem; font-weight: 700; letter-spacing: 0.04em; }}
    .backtest-final-value {{ color: {ui.TEXT}; font-size: 2.25rem; font-weight: 700; line-height: 1.05; margin: 0.28rem 0 0.6rem; }}
    .backtest-card-row {{ display: flex; justify-content: space-between; gap: 1rem; border-top: 1px solid {ui.LINE}; padding-top: 0.45rem; margin-top: 0.4rem; color: {ui.MUTED}; font-size: 0.82rem; }}
    .backtest-card-row strong {{ color: {ui.TEXT}; font-size: 0.9rem; }}
    @media (max-width: 800px) {{ .stress-card-grid, .backtest-card-grid {{ grid-template-columns: 1fr; }} }}
    [data-testid="stMetric"] {{ min-height: 112px; }}
    [data-testid="stRadio"] {{ margin-top: -0.2rem; margin-bottom: 0.15rem; }}
    [data-testid="stRadio"] > div {{ gap: 0.35rem; }}
    [data-testid="stRadio"] label {{ border: 1px solid #302440; border-radius: 10px; padding: 0.38rem 0.65rem; }}
    </style>
    """,
    unsafe_allow_html=True,
)

portfolio_saa = ui.get_saa(currency, ui.exclusions())
portfolio_views = ui.client_views(portfolio_saa)
portfolio_taa = ui.get_taa(currency, profile, tuple(portfolio_views), ui.exclusions())
weights = portfolio_taa["weights_held"]["With views"]                 # the final portfolio, it adds up to 1
mu_p = float(portfolio_taa["expected_return"]["With views"])
sigma_p = float(portfolio_taa["vol"]["With views"])

analysis_tab = st.radio(
    "Portfolio analytics",
    ["Risk analysis", "Diversification", "Stress tests", "Backtest", "Currency"],
    key="analysis_tab",
    horizontal=True,
    label_visibility="collapsed",
)

if analysis_tab == "Risk analysis":
    st.markdown(
        f"""
        <style>
        .risk-section {{ margin-top: -0.3rem; }}
        .risk-section h2 {{ margin: 0 0 0.08rem; font-size: 1.45rem; line-height: 1.15; }}
        .risk-card-caption {{ color: {ui.MUTED}; font-size: 0.78rem; line-height: 1.28; min-height: 2.1rem; margin-top: -0.65rem; }}
        .risk-chart-title {{ margin: 0 0 -0.35rem; font-size: 1.05rem; font-weight: 650; }}
        [data-testid="stMetric"] {{ min-height: 104px; padding: 0.7rem 0.85rem; }}
        [data-testid="stMetricLabel"] {{ min-height: 1.2rem; }}
        </style>
        <div class="risk-section">
          <h2>What could happen to your money.</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption(f"Based on the expected return of your portfolio, {mu_p:.1%} a year with your views included, and its volatility, {sigma_p:.1%}.")
    controls = st.columns([1.05, 0.95])
    horizon = controls[0].select_slider(
        "Investment horizon", options=HORIZONS, value=FIRST_HORIZON.get(st.session_state.get("answers", {}).get("horizon"), 5),
        format_func=years_text, key="risk_years",
        help="Starts at the horizon you gave in the questionnaire.",
    )
    chance = controls[1].radio(
        "Confidence level", list(CHANCES), horizontal=True, key="risk_chance",
        help="95% or 99% confidence level for the adverse outcome estimate.",
    )
    alpha = CHANCES[chance]

    outcomes = risk.compounded_outcomes(mu_p, sigma_p, horizon, alpha)          # returns compounded over the horizon
    expected = AMOUNT * float(outcomes["expected"])
    bad = AMOUNT * float(outcomes["worst"])                                       # the VaR, as what is left
    bad_average = AMOUNT * float(outcomes["worst_average"])                       # the ES, as what is left
    loss = float(outcomes["loss_probability"])

    def probability_text(value):
        """Readable probability without turning a small positive probability into 0%."""
        if 0 < value < 0.01:
            return "<1%"
        return f"{value:.0%}"

    tail_probability = 1 - alpha
    loss_display = probability_text(loss)
    tail_display = probability_text(tail_probability)

    cards = st.columns(4)
    cards[0].metric(
        "Expected value", money(expected),
        help="The model's central estimate for the value after the selected horizon.",
    )
    cards[0].markdown(f"<div class='risk-card-caption'>Expected value after {years_text(horizon)}.</div>", unsafe_allow_html=True)
    cards[1].metric(
        "Adverse outcome (VaR)", money(bad),
        help=f"At {chance} confidence, the final value is estimated to be at or below this amount in {tail_display} of outcomes.",
    )
    cards[1].markdown(f"<div class='risk-card-caption'>{tail_display} probability of ending at or below this value.</div>", unsafe_allow_html=True)
    cards[2].metric(
        "Average of worst outcomes (ES)", money(bad_average),
        help=f"Expected Shortfall: the average final value in the worst {tail_display} of outcomes.",
    )
    cards[2].markdown(f"<div class='risk-card-caption'>Average final value in the worst {tail_display} of outcomes.</div>", unsafe_allow_html=True)
    cards[3].metric(
        "Estimated probability of loss", loss_display,
        help=f"Conditional model estimate of ending below the initial investment: {loss_display}, assuming normally distributed returns.",
    )
    cards[3].markdown(f"<div class='risk-card-caption'>Estimated chance of ending below {money(AMOUNT)}.</div>", unsafe_allow_html=True)

    # the range of outcomes, year by year: the same law as the VaR, returns compounded
    t = np.linspace(0, horizon, 121)
    path = risk.compounded_outcomes(mu_p, sigma_p, t, alpha)
    median, low, high = AMOUNT * path["expected"], AMOUNT * path["worst"], AMOUNT * path["best"]
    hover = "%{y:,.0f} " + currency + "<extra></extra>"
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t, y=high, mode="lines", line=dict(color=ui.ADDED, width=1), name=f"Favourable outcome ({tail_display})", hovertemplate=hover))
    fig.add_trace(go.Scatter(x=t, y=low, mode="lines", line=dict(color=ui.NEGATIVE, width=1), fill="tonexty",
                             fillcolor=f"rgba({ui.ACCENT_RGB}, 0.18)", name=f"Adverse outcome ({tail_display})", hovertemplate=hover))
    fig.add_trace(go.Scatter(x=t, y=median, mode="lines", line=dict(color=ui.ACCENT, width=3), name="Expected value", hovertemplate=hover))
    fig.add_hline(y=AMOUNT, line=dict(color=ui.MUTED, dash="dot"), annotation_text=f"Invested: {money(AMOUNT)}", annotation_position="bottom right")
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(title="Years", showgrid=False, fixedrange=True)
    fig.update_yaxes(tickformat=",.0f", fixedrange=True)
    ui.plotly_layout(fig, height=245, y_title=f"Value ({currency})")

    losses = [float(risk.compounded_outcomes(mu_p, sigma_p, years, alpha)["loss_probability"]) for years in HORIZONS]
    loss_labels = [probability_text(value) for value in losses]
    fig_loss = go.Figure(go.Bar(
        x=[years_text(years) for years in HORIZONS], y=losses,
        marker_color=[ui.ACCENT if years == horizon else ui.KEPT for years in HORIZONS],
        text=loss_labels, textposition="outside", customdata=loss_labels,
        hovertemplate="%{x}: %{customdata}<extra></extra>",
    ))
    fig_loss.update_yaxes(tickformat=".0%", range=[0, max(max(losses) * 1.25, 0.01)], showgrid=False, fixedrange=True)
    fig_loss.update_xaxes(fixedrange=True)
    ui.plotly_layout(fig_loss, height=245, y_title="Probability of a loss")

    chart_left, chart_right = st.columns(2)
    with chart_left:
        st.markdown("<div class='risk-chart-title'>Potential investment outcomes</div>", unsafe_allow_html=True)
        st.plotly_chart(fig, width="stretch", config=ui.PLOTLY_CONFIG, alt="Range of values of the investment over the horizon")
    with chart_right:
        st.markdown(
            "<div class='risk-chart-title'>Estimated probability of loss by horizon "
            "<span title='These are conditional estimates based on the model assumptions.'>ⓘ</span></div>",
            unsafe_allow_html=True,
        )
        st.plotly_chart(fig_loss, width="stretch", config=ui.PLOTLY_CONFIG, alt="Probability of a loss for each horizon")

    with st.expander("Model details"):
        def change(value):
            """What is left of the amount, said as a gain or a loss."""
            gap = value / AMOUNT - 1
            return f"a loss of {-gap:.1%}" if gap < 0 else f"a gain of {gap:.1%}"

        st.markdown(
            f"The returns are compounded: the log of the value after T years is normal, with the expected return "
            f"**μ = {mu_p:.2%}** and the volatility **σ = {sigma_p:.2%}** per year of your final portfolio (Black-Litterman). "
            f"This is the Gaussian VaR of the course applied to log returns. After {years_text(horizon)}: expected value "
            f"{money(expected)}; in the worst {tail_display} of cases at most {money(bad)} ({change(bad)}, the VaR), "
            f"{money(bad_average)} on average ({change(bad_average)}, the Expected Shortfall). "
            "Real markets have more extreme months than the normal law, so the bad case may be underestimated."
        )
        v = np.sqrt(np.log(1 + (sigma_p / (1 + mu_p)) ** 2) * horizon)                 # volatility of the log value
        a = horizon * np.log(1 + mu_p) - v ** 2 / 2                                     # its mean
        threshold = bad / AMOUNT - 1
        x_values = np.linspace(np.exp(a - 4 * v) - 1, np.exp(a + 4 * v) - 1, 500)       # return over the horizon
        density = norm.pdf(np.log(1 + x_values), a, v) / (1 + x_values)                 # lognormal density of the return
        tail = x_values <= threshold
        fig_risk = go.Figure()
        fig_risk.add_trace(go.Scatter(x=x_values[tail], y=density[tail], mode="lines", fill="tozeroy",
                                      line=dict(color=ui.NEGATIVE, width=1), fillcolor="rgba(240, 143, 166, 0.28)", name=f"Adverse outcomes ({tail_display})", hoverinfo="skip"))
        fig_risk.add_trace(go.Scatter(x=x_values, y=density, mode="lines",
                                      line=dict(color=ui.ACCENT, width=2), name="Distribution of the return", hoverinfo="skip"))
        fig_risk.add_vline(x=threshold, line=dict(color=ui.NEGATIVE, dash="dash"), annotation_text=f"VaR: {threshold:+.1%}", annotation_position="top left")
        fig_risk.update_xaxes(title=f"Return over {years_text(horizon)}", tickformat=".0%", showgrid=False)
        fig_risk.update_yaxes(title="Density", showgrid=False, showticklabels=False)
        ui.plotly_layout(fig_risk, height=260)
        st.plotly_chart(fig_risk, width="stretch", config=ui.PLOTLY_CONFIG, alt="Normal distribution of the return with the VaR")

elif analysis_tab == "Diversification":
    held = weights[weights > 1e-10]                                       # the lines actually held (no excluded or empty line)
    held_covariance = portfolio_saa["S_held"].loc[held.index, held.index]
    diversification_ratio = risk.diversification_ratio(held, held_covariance)
    concentration_index = risk.concentration_index(risk.risk_contributions(held, held_covariance))
    weighted_individual_volatility = float(held @ np.sqrt(np.diag(held_covariance)))
    portfolio_volatility = risk.portfolio_vol(held, held_covariance)

    st.markdown(
        f"""
        <style>
        .diversification-heading {{ margin: -0.25rem 0 0.3rem; }}
        .diversification-heading h2 {{ margin: 0 0 0.1rem; font-size: 1.45rem; line-height: 1.15; }}
        .diversification-heading p {{ color: {ui.MUTED}; margin: 0; line-height: 1.45; }}
        .diversification-grid {{ display: grid; grid-template-columns: 1.22fr 1fr; gap: 1rem; align-items: stretch; margin-top: 0.55rem; }}
        .diversification-card {{ background: {ui.PANEL}; border: 1px solid {ui.LINE}; border-radius: 14px; padding: 1rem 1.15rem; box-sizing: border-box; }}
        .diversification-benefit-card {{ min-height: 284px; }}
        .diversification-side {{ display: grid; grid-template-rows: 1fr 1fr; gap: 1rem; min-height: 284px; }}
        .diversification-card-title {{ color: {ui.TEXT}; font-size: 1.16rem; font-weight: 650; margin-bottom: 0.9rem; }}
        .diversification-stat-label {{ color: {ui.MUTED}; font-size: 0.85rem; margin-top: 0.35rem; }}
        .diversification-stat-value {{ color: {ui.TEXT}; font-size: 2.15rem; font-weight: 700; line-height: 1.05; margin: 0.18rem 0 0.55rem; }}
        .diversification-stat-value.accent {{ color: {ui.ACCENT}; }}
        .diversification-bar-track {{ height: 9px; background: {ui.LINE}; border-radius: 99px; overflow: hidden; }}
        .diversification-bar-fill {{ height: 100%; border-radius: 99px; }}
        .diversification-card-note {{ color: {ui.MUTED}; font-size: 0.78rem; margin-top: 1.05rem; }}
        .diversification-side .diversification-card {{ min-height: 0; display: flex; flex-direction: column; justify-content: center; }}
        .diversification-side .diversification-card-title {{ text-transform: uppercase; letter-spacing: 0.03em; font-size: 0.82rem; color: {ui.MUTED}; margin-bottom: 0.35rem; }}
        .diversification-side .diversification-stat-value {{ font-size: 2.1rem; margin: 0.1rem 0 0.45rem; }}
        .diversification-card-explanation {{ color: {ui.MUTED}; font-size: 0.84rem; line-height: 1.35; }}
        .concentration-scale {{ margin-top: 0.28rem; }}
        .concentration-track {{ position: relative; height: 8px; background: linear-gradient(90deg, {ui.ACCENT}, {ui.NEGATIVE}); border-radius: 99px; }}
        .concentration-marker {{ position: absolute; top: 50%; width: 14px; height: 14px; transform: translate(-50%, -50%); border-radius: 50%; background: {ui.TEXT}; border: 3px solid {ui.ACCENT}; box-shadow: 0 0 0 2px {ui.PANEL}; }}
        .concentration-labels {{ display: flex; justify-content: space-between; color: {ui.MUTED}; font-size: 0.68rem; margin-top: 0.35rem; }}
        @media (max-width: 800px) {{ .diversification-grid {{ grid-template-columns: 1fr; }} .diversification-side {{ min-height: 0; }} }}
        </style>
        <div class="diversification-heading">
          <h2>The power of diversification.</h2>
          <p>If all your investments moved perfectly together, your portfolio would have a volatility of
          <b>{weighted_individual_volatility:.1%}</b>. Thanks to diversification, it is
          <b>{portfolio_volatility:.1%}</b>, a reduction of <b>{1 - portfolio_volatility / weighted_individual_volatility:.0%}</b>.
          On {money(AMOUNT)} invested, this corresponds to an annual standard deviation of
          <b>{money(AMOUNT * portfolio_volatility)}</b> instead of <b>{money(AMOUNT * weighted_individual_volatility)}</b>.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    scale_max = max(weighted_individual_volatility, portfolio_volatility, 1e-12)
    bar_rows = []
    for label, value, color, accent in [
        ("Without diversification", weighted_individual_volatility, ui.MUTED, ""),
        ("Your portfolio", portfolio_volatility, ui.ACCENT, "accent"),
    ]:
        bar_rows.append(
            f"<div class='diversification-stat-label'>{label}</div>"
            f"<div class='diversification-stat-value {accent}'>{value:.1%}</div>"
            f"<div class='diversification-bar-track'><div class='diversification-bar-fill' style='width:{100 * value / scale_max:.1f}%;background:{color};'></div></div>"
        )
    left_card = (
        "<div class='diversification-card diversification-benefit-card'>"
        "<div class='diversification-card-title'>Diversification benefit</div>"
        + "".join(bar_rows)
        + "<div class='diversification-card-note'>Annualised portfolio volatility</div></div>"
    )
    if pd.isna(concentration_index):
        concentration_display = "N/A"
        concentration_help = "Not shown: one line lowers the risk of the portfolio (negative risk contribution)."
        concentration_content = (
            f"<div class='diversification-stat-value'>{concentration_display}</div>"
            "<div class='diversification-card-explanation'>N/A when relative risk contributions are not a valid probability distribution.</div>"
        )
    else:
        concentration_display = f"{concentration_index:.2f}"
        concentration_help = "0 means equal risk contributions; 1 means risk is fully concentrated in one asset."
        marker_position = 100 * max(0.0, min(1.0, float(concentration_index)))
        concentration_content = (
            f"<div class='diversification-stat-value'>{concentration_display}</div>"
            f"<div class='concentration-scale'><div class='concentration-track'>"
            f"<span class='concentration-marker' style='left:{marker_position:.2f}%;'></span></div>"
            "<div class='concentration-labels'><span>Equal risk contributions</span><span>Full risk concentration</span></div></div>"
        )
    right_cards = (
        "<div class='diversification-side'>"
        f"<div class='diversification-card' title='A ratio above 1 indicates a diversification benefit.'>"
        "<div class='diversification-card-title'>Diversification Ratio</div>"
        f"<div class='diversification-stat-value'>{diversification_ratio:.2f}</div>"
        "<div class='diversification-card-explanation'>A ratio above 1 indicates a diversification benefit.</div></div>"
        f"<div class='diversification-card' title='{concentration_help}'>"
        "<div class='diversification-card-title'>Risk Concentration Index (H*)</div>"
        f"{concentration_content}</div></div>"
    )
    benefit_col, indicators_col = st.columns([1.22, 1])
    with benefit_col:
        st.markdown(left_card, unsafe_allow_html=True)
    with indicators_col:
        st.markdown(right_cards, unsafe_allow_html=True)
    st.caption(f"Measured on the {len(held)} lines actually held, with the 11 US sectors kept separate. Annualised volatilities.")

elif analysis_tab == "Stress tests":
    raw_data = saa.load_returns()
    history = saa.portfolio_history(weights, saa.client_returns(raw_data, currency)[0], saa.load_sector_weights())
    one_line = pd.Series({"Portfolio": 1.0})                                     # the portfolio as one line, for risk.py
    stress_results = risk.stress_test(one_line, history.to_frame("Portfolio"), STRESS_EPISODES)
    recovery = {label: risk.recovery_months(one_line, history.to_frame("Portfolio"), *dates) for label, dates in STRESS_EPISODES.items()}
    benchmark_returns, _ = backtest.benchmark_returns(raw_data, currency)
    benchmark_weights = pd.Series({backtest.BENCHMARK_ACWI: BENCHMARK_EQUITY, backtest.BENCHMARK_BOND: 1 - BENCHMARK_EQUITY})
    benchmark_results = risk.stress_test(benchmark_weights, benchmark_returns, STRESS_EPISODES)

    worst = stress_results.idxmin()
    worst_recovery = "not recovered yet" if recovery[worst] is None else (
        "no decline" if recovery[worst] == 0 else f"a recovery period of {recovery[worst]} months"
    )
    st.markdown(
        f"<div class='section-heading'><h2>When markets turn against you.</h2>"
        f"<p>Your worst historical episode was the {worst.lower()}, with a loss of {abs(stress_results[worst]):.0%} "
        f"and {worst_recovery}.</p></div>",
        unsafe_allow_html=True,
    )
    stress_cards = []
    for label in STRESS_EPISODES:
        portfolio_return = stress_results[label]
        portfolio_color = ui.NEGATIVE if portfolio_return < 0 else ui.TEXT
        recovery_display = "Not recovered yet" if recovery[label] is None else (
            "No decline" if recovery[label] == 0 else f"{recovery[label]} months"
        )
        stress_cards.append(
            "<div class='analysis-card stress-card'>"
            f"<div class='stress-card-title'>{label}</div>"
            f"<div class='stress-card-dates'>{STRESS_DESCRIPTIONS[label]}</div>"
            f"<div class='stress-value'>{money(AMOUNT * (1 + portfolio_return))}</div>"
            f"<div class='stress-return' style='color:{portfolio_color};'>{portfolio_return:+.1%}</div>"
            "<div class='stress-divider'></div>"
            f"<div class='stress-label'>Recovery period</div><div class='stress-detail'>{recovery_display}</div>"
            f"<div class='stress-label'>Benchmark ({BENCHMARK_EQUITY:.0%} world equities, {1 - BENCHMARK_EQUITY:.0%} government bonds)</div><div class='stress-detail'>{benchmark_results[label]:+.1%}</div>"
            "</div>"
        )
    st.markdown("<div class='stress-card-grid'>" + "".join(stress_cards) + "</div>", unsafe_allow_html=True)

    fig_stress = go.Figure()
    for name, results, color in [("Your portfolio", stress_results, ui.ACCENT), (BENCHMARK, benchmark_results, "#38BDF8")]:
        fig_stress.add_trace(go.Bar(
            x=results.values, y=list(STRESS_EPISODES), orientation="h", name=name, marker_color=color,
            text=[f"{value:.1%}" for value in results], textposition="outside", hovertemplate="%{y}: %{x:.1%}<extra></extra>",
        ))
    fig_stress.add_vline(x=0.0, line=dict(color=ui.MUTED, dash="dot"))
    fig_stress.update_layout(barmode="group")
    fig_stress.update_xaxes(title="Cumulative return over the episode", tickformat=".0%", showgrid=False, fixedrange=True)
    fig_stress.update_yaxes(showgrid=False, autorange="reversed", fixedrange=True)
    ui.plotly_layout(fig_stress, height=300)
    st.plotly_chart(fig_stress, width="stretch", config=ui.PLOTLY_CONFIG, alt="Losses of the portfolio and of the benchmark in past crises")
    st.caption(
        "Today's final portfolio weights, kept fixed and applied to the monthly returns of each crisis "
        f"in {currency}, with the S&P 500 sector weights of the time inside US Large Cap. The {BENCHMARK} is {BENCHMARK_EQUITY:.0%} MSCI ACWI and {1 - BENCHMARK_EQUITY:.0%} government "
        "bonds 7-10Y. A historical illustration, not a forecast."
    )

elif analysis_tab == "Backtest":
    saa_result, benchmark_result, cash_returns, benchmark_cash_returns, parameters = get_backtest_results(currency, profile, ui.exclusions())
    strategies = {"Your SAA": saa_result, BENCHMARK: benchmark_result}
    wealth = pd.DataFrame({name: AMOUNT * (1 + result["net_return"]).cumprod() for name, result in strategies.items()})
    wealth.index = wealth.index.to_timestamp(how="end").normalize()
    wealth = pd.concat([pd.DataFrame(AMOUNT, index=[wealth.index[0] - pd.offsets.MonthEnd(1)], columns=wealth.columns), wealth])
    drawdowns = {name: risk.max_drawdown(result["net_return"]) for name, result in strategies.items()}
    final = wealth.iloc[-1]
    start = saa_result.index[0].strftime("%B %Y")

    st.markdown(
        f"<div class='section-heading'><h2>Put your strategy to the test.</h2>"
        f"<p>{money(AMOUNT)} invested in {start} with the method of your profile would be worth "
        f"<b>{money(final['Your SAA'])}</b> today, compared with <b>{money(final[BENCHMARK])}</b> for the {BENCHMARK}.</p></div>",
        unsafe_allow_html=True,
    )
    backtest_cards = []
    for name in strategies:
        color = ui.ACCENT if name == "Your SAA" else "#38BDF8"
        backtest_cards.append(
            "<div class='analysis-card backtest-card'>"
            f"<div class='backtest-card-title' style='color:{color};'>{name.upper()}</div>"
            f"<div class='backtest-final-value'>{money(final[name])}</div>"
            f"<div class='backtest-card-row'><span>Total return</span><strong>{final[name] / AMOUNT - 1:+.0%}</strong></div>"
            f"<div class='backtest-card-row'><span>Maximum drawdown</span><strong style='color:{ui.NEGATIVE};'>{drawdowns[name]:.0%}</strong></div>"
            "</div>"
        )
    st.markdown("<div class='backtest-card-grid'>" + "".join(backtest_cards) + "</div>", unsafe_allow_html=True)

    fig = go.Figure()
    for name, color in zip(strategies, [ui.ACCENT, "#38BDF8"]):
        fig.add_trace(go.Scatter(x=wealth.index, y=wealth[name], mode="lines", name=name, line=dict(color=color, width=2),
                                 text=[None] * (len(wealth) - 1) + [f"{wealth[name].iloc[-1]:,.0f} {currency}"],
                                 textposition="middle right", cliponaxis=False,
                                 hovertemplate="%{y:,.0f} " + currency + "<extra></extra>"))
    fig.update_layout(hovermode="x unified", showlegend=True)
    fig.update_xaxes(showgrid=False, fixedrange=True)
    fig.update_yaxes(tickformat=",.0f", fixedrange=True)
    ui.plotly_layout(fig, height=285, y_title=f"Value of {money(AMOUNT)}")
    st.plotly_chart(fig, width="stretch", config=ui.PLOTLY_CONFIG, alt="Value of the investment in the backtest")

    def metrics(result, cash_series):
        values = backtest.performance_metrics(result["net_return"], cash_series.loc[result.index])
        return {
            "Annualised return": values["annualised return"],
            "Annualised volatility": values["realised vol"],
            "Sharpe ratio": values["Sharpe"],
            "Maximum drawdown": values["max drawdown"],
            "Average monthly turnover": result["turnover"].mean(),
        }

    comparison = pd.DataFrame({"Your SAA": metrics(saa_result, cash_returns), BENCHMARK: metrics(benchmark_result, benchmark_cash_returns)})
    percentage_rows = ["Annualised return", "Annualised volatility", "Maximum drawdown", "Average monthly turnover"]
    comparison_display = comparison.copy().astype(object)
    comparison_display.loc[percentage_rows] = comparison.loc[percentage_rows].map(lambda value: f"{value:.2%}")
    comparison_display.loc["Sharpe ratio"] = comparison.loc["Sharpe ratio"].map(lambda value: f"{value:.2f}")
    with st.expander("Detailed performance metrics"):
        st.dataframe(comparison_display, width="stretch")
    st.caption(
        f"Rolling backtest from {saa_result.index[0]} to {saa_result.index[-1]}: on each date the SAA is rebuilt from the "
        f"{parameters['window_months']} previous months only, and rebalanced every {parameters['rebalance_every_months']} "
        f"months; transaction costs of {parameters['cost_rate']:.2%} of the amount traded. Your own views are not in it: "
        f"you did not hold them in the past. The {BENCHMARK} holds {BENCHMARK_EQUITY:.0%} MSCI ACWI and "
        f"{1 - BENCHMARK_EQUITY:.0%} government bonds 7-10Y in {currency}; its past volatility is close to the one of your SAA. "
        "The SAA is not built to beat a benchmark but to keep the risk you chose."
    )

else:
    st.markdown(
        f"""
        <style>
        .currency-heading {{ margin: -0.25rem 0 0.3rem; }}
        .currency-heading h2 {{ margin: 0 0 0.1rem; font-size: 1.45rem; line-height: 1.15; }}
        .currency-heading p {{ color: {ui.MUTED}; margin: 0; line-height: 1.4; }}
        .currency-grid {{ display: grid; grid-template-columns: 0.43fr 1fr; gap: 1rem; align-items: stretch; margin-top: 0.55rem; }}
        .currency-card {{ background: {ui.PANEL}; border: 1px solid {ui.LINE}; border-radius: 14px; padding: 1rem 1.15rem; box-sizing: border-box; }}
        .currency-card-title {{ color: {ui.TEXT}; font-size: 1.12rem; font-weight: 650; margin-bottom: 0.65rem; }}
        .currency-card-label {{ color: {ui.MUTED}; font-size: 0.82rem; text-transform: uppercase; letter-spacing: 0.03em; }}
        .currency-exposure-value {{ color: {ui.ACCENT}; font-size: 2.45rem; font-weight: 700; line-height: 1.05; margin: 0.3rem 0 0.7rem; }}
        .currency-exposure-track {{ height: 9px; background: {ui.LINE}; border-radius: 99px; overflow: hidden; margin-bottom: 0.65rem; }}
        .currency-exposure-fill {{ height: 100%; background: {ui.ACCENT}; border-radius: 99px; }}
        .currency-card-note {{ color: {ui.MUTED}; font-size: 0.8rem; line-height: 1.35; }}
        .currency-comparison {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1.2rem; }}
        .currency-comparison-column {{ min-width: 0; }}
        .currency-comparison-column.current {{ border-left: 3px solid {ui.ACCENT}; padding-left: 0.75rem; }}
        .currency-comparison-column.hedged {{ border-left: 3px solid #38BDF8; padding-left: 0.75rem; }}
        .currency-comparison-title {{ font-size: 0.95rem; font-weight: 650; margin-bottom: 0.7rem; }}
        .currency-comparison-title.current {{ color: {ui.ACCENT}; }}
        .currency-comparison-title.hedged {{ color: #38BDF8; }}
        .currency-metric-label {{ color: {ui.MUTED}; font-size: 0.79rem; margin-top: 0.35rem; }}
        .currency-metric-value {{ color: {ui.TEXT}; font-size: 1.72rem; font-weight: 700; line-height: 1.05; margin: 0.12rem 0 0.52rem; }}
        .currency-chart-title {{ color: {ui.TEXT}; font-size: 1.12rem; font-weight: 650; margin: 0.85rem 0 -0.2rem; }}
        .currency-conclusion {{ color: {ui.MUTED}; border-left: 3px solid {ui.ACCENT}; padding-left: 0.75rem; margin-top: 0.45rem; font-size: 0.86rem; }}
        .currency-methodology {{ color: {ui.MUTED}; font-size: 0.76rem; line-height: 1.35; margin-top: 0.35rem; }}
        @media (max-width: 800px) {{ .currency-grid {{ grid-template-columns: 1fr; }} .currency-comparison {{ gap: 0.75rem; }} }}
        </style>
        <div class="currency-heading">
          <h2>How currency affects your portfolio.</h2>
          <p>Understand how exchange rate movements have affected your portfolio's historical performance in {currency}.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if currency == "USD":
        st.markdown(
            "<div class='currency-card' style='margin-top:.55rem;'>"
            "<div class='currency-card-title'>USD reference currency</div>"
            "<div class='currency-card-note'>Your reference currency is the dollar and every portfolio line is already measured in dollars. There is no separate currency effect to show.</div></div>",
            unsafe_allow_html=True,
        )
        st.stop()
    raw_data = saa.load_returns()
    sector_weights = saa.load_sector_weights()                                    # the S&P 500 of the time, as on the Portfolio page
    as_built = saa.portfolio_history(weights, saa.client_returns(raw_data, currency)[0], sector_weights)
    hedged = saa.portfolio_history(weights, saa.client_returns(raw_data, currency, hedge_all=True)[0], sector_weights)
    in_own_currency = weights[[saa.LOCAL_BONDS[currency], saa.HEDGED_LINE]].sum()   # local bonds and hedged Treasuries
    exposed = 1 - in_own_currency
    vol = {"As built": as_built.std() * np.sqrt(12), "Fully hedged": hedged.std() * np.sqrt(12)}
    ret = {"As built": 12 * as_built.mean(), "Fully hedged": 12 * hedged.mean()}

    exposure_card = (
        "<div class='currency-card'>"
        "<div class='currency-card-label'>Foreign currency exposure</div>"
        f"<div class='currency-exposure-value'>{exposed:.0%}</div>"
        f"<div class='currency-exposure-track'><div class='currency-exposure-fill' style='width:{100 * exposed:.1f}%;'></div></div>"
        f"<div class='currency-card-note' title='Everything except your {saa.LOCAL_BONDS[currency]} and the hedged US Treasuries is in foreign currencies.'>Of your portfolio is in foreign currencies, mostly the US dollar.</div>"
        "</div>"
    )

    comparison_card = (
        "<div class='currency-card'>"
        "<div class='currency-card-title'>Impact of currency hedging</div>"
        "<div class='currency-comparison'>"
        "<div class='currency-comparison-column current'><div class='currency-comparison-title current'>Current portfolio</div>"
        f"<div class='currency-metric-label'>Annualised return</div><div class='currency-metric-value'>{ret['As built']:.1%}</div>"
        f"<div class='currency-metric-label'>Annualised volatility</div><div class='currency-metric-value'>{vol['As built']:.1%}</div></div>"
        "<div class='currency-comparison-column hedged'><div class='currency-comparison-title hedged'>Fully hedged</div>"
        f"<div class='currency-metric-label'>Annualised return</div><div class='currency-metric-value'>{ret['Fully hedged']:.1%}</div>"
        f"<div class='currency-metric-label'>Annualised volatility</div><div class='currency-metric-value'>{vol['Fully hedged']:.1%}</div></div>"
        "</div></div>"
    )
    cards_left, cards_right = st.columns([0.43, 1])
    with cards_left:
        st.markdown(exposure_card, unsafe_allow_html=True)
    with cards_right:
        st.markdown(comparison_card, unsafe_allow_html=True)

    wealth = pd.DataFrame({"Current portfolio": AMOUNT * (1 + as_built).cumprod(), "Fully hedged": AMOUNT * (1 + hedged).cumprod()})
    wealth.index = wealth.index.to_timestamp(how="end").normalize()
    fig = go.Figure()
    for name, color in [("Current portfolio", ui.ACCENT), ("Fully hedged", "#38BDF8")]:
        fig.add_trace(go.Scatter(x=wealth.index, y=wealth[name], mode="lines", name=name, line=dict(color=color, width=2),
                                 text=[None] * (len(wealth) - 1) + [f"≈{wealth[name].iloc[-1]:,.0f} {currency}"],
                                 textposition="middle right", cliponaxis=False,
                                 hovertemplate="%{y:,.0f} " + currency + "<extra></extra>"))
    fig.update_layout(hovermode="x unified", showlegend=True)
    fig.update_xaxes(showgrid=False, fixedrange=True)
    fig.update_yaxes(tickformat=",.0f", fixedrange=True)
    ui.plotly_layout(fig, height=275, y_title=f"Value of {money(AMOUNT)}")
    st.markdown(f"<div class='currency-chart-title'>Historical growth of {money(AMOUNT)}</div>", unsafe_allow_html=True)
    st.plotly_chart(fig, width="stretch", config=ui.PLOTLY_CONFIG, alt="Value of the portfolio as built and fully hedged")

    return_effect = ret["As built"] - ret["Fully hedged"]
    volatility_effect = vol["As built"] - vol["Fully hedged"]
    if abs(return_effect) < 1e-12:
        return_phrase = "had little effect on your portfolio's return"
    elif return_effect < 0:
        return_phrase = "reduced your portfolio's return"
    else:
        return_phrase = "increased your portfolio's return"
    if abs(volatility_effect) < 1e-12:
        volatility_phrase = "had little effect on its volatility"
    elif volatility_effect < 0:
        volatility_phrase = "reduced its volatility"
    else:
        volatility_phrase = "increased its volatility"
    st.markdown(
        f"<div class='currency-conclusion'>Over the historical period, USD exposure {return_phrase} and {volatility_phrase}.</div>",
        unsafe_allow_html=True,
    )
    st.caption(
        f"Today's weights applied to the monthly returns since {as_built.index[0]}, with the S&P 500 sector weights of the time (not a backtest). Hedging a line in "
        f"dollars for one month earns the gap between the {currency} and the dollar short rates (covered interest parity). "
        "Our foreign markets are measured in dollars, so this removes the risk of the dollar, not the one of the euro or "
        "the yen inside them."
    )
