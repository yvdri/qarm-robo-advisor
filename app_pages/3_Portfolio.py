"""Page 3 - your portfolio: the strategic allocation moved by your views, then how it behaved. Interface only: read inputs, call ``src/``, display."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import ui
from src import saa

ui.page_label("3 · Your portfolio")

if "profile" not in st.session_state:   # questionnaire not filled yet
    st.info("Start with the questionnaire: your portfolio depends on your profile.")
    if st.button("Go to the questionnaire →", type="primary"):
        st.switch_page("app_pages/1_Profile.py")
    st.stop()

profile = st.session_state["profile"]
currency = st.session_state["currency"]
res = ui.get_saa(currency)
stats = res["stats"].loc[profile]
views = ui.client_views(res)
taa = ui.get_taa(currency, profile, tuple(views))                  # without views, it is the SAA itself
has_views = any(view.confidence > 0 for view in views)

# ---- Your portfolio: the SAA, moved by your views -----------------------------------------------
st.subheader(f"{profile} portfolio in {currency}")
if has_views:
    st.caption("Your strategic allocation (SAA) moved by your views. Change the views on the **Views** page, "
               "the profile or the currency on the **Profile** page.")
    ui.views_effect(taa, profile)                                  # expected return, tracking error, information ratio, volatility, alert 3
else:
    st.caption("Your strategic allocation (SAA), built by risk budgeting. Your views, if you add some, move it a little. "
               "Change the profile or the currency on the **Profile** page.")
    if st.button("Add my views →"):
        st.switch_page("app_pages/2_Views.py")

# ---- Holdings: one chart, the SAA and what the views change ---------------------------------------
def with_cash(weights, cash):
    """The weights of the markets, with the cash as the first row."""
    return 100 * pd.concat([pd.Series({"Cash": cash}), weights])


holdings = pd.DataFrame({
    "Class": res["line_class"].reindex(["Cash"] + list(taa["weights"].index)),
    "SAA": with_cash(taa["weights"]["SAA"], taa["cash"]["SAA"]),
    "With views": with_cash(taa["weights"]["With views"], taa["cash"]["With views"]),
    "Risk, SAA": with_cash(taa["risk"]["SAA"], 0.0),                  # cash has no risk
    "Risk, with views": with_cash(taa["risk"]["With views"], 0.0),
})
shown = holdings[holdings[["SAA", "With views"]].max(axis=1) > 0.05]       # no empty row

st.write("")
st.subheader("Holdings")
st.plotly_chart(ui.weights_chart(shown), width="stretch", config=ui.PLOTLY_CONFIG,
                alt="Bars of the weight of each holding: what stays, what your views add and what they remove")
ui.sector_detail(taa)                                              # inside US Large Cap, when a view changes its split

with st.expander("The numbers, line by line"):
    if has_views:
        table = shown.copy()
        table.insert(3, "Change, points", (table["With views"] - table["SAA"]).round(1) + 0.0)      # + 0.0: no "-0.0"
        table = table.rename(columns={"SAA": "Weight, SAA", "With views": "Weight, with views"})
    else:
        table = shown[["Class", "SAA", "Risk, SAA"]].rename(columns={"SAA": "Weight", "Risk, SAA": "Risk contribution"})
    numbers = [name for name in table.columns if name != "Class"]
    table[numbers] = table[numbers].round(1) + 0.0                                              # + 0.0: no "-0.0"
    st.dataframe(table, width="stretch", height=38 + 35 * len(table), alt="Table of the weight and the risk of each holding",
                 column_config={name: st.column_config.NumberColumn(format="%+.1f" if name.startswith("Change") else "%.1f%%")
                                for name in table.columns if name != "Class"})


# ---- Capital and risk by asset class: two donuts ------------------------------------------------
def donut(values, title):
    values = values[values > 0.0005]                           # no empty slice (cash has no risk)
    fig = go.Figure(go.Pie(
        labels=values.index, values=100 * values.values, hole=0.66, sort=False, direction="clockwise",
        marker=dict(colors=[ui.CLASS_COLORS[c] for c in values.index], line=dict(color=ui.BG, width=3)),
        textinfo="none", hovertemplate="%{label}: %{value:.1f}%<extra></extra>",
    ))
    ui.plotly_layout(fig, height=300)
    fig.update_layout(showlegend=False, margin=dict(t=10, b=10, l=10, r=10),
                      annotations=[dict(text=title, showarrow=False, font=dict(size=18, color=ui.TEXT,
                                                                                 family=f"{ui.HEAD_FONT}, sans-serif"))])
    return fig


w = holdings.groupby("Class")["With views"].sum().reindex(["Cash"] + saa.CLASSES, fill_value=0.0) / 100        # by class, with the views
rc = holdings.groupby("Class")["Risk, with views"].sum().reindex(["Cash"] + saa.CLASSES, fill_value=0.0) / 100

st.write("")
st.subheader("Where the capital goes, and where the risk comes from")
st.caption("For the portfolio above, with your views." if has_views else "For your strategic allocation.")
d1, d2, legend = st.columns([2, 2, 2])
d1.plotly_chart(donut(w, "Capital"), width="stretch", config=ui.PLOTLY_CONFIG)
d2.plotly_chart(donut(rc, "Risk"), width="stretch", config=ui.PLOTLY_CONFIG)
rows = "".join(
    f"<div style='display: grid; grid-template-columns: 16px 1fr 64px 64px; gap: 10px; align-items: center; "
    f"padding: 10px 0; border-bottom: 1px solid {ui.LINE};'>"
    f"<span style='width: 12px; height: 12px; border-radius: 50%; background: {ui.CLASS_COLORS[c]};'></span>"
    f"<span>{c}</span>"
    f"<span style='font-family: {ui.HEAD_FONT}, sans-serif; text-align: right;'>{round(100 * w[c])}%</span>"
    f"<span style='font-family: {ui.HEAD_FONT}, sans-serif; text-align: right; color: {ui.MUTED};'>{round(100 * rc[c])}%</span>"
    f"</div>"
    for c in ["Cash"] + saa.CLASSES
)
header = (f"<div style='display: grid; grid-template-columns: 16px 1fr 64px 64px; gap: 10px; padding-bottom: 6px; "
          f"font-family: {ui.HEAD_FONT}, sans-serif; font-size: 0.75rem; color: {ui.MUTED}; letter-spacing: 0.06em;'>"
          f"<span></span><span>CLASS</span><span style='text-align: right;'>CAPITAL</span>"
          f"<span style='text-align: right;'>RISK</span></div>")
legend.markdown(f"<div style='margin-top: 40px;'>{header}{rows}</div>", unsafe_allow_html=True)
st.caption(f"Equity is {100 * w['Equity']:.0f}% of the capital but {100 * rc['Equity']:.0f}% of the risk: "
           "it moves much more than bonds.")

# ---- The SAA in the past: what 100 invested in 2001 would be worth today -----------------------------
st.write("")
st.subheader("How your strategic allocation would have behaved since 2001")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Target volatility", f"{100 * res['target_vol'][profile]:.1f}%")
c2.metric("Volatility since 2001", f"{100 * stats['realised vol']:.1f}%")
c3.metric("Annual return 2001-26", f"{100 * stats['annualised return']:.1f}%")
c4.metric("Max drawdown", f"{100 * stats['max drawdown']:.1f}%")

wealth = 100 * (1 + res["history"][profile]).cumprod()
wealth.index = wealth.index.to_timestamp(how="end").normalize()
start = wealth.index[0] - pd.offsets.MonthEnd(1)
wealth = pd.concat([pd.Series({start: 100.0}), wealth])          # starts at 100 at the end of Oct 2001

fig = go.Figure(go.Scatter(
    x=wealth.index, y=wealth.values, mode="lines", line=dict(color=ui.ACCENT, width=2),
    fill="tozeroy", fillcolor=f"rgba({ui.ACCENT_RGB}, 0.10)",
    hovertemplate=f"%{{x|%b %Y}}<br>%{{y:.0f}} {currency}<extra></extra>",
))
ui.plotly_layout(fig, height=360, y_title=f"Value of 100 {currency}")
fig.update_layout(showlegend=False, hovermode="x")
fig.update_xaxes(range=[wealth.index[0], wealth.index[-1]], fixedrange=True, showgrid=False)
fig.update_yaxes(range=[0.9 * wealth.min(), 1.05 * wealth.max()], fixedrange=True)   # no zoom, no empty space
st.plotly_chart(fig, width="stretch", config=ui.PLOTLY_CONFIG)

final = wealth.iloc[-1]
s1, s2, s3, s4 = st.columns(4)
s1.metric("100 invested in Nov 2001", f"{final:.0f} {currency}")
s2.metric("2008", f"{100 * stats['2008']:.1f}%")
s3.metric("March 2020", f"{100 * stats['March 2020']:.1f}%")
s4.metric("2022", f"{100 * stats['2022']:.1f}%")
st.caption("Your SAA, without your views: today's weights applied to past returns (2001-11 → 2026-10), in the client's currency, "
           "without currency hedging. This is not a backtest: these weights were not known at the time.")
