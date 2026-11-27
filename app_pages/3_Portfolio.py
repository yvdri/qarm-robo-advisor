"""Portfolio page: overview, holdings and historical illustration in one local flow."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import ui
from src import saa


CLASS_PALETTE = ui.CLASS_COLORS
VARIATION_POSITIVE = ui.ADDED
VARIATION_NEGATIVE = ui.NEGATIVE


def _progress(step):
    colours = [ui.ACCENT if index <= step else ui.LINE for index in range(3)]
    labels = ["Overview", "Holdings", "Historical illustration"]
    segments = "".join(
        f"<span title='{label}' style='height:4px;flex:1;border-radius:99px;background:{colour};'></span>"
        for label, colour in zip(labels, colours)
    )
    st.markdown(
        f"<div style='display:flex;align-items:center;gap:8px;margin:0 0 24px;'>"
        f"{segments}<span style='color:{ui.MUTED};font-size:.78rem;margin-left:8px;'>"
        f"Step {step + 1} of 3</span></div>",
        unsafe_allow_html=True,
    )


def _set_screen(screen):
    st.session_state["portfolio_screen"] = screen


def with_cash(weights, cash):
    """The weights of the markets, with cash as the first row."""
    return 100 * pd.concat([pd.Series({"Cash": cash}), weights])


def donut(values, title):
    """Existing capital or risk donut, kept as a display-only helper."""
    values = values[values > 0.0005]
    fig = go.Figure(go.Pie(
        labels=values.index, values=100 * values.values, hole=0.66, sort=False, direction="clockwise",
        marker=dict(colors=[CLASS_PALETTE[c] for c in values.index], line=dict(color=ui.BG, width=3)),
        textinfo="none", hovertemplate="%{label}: %{value:.1f}%<extra></extra>",
    ))
    ui.plotly_layout(fig, height=260)
    fig.update_layout(
        showlegend=False, margin=dict(t=10, b=10, l=10, r=10),
        annotations=[dict(text=title, showarrow=False, font=dict(size=18, color=ui.TEXT,
                                                                  family=f"{ui.HEAD_FONT}, sans-serif"))],
    )
    return fig


def _variation(value):
    """Format a weight change in percentage points with the page's variation colours."""
    value = float(value)
    if abs(value) < 0.005:
        return f"<span style='color:{ui.MUTED};'>0.00 pts</span>"
    colour = VARIATION_POSITIVE if value > 0 else VARIATION_NEGATIVE
    return f"<span style='color:{colour};'>{value:+.2f} pts</span>"


def _sector_name(name):
    return name.removeprefix("US ").removesuffix(" Sector")


st.markdown(
    f"""<style>
    .portfolio-meta {{ color:{ui.MUTED}; font-size:.84rem; margin:4px 0 20px; }}
    [data-testid="stMetric"] {{ min-height:126px; }}
    [data-testid="stMainBlockContainer"] {{ padding-top: clamp(4.75rem, 8vh, 6.25rem); }}
    .portfolio-card {{ background: rgba(24,17,37,.72); border: 1px solid {ui.LINE}; border-radius: 16px;
                       padding: 14px 16px; margin-bottom: 10px; }}
    .portfolio-card-title {{ display:flex; align-items:center; gap:8px; font-family:{ui.HEAD_FONT},sans-serif;
                             font-weight:600; color:{ui.TEXT}; }}
    .portfolio-card-weight {{ margin-left:auto; font-size:1.05rem; }}
    .portfolio-row {{ display:grid; grid-template-columns:minmax(0,1fr) 70px 78px; gap:10px;
                      align-items:center; padding:7px 0; border-bottom:1px solid {ui.LINE}; font-size:.82rem; }}
    .portfolio-row:last-child {{ border-bottom:0; padding-bottom:0; }}
    .portfolio-number {{ text-align:right; font-family:{ui.HEAD_FONT},sans-serif; color:{ui.TEXT}; }}
    .portfolio-change {{ text-align:right; font-family:{ui.HEAD_FONT},sans-serif; }}
    .sector-bar {{ height:4px; border-radius:99px; background:rgba(170,160,189,.16); overflow:hidden; margin-top:4px; }}
    .sector-bar-fill {{ height:100%; border-radius:99px; background:{ui.ACCENT}; }}
    </style>""",
    unsafe_allow_html=True,
)

