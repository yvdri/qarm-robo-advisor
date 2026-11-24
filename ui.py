"""Art direction "Signal" of the app, small style helpers and the cached calls to the engine, shared by the pages. Interface only.

Signal: a young neo-broker look. Pure black background, white text, ONE loud accent (acid lime) for
what matters (buttons, main line, equity), big rounded cards, bold Space Grotesk titles and numbers,
Inter for text. Colours are also in .streamlit/config.toml (theme): change both together.
"""

import pandas as pd
import streamlit as st

from src import black_litterman as bl
from src import saa

# ---- Colours: each one has a role -------------------------------------------------------------
BG = "#000000"          # page background
PANEL = "#111111"       # cards, widgets
LINE = "#222222"        # borders, grid lines
TEXT = "#FFFFFF"
MUTED = "#9A9A9A"       # labels, captions
ACCENT = "#C6F35E"      # acid lime: buttons, main series, what matters
ACCENT_RGB = "198, 243, 94"
ON_ACCENT = "#1C2600"   # text on the accent
NEGATIVE = "#FF6B6B"    # losses

# One colour per asset class (data series): equity takes the accent, the others are clearly distinct
CLASS_COLORS = {"Cash": "#3A3A3A", "Equity": "#C6F35E", "Gov. Bonds": "#5AC8FA",
                "Credit": "#A78BFA", "Alternatives": "#FF8A4C"}

# ---- Type and shape ------------------------------------------------------------------------------
HEAD_FONT = "Space Grotesk"   # titles and numbers
BODY_FONT = "Inter"           # text
RADIUS = "22px"               # cards


def apply_style():
    """Global style: rounded cards for the key figures, numbers in Space Grotesk, pill buttons."""
    st.markdown(
        f"""
        <style>
        [data-testid="stMetricValue"] {{ font-family: "{HEAD_FONT}", sans-serif; font-weight: 600; }}
        [data-testid="stMetricLabel"] p {{ font-family: "{HEAD_FONT}", sans-serif; font-size: 0.75rem;
            letter-spacing: 0.08em; text-transform: uppercase; color: {MUTED}; }}
        [data-testid="stMetric"] {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: {RADIUS};
            padding: 18px 22px; }}
        .stApp button[kind] {{ border-radius: 999px; }}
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
    momentum = st.session_state.get("momentum_spec", {})
    momentum_confidence = momentum["confidence"] if momentum.get("on") else None
    return bl.views_from_specs(st.session_state.get("view_specs", []), bl.view_baskets(res), momentum_confidence, res["returns"])


def views_effect(taa, profile):
    """The figures of the portfolio with the views next to the SAA, each with a short help, then alert 3.

    Shared by the Views and Portfolio pages. ``taa`` is the result of ``black_litterman.build_taa``.
    """
    expected, vol, cash = taa["expected_return"], taa["vol"], taa["cash"]
    c1, c2, c3 = st.columns(3)                                        # what the views bring, and how far they take the portfolio from the SAA
    c1.metric("Expected return", f"{expected['With views']:.2%}", f"{round(100 * (expected['With views'] - expected['SAA']), 2) + 0.0:+.2f} pts",
              help=f"Expected return per year, with your views weighted by your confidence. Strategic allocation (SAA): {expected['SAA']:.2%}. "
                   "The difference is what your views add if they come true.")
    c2.metric("Tracking error", f"{taa['te']:.2%}",
              help="How far your portfolio is from your SAA: the volatility of the gap between their returns. In a typical year the gap is about "
                   f"this size, up or down. It is not the change of volatility. Budget of your {profile} profile: {taa['te_max']:.0%}.")
    c3.metric("Information ratio", f"{taa['metrics']['information ratio']:.2f}",
              help="Extra return expected from your views per point of tracking error (expected return added divided by tracking error). "
                   "Higher means your views are used more efficiently, according to you.")
    c4, c5, _ = st.columns(3)                                         # the level of risk
    c4.metric("Volatility", f"{vol['With views']:.1%}", f"{round(100 * (vol['With views'] - vol['SAA']), 1) + 0.0:+.1f} pts",
              delta_color="off", delta_arrow="off",
              help=f"How much the portfolio itself moves, per year (SAA: {vol['SAA']:.1%}). The small figure is the change against the SAA. "
                   f"Target of your {profile} profile: {taa['target_vol']:.1%}.")
    c5.metric("Cash", f"{cash['With views']:.0%}", f"{round(100 * (cash['With views'] - cash['SAA']), 1) + 0.0:+.1f} pts",
              delta_color="off", delta_arrow="off",
              help=f"Share of the portfolio kept in cash. It stays the one of your SAA ({cash['SAA']:.0%}): "
                   "your views move weight from one market to another, they do not change how much is invested.")
    if vol["With views"] > taa["target_vol"] + 0.0005:                                          # alert 3
        st.warning(f"With your views the volatility is {vol['With views']:.1%}, above the {taa['target_vol']:.1%} target of your {profile} profile.",
                   title="More risk than your target")


def sector_detail(taa):
    """Inside US Large Cap: the weight of each S&P 500 sector, in the SAA and with the views.

    Shown only when the views change how US Large Cap is split between its sectors (a sector view does; a view on
    US Large Cap as a whole moves all its sectors together and keeps the split).
    """
    sectors = taa["sectors"]
    share = sectors[["SAA", "With views"]] / sectors[["SAA", "With views"]].sum()     # share of each sector in US Large Cap
    if (share["With views"] - share["SAA"]).abs().max() < 0.0005:
        return
    table = pd.DataFrame({
        "SAA": 100 * sectors["SAA"], "With views": 100 * sectors["With views"],
        "Change, points": (100 * (sectors["With views"] - sectors["SAA"])).round(1) + 0.0,              # + 0.0: no "-0.0"
        "Share, SAA": 100 * share["SAA"], "Share, with views": 100 * share["With views"],
        "Return, assumed": 100 * sectors["Prior"], "Return, with views": 100 * sectors["Posterior"],
    })
    table.index = [name.removeprefix("US ").removesuffix(" Sector") for name in table.index]
    top = float(table[["SAA", "With views"]].max().max())
    st.markdown("**Inside US Large Cap: the S&P 500 sectors**")
    st.dataframe(
        table, width="stretch", height=38 + 35 * len(table), alt="Table of the weight of each S&P 500 sector, in the SAA and with your views",
        column_config={
            "SAA": st.column_config.ProgressColumn("Weight, SAA", format="%.1f%%", min_value=0, max_value=top),
            "With views": st.column_config.ProgressColumn("Weight with views", format="%.1f%%", min_value=0, max_value=top),
            "Change, points": st.column_config.NumberColumn("Change, points", format="%+.1f"),
            "Share, SAA": st.column_config.NumberColumn("Share of US Large Cap, SAA", format="%.1f%%"),
            "Share, with views": st.column_config.NumberColumn("Share, with views", format="%.1f%%"),
            "Return, assumed": st.column_config.NumberColumn("Return assumed", format="%.1f%%"),
            "Return, with views": st.column_config.NumberColumn("Return with views", format="%.1f%%"),
        },
    )
    st.caption("Weights in points of the whole portfolio; shares in % of US Large Cap. In the SAA the sectors have "
               "their S&P 500 weights: a sector view moves weight from one sector to another.")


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

