"""Visual identity, small style helpers and cached interface calls shared by the pages.

The visual layer is intentionally separate from the financial engine. Colours are also in
``.streamlit/config.toml`` and should be changed there together.
"""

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
CLASS_COLORS = {"Equity": "#8B5CF6", "Gov. Bonds": "#38BDF8",
                "Credit": "#2DD4BF", "Alternatives": "#F5B86B"}

# ---- Type and shape ------------------------------------------------------------------------------
HEAD_FONT = "Space Grotesk"   # titles and numbers
BODY_FONT = "Inter"           # text
RADIUS = "22px"               # cards


def apply_style():
    """Global style: violet surfaces, restrained borders and generous typography."""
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
def exclusions():
    """Lines the client excluded on the Profile page, as a sorted tuple (a key for the cache)."""
    return tuple(sorted(st.session_state.get("exclusions", [])))


@st.cache_data
def get_saa(currency, exclude=()):
    """SAA of the three profiles for one currency and one set of exclusions (computed once, then kept in cache)."""
    return saa.build_saa(currency, exclude=exclude)


@st.cache_data
def get_taa(currency, profile, views, exclude=()):
    """Final portfolio with the views of the client (computed once for each set of views, then kept in cache)."""
    return bl.build_taa(get_saa(currency, exclude), profile, list(views))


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
    c2.metric("Tracking error", f"{taa['te']:.2%}", f"limit {taa['te_max']:.0%}", delta_color="off", delta_arrow="off",
              help="How far your portfolio is from your SAA: the volatility of the gap between their returns. In a typical year the gap is about "
                   f"this size, up or down. It is not the change of volatility. Limit of your {profile} profile: {taa['te_max']:.0%}.")
    c3.metric("Information ratio", f"{taa['metrics']['information ratio']:.2f}",
              help="Extra return expected from your views per point of tracking error (expected return added divided by tracking error). "
                   "Higher means your views are used more efficiently, according to you.")
    c4.metric("Volatility", f"{vol['With views']:.1%}", f"{round(100 * (vol['With views'] - vol['SAA']), 1) + 0.0:+.1f} pts",
              delta_color="off", delta_arrow="off",
              help=f"How much the portfolio itself moves, per year (SAA: {vol['SAA']:.1%}). The small figure is the change against the SAA.")
    if vol["With views"] > vol["SAA"] + 0.0005:                                                 # alert 3
        st.info(f"Your views raise the volatility by {100 * (vol['With views'] - vol['SAA']):.1f} points, "
                f"from {vol['SAA']:.1%} to {vol['With views']:.1%} a year.")


def require_profile():
    """Pages after the questionnaire: send the client back to it until a profile is chosen."""
    if "profile" not in st.session_state or "currency" not in st.session_state:
        st.info("Start with the questionnaire: your portfolio depends on your profile.")
        if st.button("Go to the questionnaire →", type="primary"):
            st.switch_page("app_pages/1_Profile.py")
        st.stop()


def line_name(name, currency):
    """Name shown to the client: the US Treasuries of a CHF or EUR client are hedged (see saa.client_returns)."""
    return f"{name} (hedged)" if name == saa.HEDGED_LINE and currency != "USD" else name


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
