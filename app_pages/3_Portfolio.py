"""Page 3 - recommended portfolio. Interface only: read inputs, call ``src/``, display."""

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
w = res["weights"].loc[profile]
rc = res["risk_classes"].loc[profile]
stats = res["stats"].loc[profile]

st.subheader(f"{profile} portfolio in {currency}")
st.caption("Strategic allocation by risk budgeting. Change the profile or the currency on the **Profile** page.")

# ---- Key figures ------------------------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Target volatility", f"{100 * res['target_vol'][profile]:.1f}%")
c2.metric("Annual return 2001-26", f"{100 * stats['annualised return']:.1f}%")
c3.metric("Max drawdown", f"{100 * stats['max drawdown']:.1f}%")
c4.metric("Cash", f"{100 * w['Cash']:.0f}%")

# ---- Performance first: what 100 invested in 2001 would be worth today ------------------------
st.write("")
st.subheader("How today's portfolio would have grown since 2001")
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
st.caption("Today's weights applied to past returns (2001-11 → 2026-10), in the client's currency, without "
           "currency hedging. This is not a backtest: these weights were not known at the time.")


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


st.write("")
st.subheader("Where the capital goes, and where the risk comes from")
d1, d2, legend = st.columns([2, 2, 2])
d1.plotly_chart(donut(w[["Cash"] + saa.CLASSES], "Capital"), width="stretch", config=ui.PLOTLY_CONFIG)
d2.plotly_chart(donut(rc[["Cash"] + saa.CLASSES], "Risk"), width="stretch", config=ui.PLOTLY_CONFIG)
rows = "".join(
    f"<div style='display: grid; grid-template-columns: 16px 1fr 64px 64px; gap: 10px; align-items: center; "
    f"padding: 10px 0; border-bottom: 1px solid {ui.LINE};'>"
    f"<span style='width: 12px; height: 12px; border-radius: 50%; background: {ui.CLASS_COLORS[c]};'></span>"
    f"<span>{c}</span>"
    f"<span style='font-family: {ui.HEAD_FONT}, sans-serif; text-align: right;'>{100 * w[c]:.0f}%</span>"
    f"<span style='font-family: {ui.HEAD_FONT}, sans-serif; text-align: right; color: {ui.MUTED};'>{100 * rc[c]:.0f}%</span>"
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

# ---- Holdings: the whole table, no scrolling -----------------------------------------------------
st.write("")
st.subheader("Holdings")
lines = pd.DataFrame({
    "Class": res["line_class"],
    "Weight": 100 * res["line_weights"].loc[profile],
    "Risk contribution": 100 * res["risk_lines"].loc[profile],
})
lines = lines[lines["Weight"] > 0]
st.dataframe(
    lines, width="stretch", height=38 + 35 * len(lines),       # tall enough for every row
    column_config={
        "Weight": st.column_config.ProgressColumn("Weight", format="%.1f%%", min_value=0,
                                                  max_value=float(lines["Weight"].max())),
        "Risk contribution": st.column_config.ProgressColumn("Risk contribution", format="%.1f%%", min_value=0,
                                                             max_value=float(lines["Risk contribution"].max())),
    },
)

# ---- With your views (Black-Litterman): the views are entered on the Views page --------------------
views = ui.client_views(res)
st.write("")
st.subheader("With your views")
if not any(view.confidence > 0 for view in views):
    st.caption("You have not added any view yet: the portfolio above is your strategic allocation. Your own views, or the "
               "momentum view suggested by the app, can move it a little.")
    if st.button("Add my views →"):
        st.switch_page("app_pages/2_Views.py")
else:
    taa = ui.get_taa(currency, profile, tuple(views))
    st.caption(f"Your strategic allocation moved by your views. The tracking error is {taa['te']:.2%}, for a budget of "
               f"{taa['te_max']:.0%}. Change the views on the **Views** page.")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tracking error", f"{taa['te']:.2%}")
    c2.metric("Volatility", f"{taa['vol']['With views']:.1%}", f"{round(100 * (taa['vol']['With views'] - taa['vol']['SAA']), 1) + 0.0:+.1f} pts",
              delta_color="off", delta_arrow="off")
    c3.metric("Cash", f"{taa['cash']['With views']:.0%}", f"{round(100 * (taa['cash']['With views'] - taa['cash']['SAA']), 1) + 0.0:+.1f} pts",
              delta_color="off", delta_arrow="off")
    c4.metric("Information ratio", f"{taa['metrics']['information ratio']:.2f}")
    if taa["vol"]["With views"] > taa["target_vol"] + 0.0005:                                   # alert 3
        st.warning(f"With your views the volatility is {taa['vol']['With views']:.1%}, above the {taa['target_vol']:.1%} target of your "
                   f"{profile} profile.", title="More risk than your target")

    changes = pd.DataFrame({
        "Class": res["line_class"],
        "SAA": 100 * res["line_weights"].loc[profile],
        "With views": 100 * pd.concat([pd.Series({"Cash": taa["cash"]["With views"]}), taa["weights"]["With views"]]),
        "Risk, SAA": 100 * pd.concat([pd.Series({"Cash": 0.0}), taa["risk"]["SAA"]]),
        "Risk, with views": 100 * pd.concat([pd.Series({"Cash": 0.0}), taa["risk"]["With views"]]),
    })
    changes.insert(3, "Change, points", (changes["With views"] - changes["SAA"]).round(1) + 0.0)      # + 0.0: no "-0.0"
    changes = changes[changes[["SAA", "With views"]].max(axis=1) > 0.05]
    st.dataframe(
        changes, width="stretch", height=38 + 35 * len(changes), alt="Table of the weights of the strategic allocation and of the portfolio with views",
        column_config={
            "SAA": st.column_config.ProgressColumn("SAA weight", format="%.1f%%", min_value=0, max_value=float(changes[["SAA", "With views"]].max().max())),
            "With views": st.column_config.ProgressColumn("Weight with views", format="%.1f%%", min_value=0, max_value=float(changes[["SAA", "With views"]].max().max())),
            "Change, points": st.column_config.NumberColumn("Change, points", format="%+.1f"),
            "Risk, SAA": st.column_config.NumberColumn("Risk, SAA", format="%.1f%%"),
            "Risk, with views": st.column_config.NumberColumn("Risk, with views", format="%.1f%%"),
        },
    )