ui.page_label("Your portfolio")

if "profile" not in st.session_state or "currency" not in st.session_state:
    st.info("Start with the questionnaire: your portfolio depends on your profile.")
    if st.button("Go to the questionnaire →", type="primary"):
        st.switch_page("app_pages/1_Profile.py")
    st.stop()

profile = st.session_state["profile"]
currency = st.session_state["currency"]
screen = st.session_state.setdefault("portfolio_screen", 0)
res = ui.get_saa(currency)
stats = res["stats"].loc[profile]
views = ui.client_views(res)
taa = ui.get_taa(currency, profile, tuple(views))
n_views = sum(view.confidence > 0 for view in views)   # a view with a confidence of 0 is ignored by Black-Litterman
has_views = n_views > 0

holdings = pd.DataFrame({
    "Class": res["line_class"].reindex(["Cash"] + list(taa["weights"].index)),
    "SAA": with_cash(taa["weights"]["SAA"], taa["cash"]["SAA"]),
    "With views": with_cash(taa["weights"]["With views"], taa["cash"]["With views"]),
    "Risk, SAA": with_cash(taa["risk"]["SAA"], 0.0),
    "Risk, with views": with_cash(taa["risk"]["With views"], 0.0),
})
shown = holdings[holdings[["SAA", "With views"]].max(axis=1) > 0.0]

w = holdings.groupby("Class")["With views"].sum().reindex(["Cash"] + saa.CLASSES, fill_value=0.0) / 100
rc = holdings.groupby("Class")["Risk, with views"].sum().reindex(["Cash"] + saa.CLASSES, fill_value=0.0) / 100

titles = ["Meet your portfolio.", "Know what you invest in.", "Your allocation through time."]
subtitles = [
    "Your recommended allocation, shaped around your profile and convictions.",
    "Explore the holdings behind your allocation, line by line.",
    "A historical illustration of how today’s strategic allocation behaved through past markets.",
]
st.title(titles[screen])
st.markdown(subtitles[screen])
st.markdown(
    f"<div class='portfolio-meta'><b>{profile}</b> profile &nbsp;·&nbsp; {currency} reference currency"
    + (f" &nbsp;·&nbsp; {n_views} active view{'s' if n_views != 1 else ''}" if screen == 0 else "")
    + "</div>",
    unsafe_allow_html=True,
)
_progress(screen)


if screen == 0:
    if has_views:
        st.caption("Your strategic allocation (SAA) moved by your views. Change the views on the **Views** page, "
                   "the profile or the currency on the **Profile** page.")
        ui.views_effect(taa, profile)
    else:
        st.caption("Your strategic allocation (SAA), built by risk budgeting. Your views, if you add some, move it a little. "
                   "Change the profile or the currency on the **Profile** page.")
        if st.button("Add my views →"):
            st.switch_page("app_pages/2_Views.py")

    st.subheader("Where the capital goes, and where the risk comes from")
    st.caption("For the portfolio above, with your views." if has_views else "For your strategic allocation.")
    d1, d2, legend = st.columns([2, 2, 2], gap="medium")
    d1.plotly_chart(donut(w, "Capital"), width="stretch", config=ui.PLOTLY_CONFIG)
    d2.plotly_chart(donut(rc, "Risk"), width="stretch", config=ui.PLOTLY_CONFIG)
    rows = "".join(
        f"<div style='display:grid;grid-template-columns:16px 1fr 64px 64px;gap:10px;align-items:center;"
        f"padding:7px 0;border-bottom:1px solid {ui.LINE};'>"
        f"<span style='width:12px;height:12px;border-radius:50%;background:{CLASS_PALETTE[c]};'></span>"
        f"<span>{c}</span><span style='font-family:{ui.HEAD_FONT};text-align:right;'>{round(100 * w[c])}%</span>"
        f"<span style='font-family:{ui.HEAD_FONT};text-align:right;color:{ui.MUTED};'>{round(100 * rc[c])}%</span></div>"
        for c in ["Cash"] + saa.CLASSES
    )
    header = (f"<div style='display:grid;grid-template-columns:16px 1fr 64px 64px;gap:10px;padding-bottom:6px;"
              f"font-family:{ui.HEAD_FONT};font-size:.7rem;color:{ui.MUTED};letter-spacing:.06em;'>"
              f"<span></span><span>CLASS</span><span style='text-align:right;'>CAPITAL</span>"
              f"<span style='text-align:right;'>RISK</span></div>")
    legend.markdown(f"<div style='margin-top:20px;'>{header}{rows}</div>", unsafe_allow_html=True)
    st.caption(f"Equity is {100 * w['Equity']:.0f}% of the capital but {100 * rc['Equity']:.0f}% of the risk: "
               "it moves much more than bonds.")
    st.button("Explore your holdings →", key="explore_holdings", type="primary", width="stretch",
              on_click=_set_screen, args=(1,))


