"""AXIOM visual identity, small style helpers and cached interface calls shared by the pages.

The visual layer is intentionally separate from the financial engine. Colours are also in
``.streamlit/config.toml`` and should be changed there together.
"""

import plotly.graph_objects as go
import streamlit as st

from src import black_litterman as bl
from src import saa

# ---- Colours: each one has a role -------------------------------------------------------------
BG = "#0B0813"          # page background
PANEL = "#181125"       # surfaces, widgets
LINE = "#302440"        # borders, grid lines
TEXT = "#F5F2FA"        # primary text
MUTED = "#AAA0BD"       # secondary text
ACCENT = "#8B5CF6"      # primary violet
ACCENT_RGB = "139, 92, 246"
ON_ACCENT = "#F5F2FA"   # text on primary buttons
NEGATIVE = "#F08FA6"    # losses
KEPT = "#6E6382"        # weight that the views leave in place
ADDED = "#B59AFF"       # weight that the views add
REMOVED = NEGATIVE      # weight that the views remove

# One colour per asset class (data series): equity takes the accent, the others are clearly distinct
CLASS_COLORS = {"Cash": "#5B526D", "Equity": "#8B5CF6", "Gov. Bonds": "#B59AFF",
                "Credit": "#7D6AAE", "Alternatives": "#C6A8FF"}

# ---- Type and shape ------------------------------------------------------------------------------
HEAD_FONT = "Space Grotesk"   # titles and numbers
BODY_FONT = "Inter"           # text
RADIUS = "22px"               # cards


