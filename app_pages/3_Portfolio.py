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
        f"<div style='display:flex;align-items:center;gap:8px;margin:0 0 12px;'>"
        f"{segments}<span style='color:{ui.MUTED};font-size:.78rem;margin-left:8px;'>"
        f"Step {step + 1} of 3</span></div>",
        unsafe_allow_html=True,
    )


def _set_screen(screen):
    st.session_state["portfolio_screen"] = screen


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
    .portfolio-heading {{ display:flex; align-items:baseline; justify-content:space-between; gap:20px;
                          margin:0 0 2px; }}
    .portfolio-heading h1 {{ margin:0 !important; font-size:clamp(2rem, 3.2vw, 2.8rem) !important;
                             line-height:1.05 !important; }}
    .portfolio-meta {{ color:{ui.MUTED}; font-size:.82rem; white-space:nowrap; text-align:right; }}
    .portfolio-subtitle {{ margin:2px 0 10px; color:{ui.MUTED}; }}
    [data-testid="stMetric"] {{ min-height:126px; }}
    [data-testid="stMainBlockContainer"] {{ padding-top: clamp(3.5rem, 5vh, 4.5rem); }}
    .portfolio-card {{ background: rgba(24,17,37,.72); border: 1px solid {ui.LINE}; border-radius: 16px;
                       padding: 12px 14px; margin-bottom: 8px; }}
    .portfolio-card-title, .portfolio-card-summary, .portfolio-row {{
        display:grid; grid-template-columns:minmax(0,1fr) 94px 112px; column-gap:18px;
        align-items:center; }}
    .portfolio-card-title {{ font-family:{ui.HEAD_FONT},sans-serif; font-weight:600; color:{ui.TEXT}; }}
    .portfolio-card-name {{ min-width:0; display:flex; align-items:center; gap:8px; }}
    .portfolio-card-heading {{ color:{ui.MUTED}; font-size:.64rem; letter-spacing:.05em; text-align:right;
                               white-space:nowrap; }}
    .portfolio-card-summary {{ margin-top:4px; font-size:1.05rem; }}
    .portfolio-row {{ padding:6px 0; border-bottom:1px solid {ui.LINE}; font-size:.82rem; }}
    .portfolio-row:last-child {{ border-bottom:0; padding-bottom:0; }}
    .portfolio-number, .portfolio-change {{ text-align:right; font-family:{ui.HEAD_FONT},sans-serif;
                                            font-variant-numeric:tabular-nums; white-space:nowrap; }}
    .portfolio-row > span:first-child {{ min-width:0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
    .sector-bar {{ height:4px; border-radius:99px; background:rgba(170,160,189,.16); overflow:hidden; margin-top:4px; }}
    .sector-bar-fill {{ height:100%; border-radius:99px; background:{ui.ACCENT}; }}
    </style>""",
    unsafe_allow_html=True,
)

ui.page_label("3 · Your portfolio")

ui.require_profile()

profile = st.session_state["profile"]
currency = st.session_state["currency"]
screen = st.session_state.setdefault("portfolio_screen", 0)
res = ui.get_saa(currency, ui.exclusions())
stats = res["stats"].loc[profile]
views = ui.client_views(res)
taa = ui.get_taa(currency, profile, tuple(views), ui.exclusions())
n_views = sum(view.confidence > 0 for view in views)   # a view with a confidence of 0 is ignored by Black-Litterman
has_views = n_views > 0

holdings = pd.DataFrame({
    "Class": res["line_class"].reindex(taa["weights"].index),
    "SAA": 100 * taa["weights"]["SAA"],
    "With views": 100 * taa["weights"]["With views"],
    "Risk, SAA": 100 * taa["risk"]["SAA"],
    "Risk, with views": 100 * taa["risk"]["With views"],
})
shown = holdings[holdings[["SAA", "With views"]].max(axis=1) > 0.0]

w = holdings.groupby("Class")["With views"].sum().reindex(saa.CLASSES, fill_value=0.0) / 100
rc = holdings.groupby("Class")["Risk, with views"].sum().reindex(saa.CLASSES, fill_value=0.0) / 100

titles = ["Meet your portfolio.", "Know what you invest in.", "Your allocation through time."]
subtitles = [
    "Your recommended allocation, shaped around your profile and convictions.",
    "Explore the holdings behind your allocation, line by line.",
    "A historical illustration of how today’s strategic allocation behaved through past markets.",
]
st.markdown(
    f"<div class='portfolio-heading'><h1>{titles[screen]}</h1>"
    f"<div class='portfolio-meta'><b>{profile}</b> profile &nbsp;·&nbsp; {currency} reference currency"
    + (f" &nbsp;·&nbsp; {n_views} active view{'s' if n_views != 1 else ''}" if screen == 0 else "")
    + "</div></div>"
    f"<div class='portfolio-subtitle'>{subtitles[screen]}</div>",
    unsafe_allow_html=True,
)
_progress(screen)


if screen == 0:
    if has_views:
        st.caption("Your strategic allocation (SAA) moved by your views. Change the views on the **Views** page, "
                   "the profile or the currency on the **Profile** page.")
    else:
        st.caption("Your strategic allocation (SAA), built by risk budgeting. Your views, if you add some, move it a little. "
                   "Change the profile or the currency on the **Profile** page.")
    ui.portfolio_figures(taa, has_views)
    if not has_views:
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
        for c in saa.CLASSES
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
        for asset_class in saa.CLASSES:
            class_rows = shown[shown["Class"] == asset_class]
            if class_rows.empty:
                continue
            class_weight = float(class_rows["With views"].sum())
            class_change = float(class_rows["With views"].sum() - class_rows["SAA"].sum())
            position_rows = "".join(
                f"<div class='portfolio-row'><span>{ui.line_name(name, currency)}</span>"
                f"<span class='portfolio-number'>{float(row['With views']):.2f}%</span>"
                f"<span class='portfolio-change'>{_variation(float(row['With views']) - float(row['SAA']))}</span></div>"
                for name, row in class_rows.iterrows()
            )
            st.markdown(
                f"<div class='portfolio-card'><div class='portfolio-card-title'>"
                f"<span class='portfolio-card-name'><span style='width:10px;height:10px;flex:0 0 10px;border-radius:50%;background:{CLASS_PALETTE[asset_class]};'></span>"
                f"<span>{asset_class}</span></span><span class='portfolio-card-heading'>WEIGHT</span>"
                f"<span class='portfolio-card-heading'>CHANGE VS SAA</span></div>"
                f"<div class='portfolio-card-summary'><span></span><span class='portfolio-number'>{class_weight:.2f}%</span>"
                f"<span class='portfolio-change'>{_variation(class_change)}</span></div>{position_rows}</div>",
                unsafe_allow_html=True,
            )
    with right:
        st.subheader("S&P 500 sector allocation")
        us_current = float(taa["weights"]["With views"].get(saa.US_LINE, 0.0)) * 100
        us_saa = float(taa["weights"]["SAA"].get(saa.US_LINE, 0.0)) * 100
        st.markdown(
            f"<div class='portfolio-card'><div class='portfolio-card-title'>"
            f"<span class='portfolio-card-name'><span style='width:10px;height:10px;flex:0 0 10px;border-radius:50%;background:{CLASS_PALETTE['Equity']};'></span>"
            f"<span>Inside US Large Cap</span></span><span class='portfolio-card-heading'>WEIGHT</span>"
            f"<span class='portfolio-card-heading'>CHANGE VS SAA</span></div>"
            f"<div class='portfolio-card-summary'><span></span><span class='portfolio-number'>{us_current:.2f}%</span>"
            f"<span class='portfolio-change'>{_variation(us_current - us_saa)}</span></div>",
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
                f"<div class='portfolio-row'>"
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
    st.caption("Today's strategic allocation applied to historical returns in your reference currency.")
    wealth = 100 * (1 + res["history"][profile]).cumprod()
    wealth.index = wealth.index.to_timestamp(how="end").normalize()
    start = wealth.index[0] - pd.offsets.MonthEnd(1)
    wealth = pd.concat([pd.Series({start: 100.0}), wealth])
    final = wealth.iloc[-1]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"100 {currency} invested in Nov 2001", f"{final:.0f} {currency}", f"×{final / 100:.1f} by Oct 2026",
              delta_color="off", delta_arrow="off",
              help=f"Value in Oct 2026 of 100 {currency} invested in Nov 2001, with today's strategic allocation.")
    c2.metric("Annualised return", f"{100 * stats['annualised return']:.1f}%")
    c3.metric("Historical volatility", f"{100 * stats['realised vol']:.1f}%")
    c4.metric("Max drawdown", f"{100 * stats['max drawdown']:.1f}%")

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

    st.subheader("Three crises, with today's allocation")
    for column, label in zip(st.columns(len(ui.CRISIS_TEXT)), ui.CRISIS_TEXT):
        column.metric(label, f"{100 * stats[label]:.1f}%")
        column.caption(ui.CRISIS_TEXT[label])
    hedging = "" if currency == "USD" else ", with the US Treasuries hedged and the other dollar lines not hedged"
    st.caption(f"Today's strategic weights applied to past returns (2001-11 → 2026-10), in your reference currency{hedging}. "
               "This is an illustration, not an out-of-sample backtest: these weights were not known at the time.")

    back, forward = st.columns(2)
    with back:
        st.button("← Holdings", key="portfolio_holdings", on_click=_set_screen, args=(1,))
    with forward:
        if st.button("Explore portfolio risk →", key="portfolio_risk", type="primary", width="stretch"):
            st.switch_page("app_pages/4_Analyses.py")