elif screen == 1:
    st.caption("Current weights and changes versus the strategic allocation.")
    left, right = st.columns(2, gap="medium")
    with left:
        st.subheader("Portfolio holdings")
        for asset_class in ["Cash"] + saa.CLASSES:
            class_rows = shown[shown["Class"] == asset_class]
            if class_rows.empty:
                continue
            class_weight = float(class_rows["With views"].sum())
            class_change = float(class_rows["With views"].sum() - class_rows["SAA"].sum())
            position_rows = "".join(
                f"<div class='portfolio-row'><span>{name}</span>"
                f"<span class='portfolio-number'>{float(row['With views']):.2f}%</span>"
                f"<span class='portfolio-change'>{_variation(float(row['With views']) - float(row['SAA']))}</span></div>"
                for name, row in class_rows.iterrows()
            )
            st.markdown(
                f"<div class='portfolio-card'><div class='portfolio-card-title'>"
                f"<span style='width:10px;height:10px;border-radius:50%;background:{CLASS_PALETTE[asset_class]};'></span>"
                f"<span>{asset_class}</span><span class='portfolio-card-weight'>{class_weight:.2f}% "
                f"{_variation(class_change)}</span></div>{position_rows}</div>",
                unsafe_allow_html=True,
            )
    with right:
        st.subheader("S&P 500 sector allocation")
        us_current = float(taa["weights"]["With views"].get(saa.US_LINE, 0.0)) * 100
        us_saa = float(taa["weights"]["SAA"].get(saa.US_LINE, 0.0)) * 100
        st.markdown(
            f"<div class='portfolio-card'><div class='portfolio-card-title'>"
            f"<span style='width:10px;height:10px;border-radius:50%;background:{CLASS_PALETTE['Equity']};'></span>"
            f"<span>Inside US Large Cap</span><span class='portfolio-card-weight'>{us_current:.2f}% "
            f"{_variation(us_current - us_saa)}</span></div>",
            unsafe_allow_html=True,
        )
        sector_weights = (100 * taa["sectors"][["SAA", "With views"]]).sort_values("With views", ascending=False)
        max_sector = max(float(sector_weights["SAA"].max()), float(sector_weights["With views"].max()), 1.0)
        sector_rows = []
        for name, row in sector_weights.iterrows():
            old, new = float(row["SAA"]), float(row["With views"])
            kept, added, removed = min(old, new), max(new - old, 0.0), max(old - new, 0.0)
            bar = (
                f"<div class='sector-bar'><span style='display:block;float:left;height:100%;width:{100 * kept / max_sector:.2f}%;background:{ui.KEPT};'></span>"
                f"<span style='display:block;float:left;height:100%;width:{100 * added / max_sector:.2f}%;background:{ui.ADDED};'></span>"
                f"<span style='display:block;float:left;height:100%;width:{100 * removed / max_sector:.2f}%;background:{ui.REMOVED};'></span></div>"
            )
            sector_rows.append(
                f"<div class='portfolio-row' style='grid-template-columns:minmax(0,1fr) 60px 78px;'>"
                f"<span>{_sector_name(name)}{bar}</span><span class='portfolio-number'>{new:.2f}%</span>"
                f"<span class='portfolio-change'>{_variation(new - old)}</span></div>"
            )
        st.markdown("".join(sector_rows) + "</div>", unsafe_allow_html=True)
        st.caption("Sector weights are expressed as a percentage of the total portfolio. "
                   "Bars show weight kept, added by views or removed by views.")

    with st.expander("The numbers, line by line"):
        if has_views:
            table = shown.copy()
            table.insert(3, "Change, points", (table["With views"] - table["SAA"]).round(1) + 0.0)
            table = table.rename(columns={"SAA": "Weight, SAA", "With views": "Weight, with views"})
        else:
            table = shown[["Class", "SAA", "Risk, SAA"]].rename(columns={"SAA": "Weight", "Risk, SAA": "Risk contribution"})
        numbers = [name for name in table.columns if name != "Class"]
        table[numbers] = table[numbers].round(2) + 0.0
        st.dataframe(
            table, width="stretch", height=38 + 35 * len(table),
            alt="Table of the weight and the risk of each holding",
            column_config={name: st.column_config.NumberColumn(
                format="%+.2f" if name.startswith("Change") else "%.2f%%"
            ) for name in table.columns if name != "Class"},
        )

    back, forward = st.columns(2)
    with back:
        st.button("← Overview", key="portfolio_overview", on_click=_set_screen, args=(0,))
    with forward:
        st.button("Historical illustration →", key="historical_illustration", type="primary",
                  width="stretch", on_click=_set_screen, args=(2,))


