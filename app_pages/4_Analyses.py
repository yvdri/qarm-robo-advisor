"""Page 4 - analyses. Interface only: read inputs, call ``src/``, display.

Every figure is shown for an investment of 100,000 in the client's currency, with one sentence of conclusion at the top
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

if "profile" not in st.session_state or "currency" not in st.session_state:
    st.info("Start with the questionnaire: your analyses depend on your profile.")
    if st.button("Go to the questionnaire →", type="primary"):
        st.switch_page("app_pages/1_Profile.py")
    st.stop()

profile = st.session_state["profile"]
currency = st.session_state["currency"]

AMOUNT = 100_000                                             # every figure is shown for this amount
HORIZONS = [1, 2, 3, 5, 7, 10, 15, 20]
FIRST_HORIZON = {"In less than 3 years": 2, "In 3 to 7 years": 5, "In more than 7 years": 10}   # answer of the questionnaire
CHANCES = {"1 chance in 20": 0.95, "1 chance in 100": 0.99}  # how bad the "bad case" is (confidence of the VaR)
STRESS_EPISODES = {
    "Global Financial Crisis": ("2007-10", "2009-02"),
    "COVID-19": ("2020-02", "2020-03"),
    "2022 Market Downturn": ("2022-01", "2022-12"),
}
STRESS_DESCRIPTIONS = {
    "Global Financial Crisis": "Oct 2007 to Feb 2009",
    "COVID-19": "Feb 2020 to Mar 2020",
    "2022 Market Downturn": "Jan 2022 to Dec 2022",
}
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
    "<div id='analysis-top'></div><div class='analysis-heading'>"
    "<div class='analysis-eyebrow'>YOUR PORTFOLIO ANALYTICS</div>"
    "<h1>Understand your portfolio.</h1>"
    f"<p>What could happen to {money(AMOUNT)} invested in your portfolio: its risks, its diversification, "
    "the past crises, its history and the effect of the currency.</p>"
    f"<span class='portfolio-meta'>{profile} profile · {currency}</span></div>",
    unsafe_allow_html=True,
)
st.markdown(
    f"""
    <style>
    .analysis-heading {{ margin: -0.55rem 0 0.85rem; }}
    .analysis-eyebrow {{ color: #B59AFF; font-size: 0.72rem; letter-spacing: 0.16em; font-weight: 700; }}
    .analysis-heading h1 {{ margin: 0.2rem 0 0.2rem; }}
    .analysis-heading p {{ color: #AAA0BD; margin: 0; }}
    .analysis-takeaway {{ background: {ui.PANEL}; border: 1px solid {ui.LINE}; border-left: 4px solid {ui.ACCENT};
        border-radius: 14px; padding: 0.9rem 1.1rem; margin: 0.4rem 0 1rem; line-height: 1.55; }}
    .analysis-takeaway b {{ color: {ui.TEXT}; }}
    [data-testid="stMetric"] {{ min-height: 112px; }}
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
    st.subheader("What could happen to your money.")
    controls = st.columns(2)
    horizon = controls[0].select_slider(
        "Investment horizon", options=HORIZONS, value=FIRST_HORIZON.get(st.session_state.get("answers", {}).get("horizon"), 5),
        format_func=years_text, key="risk_years",
        help="Starts at the horizon you gave in the questionnaire.",
    )
    chance = controls[1].radio("Bad case", list(CHANCES), horizontal=True, key="risk_chance",
                               help="How unlikely the bad case is: 1 chance in 20 is the 95% Value at Risk, 1 in 100 the 99% one.")
    alpha = CHANCES[chance]

    expected = AMOUNT * (1 + mu_p * horizon)
    bad = AMOUNT * (1 - risk.gaussian_var(mu_p, sigma_p, horizon, alpha))         # the VaR, as what is left
    bad_average = AMOUNT * (1 - risk.gaussian_es(mu_p, sigma_p, horizon, alpha))  # the ES, as what is left
    loss = risk.loss_probability(mu_p, sigma_p, horizon)
    takeaway(
        f"Invest {money(AMOUNT)} for {years_text(horizon)}: you can expect about <b>{money(expected)}</b>. "
        f"In a bad case ({chance}) you would have <b>{money(bad)}</b> or less, and {money(bad_average)} on average "
        f"in those cases. The probability of ending below {money(AMOUNT)} is <b>{loss:.0%}</b>."
    )

    cards = st.columns(4)
    cards[0].metric("Expected value", money(expected), help="Your amount plus the expected return of your final portfolio over the horizon.")
    cards[1].metric("Bad case", money(bad), help=f"Value at Risk: {chance}, you end with less than this.")
    cards[2].metric("Average of the bad cases", money(bad_average), help="Expected Shortfall: what you would have on average when the bad case happens.")
    cards[3].metric("Probability of a loss", f"{loss:.0%}", help=f"Probability of ending below {money(AMOUNT)}.")

    # the range of outcomes, year by year: the same normal law as the VaR, with mean mu t and volatility sigma sqrt(t)
    t = np.linspace(0, horizon, 121)
    z = norm.ppf(alpha)
    median = AMOUNT * (1 + mu_p * t)
    low = AMOUNT * (1 + mu_p * t - z * sigma_p * np.sqrt(t))
    high = AMOUNT * (1 + mu_p * t + z * sigma_p * np.sqrt(t))
    hover = "%{y:,.0f} " + currency + "<extra></extra>"
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t, y=high, mode="lines", line=dict(color=ui.ADDED, width=1), name=f"Good case ({chance})", hovertemplate=hover))
    fig.add_trace(go.Scatter(x=t, y=low, mode="lines", line=dict(color=ui.NEGATIVE, width=1), fill="tonexty",
                             fillcolor=f"rgba({ui.ACCENT_RGB}, 0.18)", name=f"Bad case ({chance})", hovertemplate=hover))
    fig.add_trace(go.Scatter(x=t, y=median, mode="lines", line=dict(color=ui.ACCENT, width=3), name="Expected", hovertemplate=hover))
    fig.add_hline(y=AMOUNT, line=dict(color=ui.MUTED, dash="dot"), annotation_text=f"Invested: {money(AMOUNT)}", annotation_position="bottom right")
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(title="Years", showgrid=False, fixedrange=True)
    fig.update_yaxes(tickformat=",.0f", fixedrange=True)
    ui.plotly_layout(fig, height=340, y_title=f"Value ({currency})")
    st.plotly_chart(fig, width="stretch", config=ui.PLOTLY_CONFIG, alt="Range of values of the investment over the horizon")

    st.markdown("**The longer you stay invested, the less likely a loss.**")
    losses = [risk.loss_probability(mu_p, sigma_p, years) for years in HORIZONS]
    fig_loss = go.Figure(go.Bar(
        x=[years_text(years) for years in HORIZONS], y=losses,
        marker_color=[ui.ACCENT if years == horizon else ui.KEPT for years in HORIZONS],
        text=[f"{value:.0%}" for value in losses], textposition="outside",
        hovertemplate="%{x}: %{y:.0%}<extra></extra>",
    ))
    fig_loss.update_yaxes(tickformat=".0%", range=[0, max(losses) * 1.25], showgrid=False, fixedrange=True)
    fig_loss.update_xaxes(fixedrange=True)
    ui.plotly_layout(fig_loss, height=240, y_title="Probability of a loss")
    st.plotly_chart(fig_loss, width="stretch", config=ui.PLOTLY_CONFIG, alt="Probability of a loss for each horizon")

    with st.expander("Model details"):
        st.markdown(
            f"Returns are assumed normal (LN6), with the expected return of your final portfolio "
            f"(Black-Litterman) **μ = {mu_p:.2%}** and its volatility **σ = {sigma_p:.2%}** per year. "
            f"Over T years the mean is μT and the volatility σ√T, without compounding. "
            f"Value at Risk = −μT + z σ√T = **{1 - bad / AMOUNT:.2%}**, Expected Shortfall = **{1 - bad_average / AMOUNT:.2%}**. "
            "Real markets have more extreme months than the normal law, so the bad case may be underestimated."
        )
        mu_horizon, sigma_horizon = mu_p * horizon, sigma_p * np.sqrt(horizon)
        threshold = mu_horizon - z * sigma_horizon
        x_values = np.linspace(mu_horizon - 4 * sigma_horizon, mu_horizon + 4 * sigma_horizon, 500)
        tail = x_values[x_values <= threshold]
        fig_risk = go.Figure()
        fig_risk.add_trace(go.Scatter(x=tail, y=norm.pdf(tail, mu_horizon, sigma_horizon), mode="lines", fill="tozeroy",
                                      line=dict(color=ui.NEGATIVE, width=1), fillcolor="rgba(240, 143, 166, 0.28)", name="Bad cases", hoverinfo="skip"))
        fig_risk.add_trace(go.Scatter(x=x_values, y=norm.pdf(x_values, mu_horizon, sigma_horizon), mode="lines",
                                      line=dict(color=ui.ACCENT, width=2), name="Normal distribution", hoverinfo="skip"))
        fig_risk.add_vline(x=threshold, line=dict(color=ui.NEGATIVE, dash="dash"), annotation_text=f"VaR: {threshold:.1%}", annotation_position="top left")
        fig_risk.update_xaxes(title=f"Return over {years_text(horizon)}", tickformat=".0%", showgrid=False)
        fig_risk.update_yaxes(title="Density", showgrid=False, showticklabels=False)
        ui.plotly_layout(fig_risk, height=260)
        st.plotly_chart(fig_risk, width="stretch", config=ui.PLOTLY_CONFIG, alt="Normal distribution of the return with the VaR")

elif analysis_tab == "Diversification":
    st.subheader("See how diversification works.")
    held = weights[weights > 1e-10]                                       # the lines actually held (no excluded or empty line)
    held_covariance = portfolio_saa["S_held"].loc[held.index, held.index]
    diversification_ratio = risk.diversification_ratio(held, held_covariance)
    concentration_index = risk.concentration_index(risk.risk_contributions(held, held_covariance))
    weighted_individual_volatility = float(held @ np.sqrt(np.diag(held_covariance)))
    portfolio_volatility = risk.portfolio_vol(held, held_covariance)
    takeaway(
        f"If all your markets moved together, your portfolio would have a volatility of "
        f"{weighted_individual_volatility:.1%}. Because they do not, it is <b>{portfolio_volatility:.1%}</b>: "
        f"diversification removes <b>{1 - portfolio_volatility / weighted_individual_volatility:.0%}</b> of the risk. "
        f"On {money(AMOUNT)}, a typical yearly swing is {money(AMOUNT * portfolio_volatility)} "
        f"instead of {money(AMOUNT * weighted_individual_volatility)}."
    )
    cards = st.columns(2)
    cards[0].metric("Diversification ratio", f"{diversification_ratio:.2f}", help="A value above 1 means diversification lowers portfolio volatility relative to weighted individual volatilities.")
    if pd.isna(concentration_index):
        concentration_display = "N/A"
        concentration_help = "Unavailable because relative risk contributions are not a non-negative probability distribution."
    else:
        concentration_display = f"{concentration_index:.2f}"
        concentration_help = "0 means equal risk contributions; 1 means risk is fully concentrated in one asset."
    cards[1].metric("Risk concentration index H*", concentration_display, help=concentration_help)

    scale_max = max(weighted_individual_volatility, portfolio_volatility, 1e-12)
    for label, value, color in [
        ("If everything moved together", weighted_individual_volatility, ui.MUTED),
        ("Your portfolio", portfolio_volatility, ui.ACCENT),
    ]:
        st.markdown(
            f"<div style='display:flex;align-items:center;gap:.7rem;margin:.55rem 0;'>"
            f"<span style='width:190px;font-size:.82rem;color:#AAA0BD'>{label}</span>"
            f"<span style='flex:1;height:10px;background:#302440;border-radius:99px;overflow:hidden;'>"
            f"<span style='display:block;width:{100 * value / scale_max:.1f}%;height:100%;background:{color};border-radius:99px;'></span></span>"
            f"<strong style='width:58px;text-align:right'>{value:.2%}</strong></div>",
            unsafe_allow_html=True,
        )
    st.caption(f"Measured on the {len(held)} lines actually held, with the 11 US sectors kept separate. Annualised volatilities.")

elif analysis_tab == "Stress tests":
    st.subheader("When markets turn against you.")
    raw_data = saa.load_returns()
    stress_returns = saa.client_returns(raw_data, currency)[0]
    stress_results = risk.stress_test(weights, stress_returns, STRESS_EPISODES)
    recovery = {label: risk.recovery_months(weights, stress_returns, *dates) for label, dates in STRESS_EPISODES.items()}
    benchmark_returns, _ = backtest.benchmark_returns(raw_data, currency)
    benchmark_weights = pd.Series({backtest.BENCHMARK_ACWI: BENCHMARK_EQUITY, backtest.BENCHMARK_BOND: 1 - BENCHMARK_EQUITY})
    benchmark_results = risk.stress_test(benchmark_weights, benchmark_returns, STRESS_EPISODES)

    worst = stress_results.idxmin()
    takeaway(
        f"Your worst episode: {worst} ({STRESS_DESCRIPTIONS[worst]}). {money(AMOUNT)} would have fallen to "
        f"<b>{money(AMOUNT * (1 + stress_results[worst]))}</b> ({stress_results[worst]:.0%}), against "
        f"{money(AMOUNT * (1 + benchmark_results[worst]))} for the {BENCHMARK} of your profile, and {months_text(recovery[worst])}."
    )
    indicators = st.columns(3)
    for column, label in zip(indicators, STRESS_EPISODES):
        column.metric(label, money(AMOUNT * (1 + stress_results[label])), delta=f"{stress_results[label]:.1%}")
        column.caption(f"{STRESS_DESCRIPTIONS[label]}. {months_text(recovery[label])[0].upper() + months_text(recovery[label])[1:]}. {BENCHMARK}: {benchmark_results[label]:.1%}.")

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
        f"in {currency}. The {BENCHMARK} is {BENCHMARK_EQUITY:.0%} MSCI ACWI and {1 - BENCHMARK_EQUITY:.0%} government "
        "bonds 7-10Y. A historical illustration, not a forecast."
    )

elif analysis_tab == "Backtest":
    st.subheader("Put your strategy to the test.")
    saa_result, benchmark_result, cash_returns, benchmark_cash_returns, parameters = get_backtest_results(currency, profile, ui.exclusions())
    strategies = {"Your SAA": saa_result, BENCHMARK: benchmark_result}
    wealth = pd.DataFrame({name: AMOUNT * (1 + result["net_return"]).cumprod() for name, result in strategies.items()})
    wealth.index = wealth.index.to_timestamp(how="end").normalize()
    wealth = pd.concat([pd.DataFrame(AMOUNT, index=[wealth.index[0] - pd.offsets.MonthEnd(1)], columns=wealth.columns), wealth])
    drawdowns = {name: risk.max_drawdown(result["net_return"]) for name, result in strategies.items()}
    final = wealth.iloc[-1]
    start = saa_result.index[0].strftime("%B %Y")

    takeaway(
        f"{money(AMOUNT)} invested in {start} with the method of your profile would be worth <b>{money(final['Your SAA'])}</b> "
        f"today, against {money(final[BENCHMARK])} with the {BENCHMARK}, a benchmark with about the same risk. "
        f"Worst fall on the way: <b>{drawdowns['Your SAA']:.0%}</b> against {drawdowns[BENCHMARK]:.0%}."
    )
    cards = st.columns(2)
    for column, name in zip(cards, strategies):
        column.metric(name, money(final[name]), delta=f"{final[name] / AMOUNT - 1:.0%} in total")
        column.caption(f"Worst fall: {drawdowns[name]:.0%}")

    fig = go.Figure()
    for name, color in zip(strategies, [ui.ACCENT, "#38BDF8"]):
        fig.add_trace(go.Scatter(x=wealth.index, y=wealth[name], mode="lines", name=name, line=dict(color=color, width=2),
                                 hovertemplate="%{y:,.0f} " + currency))
    fig.update_layout(hovermode="x unified", showlegend=True)
    fig.update_xaxes(showgrid=False, fixedrange=True)
    fig.update_yaxes(tickformat=",.0f", fixedrange=True)
    ui.plotly_layout(fig, height=330, y_title=f"Value of {money(AMOUNT)}")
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
    with st.expander("All the figures"):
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
    st.subheader("What the currency changes.")
    if currency == "USD":
        takeaway("Your reference currency is the dollar, and every line of the portfolio is in dollars: there is no "
                 "currency effect to show.")
        st.stop()
    raw_data = saa.load_returns()
    as_built = saa.client_returns(raw_data, currency)[0][weights.index] @ weights
    hedged = saa.client_returns(raw_data, currency, hedge_all=True)[0][weights.index] @ weights
    in_own_currency = weights[[saa.LOCAL_BONDS[currency], saa.HEDGED_LINE]].sum()   # local bonds and hedged Treasuries
    exposed = 1 - in_own_currency
    vol = {"As built": as_built.std() * np.sqrt(12), "Fully hedged": hedged.std() * np.sqrt(12)}
    ret = {"As built": 12 * as_built.mean(), "Fully hedged": 12 * hedged.mean()}

    takeaway(
        f"<b>{exposed:.0%}</b> of your portfolio is exposed to the dollar: everything except your {saa.LOCAL_BONDS[currency]} "
        f"and the hedged US Treasuries. Since 2001 the dollar changed the volatility of your portfolio from "
        f"{vol['Fully hedged']:.1%} (fully hedged) to <b>{vol['As built']:.1%}</b> (as built), and its return from "
        f"{ret['Fully hedged']:.1%} to <b>{ret['As built']:.1%}</b> a year."
    )
    cards = st.columns(3)
    cards[0].metric("Exposed to the dollar", f"{exposed:.0%}", help=f"Share of the portfolio whose value in {currency} moves with the dollar.")
    cards[1].metric("Volatility, as built", f"{vol['As built']:.1%}", f"{100 * (vol['As built'] - vol['Fully hedged']):+.1f} pts vs fully hedged",
                    delta_color="off", delta_arrow="off")
    cards[2].metric("Return per year, as built", f"{ret['As built']:.1%}", f"{100 * (ret['As built'] - ret['Fully hedged']):+.1f} pts vs fully hedged",
                    delta_color="off", delta_arrow="off")

    wealth = pd.DataFrame({"As built": AMOUNT * (1 + as_built).cumprod(), "Fully hedged": AMOUNT * (1 + hedged).cumprod()})
    wealth.index = wealth.index.to_timestamp(how="end").normalize()
    fig = go.Figure()
    for name, color in [("As built", ui.ACCENT), ("Fully hedged", "#38BDF8")]:
        fig.add_trace(go.Scatter(x=wealth.index, y=wealth[name], mode="lines", name=name, line=dict(color=color, width=2),
                                 hovertemplate="%{y:,.0f} " + currency))
    fig.update_layout(hovermode="x unified", showlegend=True)
    fig.update_xaxes(showgrid=False, fixedrange=True)
    fig.update_yaxes(tickformat=",.0f", fixedrange=True)
    ui.plotly_layout(fig, height=330, y_title=f"Value of {money(AMOUNT)}")
    st.plotly_chart(fig, width="stretch", config=ui.PLOTLY_CONFIG, alt="Value of the portfolio as built and fully hedged")
    st.caption(
        f"Today's weights applied to the monthly returns since {as_built.index[0]} (not a backtest). Hedging a line in "
        f"dollars for one month earns the gap between the {currency} and the dollar short rates (covered interest parity). "
        "Our foreign markets are measured in dollars, so this removes the risk of the dollar, not the one of the euro or "
        "the yen inside them."
    )