def apply_style():
    """Global AXIOM style: violet surfaces, restrained borders and generous typography."""
    st.markdown(
        f"""
        <style>
        .stApp {{ background: radial-gradient(circle at 82% 0%, rgba(139, 92, 246, 0.12), transparent 34%), {BG}; }}
        [data-testid="stAppViewContainer"] {{ background: transparent; }}
        [data-testid="stHeader"] {{ background: transparent; }}
        [data-testid="stSidebar"] {{ background: {BG}; border-right: 1px solid {LINE}; }}
        [data-testid="stMainBlockContainer"] {{ max-width: 1440px; padding-top: 2.5rem; }}
        h1, h2, h3 {{ letter-spacing: -0.04em; }}
        [data-testid="stMetricValue"] {{ font-family: "{HEAD_FONT}", sans-serif; font-weight: 600; }}
        [data-testid="stMetricLabel"] p {{ font-family: "{HEAD_FONT}", sans-serif; font-size: 0.75rem;
            letter-spacing: 0.08em; text-transform: uppercase; color: {MUTED}; }}
        [data-testid="stMetric"] {{ background: rgba(24, 17, 37, 0.82); border: 1px solid {LINE}; border-radius: {RADIUS};
            padding: 18px 22px; }}
        .stApp button[kind] {{ border-radius: 999px; }}
        .stApp button[kind="primary"] {{ background: {ACCENT}; border-color: {ACCENT}; box-shadow: 0 10px 30px rgba(139, 92, 246, 0.24); }}
        .stApp button[kind="primary"], .stApp button[kind="primary"] p {{ color: {ON_ACCENT}; font-weight: 600; }}
        [data-testid="stDataFrame"] {{ border-radius: 16px; overflow: hidden; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


PLOTLY_CONFIG = {"displayModeBar": False}   # no zoom / pan toolbar on the charts


# ---- Calls to the engine, cached and shared by the pages ----------------------------------------
@st.cache_data
def get_saa(currency):
    """SAA of the three profiles for one currency (computed once, then kept in cache)."""
    return saa.build_saa(currency)


@st.cache_data
def get_taa(currency, profile, views):
    """Final portfolio with the views of the client (computed once for each set of views, then kept in cache)."""
    return bl.build_taa(get_saa(currency), profile, list(views))


def client_views(res):
    """Views of the client, built from the specs that the Views page keeps in st.session_state."""
    baskets = bl.view_baskets(res, st.session_state.get("profile"))
    return bl.views_from_specs(st.session_state.get("view_specs", []), baskets)


def views_effect(taa, profile):
    """The four figures of the portfolio with the views, each with a short help, then alert 3.

    Shared by the Views and Portfolio pages. ``taa`` is the result of ``black_litterman.build_taa``.
    """
    expected, vol = taa["expected_return"], taa["vol"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Expected return", f"{expected['With views']:.2%}", f"{round(100 * (expected['With views'] - expected['SAA']), 2) + 0.0:+.2f} pts",
              help=f"Expected return per year, with your views weighted by your confidence. Strategic allocation (SAA): {expected['SAA']:.2%}. "
                   "The difference is what your views add if they come true.")
    c2.metric("Tracking error", f"{taa['te']:.2%}", f"budget {taa['te_max']:.0%}", delta_color="off", delta_arrow="off",
              help="How far your portfolio is from your SAA: the volatility of the gap between their returns. In a typical year the gap is about "
                   f"this size, up or down. It is not the change of volatility. Budget of your {profile} profile: {taa['te_max']:.0%}.")
    c3.metric("Information ratio", f"{taa['metrics']['information ratio']:.2f}",
              help="Extra return expected from your views per point of tracking error (expected return added divided by tracking error). "
                   "Higher means your views are used more efficiently, according to you.")
    c4.metric("Volatility", f"{vol['With views']:.1%}", f"{round(100 * (vol['With views'] - vol['SAA']), 1) + 0.0:+.1f} pts",
              delta_color="off", delta_arrow="off",
              help=f"How much the portfolio itself moves, per year (SAA: {vol['SAA']:.1%}). The small figure is the change against the SAA. "
                   f"Target of your {profile} profile: {taa['target_vol']:.1%}.")
    if vol["With views"] > taa["target_vol"] + 0.0005:                                          # alert 3
        st.warning(f"With your views the volatility is {vol['With views']:.1%}, above the {taa['target_vol']:.1%} target of your {profile} profile.",
                   title="More risk than your target")


def weights_chart(table):
    """One horizontal bar per line: the weight that stays (grey), the weight that the views add (lime) or remove (red).

    table: one row per line, with the columns "SAA" and "With views" (in % of the portfolio) and, if wanted, "Class"
    (the colour of the dot before the name, and a gap between two classes). A removed weight is drawn in red up to
    the weight of the SAA, an added weight in lime on top of what stays, so the end of the bar is the larger of the two weights.
    """
    rows, previous = [], None
    for name, row in table.iterrows():
        group = row.get("Class")
        if rows and group != previous:
            rows.append(None)                                                     # a gap between two classes
        rows.append((name, row))
        previous = group
    labels, kept, added, removed, hover, notes = [], [], [], [], [], []
    for item in rows:
        if item is None:
            labels.append(" " * (len(labels) + 1))                                # a label of spaces, different each time
            kept.append(0.0), added.append(0.0), removed.append(0.0), hover.append(""), notes.append(None)
            continue
        name, row = item
        old, new = max(float(row["SAA"]), 0.0), max(float(row["With views"]), 0.0)     # the solver can leave a weight of -0.0000001
        change = new - old
        dot = f"<span style='color:{CLASS_COLORS[row['Class']]}'>●</span>  " if row.get("Class") in CLASS_COLORS else ""
        labels.append(dot + name)
        kept.append(min(old, new)), added.append(max(change, 0.0)), removed.append(max(-change, 0.0))
        hover.append(f"<b>{name}</b><br>SAA {old:.1f}% → with your views {new:.1f}%" if abs(change) >= 0.05 else f"<b>{name}</b><br>{new:.1f}%")
        colour = ADDED if change > 0 else REMOVED
        notes.append(f"<b>{new:.1f}%</b>" + (f"  <span style='color:{colour}'>{change:+.1f}</span>" if abs(change) >= 0.05 else ""))
    fig = go.Figure()
    fig.add_bar(y=labels, x=kept, orientation="h", name="Weight kept", marker_color=KEPT, customdata=hover, hovertemplate="%{customdata}<extra></extra>")
    if any(added):
        fig.add_bar(y=labels, x=added, orientation="h", name="Added by your views", marker_color=ADDED, customdata=hover, hovertemplate="%{customdata}<extra></extra>")
    if any(removed):
        fig.add_bar(y=labels, x=removed, orientation="h", name="Removed by your views", marker_color=REMOVED, customdata=hover, hovertemplate="%{customdata}<extra></extra>")
    ends = [k + a + r for k, a, r in zip(kept, added, removed)]
    for label, end, note in zip(labels, ends, notes):
        if note:
            fig.add_annotation(x=end, y=label, text=note, showarrow=False, xanchor="left", xshift=8, font=dict(size=13, color=TEXT))
    plotly_layout(fig, height=70 + 30 * len(labels))
    fig.update_layout(barmode="stack", bargap=0.3, showlegend=any(added) or any(removed), margin=dict(t=40, b=10, l=10, r=10),
                      legend_traceorder="normal")
    fig.update_xaxes(visible=False, range=[0, 1.3 * max(ends)])
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return fig


def sector_detail(taa):
    """Inside US Large Cap: the weight of each S&P 500 sector, drawn like the other holdings.

    Shown only when the views change how US Large Cap is split between its sectors (a sector view does; a view on
    US Large Cap as a whole moves all its sectors together and keeps the split).
    """
    sectors = taa["sectors"]
    share = sectors[["SAA", "With views"]] / sectors[["SAA", "With views"]].sum()     # share of each sector in US Large Cap
    if (share["With views"] - share["SAA"]).abs().max() < 0.0005:
        return
    table = 100 * sectors[["SAA", "With views"]]
    table.index = [name.removeprefix("US ").removesuffix(" Sector") for name in table.index]
    st.markdown("**Inside US Large Cap: the S&P 500 sectors**")
    st.plotly_chart(weights_chart(table), width="stretch", config=PLOTLY_CONFIG,
                    alt="Bars of the weight of each S&P 500 sector: what stays, what your views add and what they remove")
    st.caption("Weights in % of the whole portfolio. In the SAA the sectors have their S&P 500 weights: a sector view moves weight from one sector to another.")


def page_label(text):
    """Discreet page label, top left (instead of a big title)."""
    st.markdown(
        f"<div style='text-align: left; font-family: {HEAD_FONT}, sans-serif; font-size: 0.8rem; "
        f"letter-spacing: 0.08em; color: {MUTED}; margin-bottom: 8px;'>{text.upper()}</div>",
        unsafe_allow_html=True,
    )


def plotly_layout(fig, height=380, y_title=None):
    """Dark layout for plotly charts, matching the app theme."""
    fig.update_layout(
        height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=f"{BODY_FONT}, sans-serif", color=TEXT, size=13),
        margin=dict(t=30, b=20, l=10, r=10), legend=dict(orientation="h", y=1.12, x=0),
        yaxis=dict(title=y_title, gridcolor=LINE, zerolinecolor=LINE),
        xaxis=dict(gridcolor=LINE),
    )
    return fig


def progress_dots(step, n, center=False):
    """Row of n dots: answered questions filled, current one outlined, the rest grey. The dot that was
    just filled gets a short animation, so the row fills one dot at a time as the client moves on."""
    dots = []
    for i in range(n):
        if i < step:
            style = f"background: {ACCENT}; border-color: {ACCENT};"
            if i == step - 1:
                style += " animation: qarm-fill 0.4s ease-out;"
        elif i == step:
            style = f"background: transparent; border-color: {ACCENT};"
        else:
            style = "background: transparent; border-color: #3A3A3A;"
        dots.append(f'<span style="width: 14px; height: 14px; border-radius: 50%; border: 2px solid; '
                    f'box-sizing: border-box; display: inline-block; {style}"></span>')
    counter = f"{min(step + 1, n)} / {n}" if step < n else "Done"
    st.markdown(
        "<style>@keyframes qarm-fill { from { transform: scale(0.4); opacity: 0.3; } "
        "to { transform: scale(1); opacity: 1; } }</style>"
        f'<div role="progressbar" aria-valuemin="0" aria-valuemax="{n}" aria-valuenow="{step}" '
        f'aria-label="Questionnaire progress" style="display: flex; align-items: center; gap: 12px; margin: 4px 0 28px; '
        f'justify-content: {"center" if center else "flex-start"};">'
        + "".join(dots)
        + f'<span style="margin-left: 10px; color: {MUTED}; font-family: \'{HEAD_FONT}\', sans-serif; '
          f'font-size: 0.8rem;">{counter}</span></div>',
        unsafe_allow_html=True,
    )