else:
    st.caption("Today's strategic allocation applied to historical returns in the client's reference currency.")
    c1, c2, c3, c4 = st.columns(4)
    max_vol, saa_vol = res["target_vol"][profile], taa["vol"]["SAA"]
    max_vol_help = f"The most risk your {profile} profile accepts, per year. Cash is added so that the portfolio does not go above it."
    if saa_vol < max_vol - 0.0005:                                       # out of reach without borrowing (Dynamic EUR)
        max_vol_help += (f" Fully invested, your portfolio only reaches {saa_vol:.1%}: it holds no cash and stays below "
                         "the maximum, since we never borrow to add risk.")
    c1.metric("Maximum volatility", f"{100 * max_vol:.1f}%", help=max_vol_help)
    c2.metric("Volatility since 2001", f"{100 * stats['realised vol']:.1f}%")
    c3.metric("Annual return 2001-26", f"{100 * stats['annualised return']:.1f}%")
    c4.metric("Max drawdown", f"{100 * stats['max drawdown']:.1f}%")

    wealth = 100 * (1 + res["history"][profile]).cumprod()
    wealth.index = wealth.index.to_timestamp(how="end").normalize()
    start = wealth.index[0] - pd.offsets.MonthEnd(1)
    wealth = pd.concat([pd.Series({start: 100.0}), wealth])
    fig = go.Figure(go.Scatter(
        x=wealth.index, y=wealth.values, mode="lines", line=dict(color=ui.ACCENT, width=2),
        fill="tozeroy", fillcolor=f"rgba({ui.ACCENT_RGB}, 0.10)",
        hovertemplate=f"%{{x|%b %Y}}<br>%{{y:.0f}} {currency}<extra></extra>",
    ))
    ui.plotly_layout(fig, height=300, y_title=f"Value of 100 {currency}")
    fig.update_layout(showlegend=False, hovermode="x")
    fig.update_xaxes(range=[wealth.index[0], wealth.index[-1]], fixedrange=True, showgrid=False)
    fig.update_yaxes(range=[0.9 * wealth.min(), 1.05 * wealth.max()], fixedrange=True)
    st.plotly_chart(fig, width="stretch", config=ui.PLOTLY_CONFIG)

    final = wealth.iloc[-1]
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("100 invested in Nov 2001", f"{final:.0f} {currency}")
    s2.metric("2008", f"{100 * stats['2008']:.1f}%")
    s3.metric("March 2020", f"{100 * stats['March 2020']:.1f}%")
    s4.metric("2022", f"{100 * stats['2022']:.1f}%")
    st.caption("Today's strategic weights applied to past returns (2001-11 → 2026-10), in the client's currency, "
               "without currency hedging. This is an illustration, not an out-of-sample backtest: these weights were not known at the time.")

    back, forward = st.columns(2)
    with back:
        st.button("← Holdings", key="portfolio_holdings", on_click=_set_screen, args=(1,))
    with forward:
        if st.button("Explore portfolio risk →", key="portfolio_risk", type="primary", width="stretch"):
            st.switch_page("app_pages/4_Analyses.py")
