"""Art direction "Signal" of the app, small style helpers and the cached calls to the engine, shared by the pages. Interface only.

Signal: a young neo-broker look. Pure black background, white text, ONE loud accent (acid lime) for
what matters (buttons, main line, equity), big rounded cards, bold Space Grotesk titles and numbers,
Inter for text. Colours are also in .streamlit/config.toml (theme): change both together.
"""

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
    return bl.views_from_specs(st.session_state.get("view_specs", []), bl.view_baskets(res["A"]), momentum_confidence, res["returns"])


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

