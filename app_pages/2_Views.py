"""Client views: conviction entry on one screen and portfolio impact on the next."""

import streamlit as st

import ui
from src import black_litterman as bl


MAX_VIEWS = 5
STRENGTH_LABELS = {f"{name} (+{size:.0%})": size for name, size in bl.STRENGTHS.items()}


def _choice_label(name):
    """What the client reads for a choice; the selectors keep the name itself (format_func)."""
    if name == bl.PORTFOLIO:
        return "Portfolio (your whole SAA)"
    if name in bl.SECTORS:
        return f"{name} (S&P 500)"
    if bl.level(name) == "class":
        return f"{name} (asset class)"
    return ui.line_name(name, st.session_state.get("currency", "USD"))


def _effect_text(a, b):
    if b == bl.PORTFOLIO:
        return f"{a} ↑, everything else ↓ in proportion to your SAA"
    return f"{a} ↑, {b} ↓, the rest does not move"


def _set_screen(screen):
    st.session_state["views_screen"] = screen


def _remove_view(view_id):
    st.session_state["view_specs"] = [spec for spec in st.session_state.get("view_specs", []) if spec["id"] != view_id]
    if st.session_state.get("editing_view_id") == view_id:
        st.session_state["editing_view_id"] = None


def _edit_view(view_id):
    st.session_state["editing_view_id"] = view_id


def _close_editor():
    st.session_state["editing_view_id"] = None


def _progress(step):
    first = ui.ACCENT
    second = ui.ACCENT if step == 1 else ui.LINE
    st.markdown(
        f"""<div style='display:flex;align-items:center;gap:8px;margin:0 0 24px;'>
        <span style='height:4px;flex:1;border-radius:99px;background:{first};'></span>
        <span style='height:4px;flex:1;border-radius:99px;background:{second};'></span>
        <span style='color:{ui.MUTED};font-size:.78rem;margin-left:8px;'>Step {step + 1} of 2</span>
        </div>""",
        unsafe_allow_html=True,
    )


def _add_view(a, b, size, confidence, baskets):
    specs = st.session_state.setdefault("view_specs", [])
    if len(specs) >= MAX_VIEWS:
        st.session_state["views_message"] = "You can add 5 views at most."
        return
    if not bl.can_compare(a, b, baskets):
        st.session_state["views_message"] = "Choose two comparable markets."
        return
    if any(spec["a"] == a and spec["b"] == b for spec in specs):
        st.session_state["views_message"] = "This view is already in your convictions."
        return
    counter = st.session_state.get("view_counter", 0) + 1
    st.session_state["view_counter"] = counter
    specs.append({"id": counter, "a": a, "b": b, "size": size, "confidence": confidence})
    st.session_state["views_message"] = ""


st.markdown(
    f"""<style>
    .views-meta {{ color:{ui.MUTED}; font-size:.84rem; margin:4px 0 20px; }}
    .view-card {{ padding:14px 16px; border:1px solid {ui.LINE}; border-radius:16px;
                  background:rgba({ui.ACCENT_RGB},.035); margin-bottom:10px; }}
    .view-card-title {{ color:{ui.TEXT}; font-weight:600; font-size:.96rem; }}
    .view-card-sub {{ color:{ui.MUTED}; font-size:.78rem; margin-top:3px; }}
    .view-value-label {{ color:{ui.MUTED}; font-size:.68rem; text-transform:uppercase; letter-spacing:.08em; }}
    .view-value {{ color:{ui.TEXT}; font-size:1.02rem; font-weight:600; }}
    [data-testid="stMetric"] {{ min-height:126px; }}
    [class*="st-key-impact-"] {{ min-height:188px; }}
    [class*="st-key-impact-"] [data-testid="stMetric"] {{ min-height:112px; }}
    .impact-card .usage-label {{ color:{ui.MUTED}; font-size:.78rem; margin:.2rem 0 .35rem; }}
    </style>""",
    unsafe_allow_html=True,
)

ui.page_label("2 · Your views")

ui.require_profile()

profile = st.session_state["profile"]
currency = st.session_state["currency"]
screen = st.session_state.setdefault("views_screen", 0)
st.session_state.setdefault("editing_view_id", None)
st.session_state.setdefault("view_specs", [])

res = ui.get_saa(currency, ui.exclusions())
baskets = bl.view_baskets(res, profile)
classes = list(res["A"].columns)
lines = list(res["A"].index)
te_max = bl.TE_MAX[profile]

# A currency change can make a previously stored market unavailable. Keep the remaining views valid.
st.session_state["view_specs"] = [
    spec for spec in st.session_state["view_specs"]
    if spec["a"] in baskets.columns and (spec["b"] is None or spec["b"] in baskets.columns)
]
specs = st.session_state["view_specs"]
n_active = sum(spec["confidence"] > 0 for spec in specs)   # a view with a confidence of 0 is ignored by Black-Litterman

st.title("Make your convictions count." if screen == 0 else "See the impact of your convictions.")
st.markdown(
    "Personalise your portfolio with your market expectations." if screen == 0
    else "Review how your convictions change the portfolio built around your profile."
)
st.markdown(
    f"<div class='views-meta'><b>{profile}</b> profile &nbsp;·&nbsp; {currency} reference currency &nbsp;·&nbsp; "
    f"{te_max:.0%} tracking-error limit" + (f" &nbsp;·&nbsp; {n_active} active view{'s' if n_active != 1 else ''}" if screen else "") + "</div>",
    unsafe_allow_html=True,
)
_progress(screen)

if screen == 0:
    left, right = st.columns([0.9, 1.1], gap="large")
    with left:
        st.subheader("Create a view")
        all_choices = classes + lines + list(bl.SECTORS) + [bl.PORTFOLIO]
        # Preserve order while avoiding duplicate labels in the selector.
        all_choices = list(dict.fromkeys(name for name in all_choices if name in baskets.columns))
        a = st.selectbox("I expect", all_choices, key="new_a", format_func=_choice_label)
        b_choices = [name for name in all_choices if name != a and bl.can_compare(a, name, baskets)]
        b = st.selectbox("to outperform", b_choices, key="new_b", format_func=_choice_label,
                         help="Only what your portfolio holds: a view sells it, and we never sell what you do not have.")
        prior = ui.get_taa(currency, profile, (), ui.exclusions())['returns_held']['Prior']
        assumed = bl.assumed_return(a, b, prior, baskets)
        st.markdown(f"**Initial annual return gap**  \n<span style='font-size:1.35rem;color:{ui.TEXT};'>{assumed:+.2%}</span>", unsafe_allow_html=True)
        st.caption("Strength is the additional annual return you expect on top of this initial gap.")
        strength_label = st.radio("How strong is your conviction?", list(STRENGTH_LABELS), key="new_strength", horizontal=True)
        strength = STRENGTH_LABELS[strength_label]
        target = assumed + strength
        st.markdown(f"**Expected relative return after your view**  \n<span style='font-size:1.15rem;color:{ui.TEXT};'>{target:+.2%} per year</span>", unsafe_allow_html=True)
        confidence_pct = st.slider("Confidence", 0, 100, 50, 5, key="new_confidence")
        if st.button("Add this view", key="add_view", icon=":material/add:", type="primary", width="stretch"):
            _add_view(a, b, strength, confidence_pct / 100, baskets)
            st.rerun()
        if st.session_state.get("views_message"):
            st.warning(st.session_state["views_message"])

    with right:
        st.subheader(f"Your views · {len(specs)} / {MAX_VIEWS}")
        if not specs:
            st.markdown(
                f"<div class='view-card'><div class='view-card-title'>No convictions yet</div>"
                f"<div class='view-card-sub'>Add a market expectation, or review your strategic portfolio without one.</div></div>",
                unsafe_allow_html=True,
            )
        summary_slots = []
        for spec in specs:
            a, b = spec["a"], spec["b"]
            card = st.container(border=True)
            with card:
                top_left, close = st.columns([0.88, 0.12])
                with top_left:
                    st.markdown(f"<div class='view-card-title'>{_choice_label(a)}  ↑  {_choice_label(b)}  ↓</div>", unsafe_allow_html=True)
                    st.markdown(f"<div class='view-card-sub'>+{spec['size']:.1%} strength · {spec['confidence']:.0%} confidence</div>", unsafe_allow_html=True)
                with close:
                    if st.button("", key=f"remove_{spec['id']}", icon=":material/close:", help="Remove this view"):
                        _remove_view(spec["id"])
                        st.rerun()
                if st.session_state.get("editing_view_id") == spec["id"]:
                    with st.expander("Edit view & details", expanded=True):
                        size_pct = st.slider("Strength", 0.0, 8.0, min(round(100 * spec["size"], 1), 8.0), 0.5, key=f"size_{spec['id']}")
                        confidence_pct = st.slider("Confidence", 0, 100, round(100 * spec["confidence"]), 5, key=f"confidence_{spec['id']}")
                        spec["size"] = size_pct / 100
                        spec["confidence"] = confidence_pct / 100
                        if st.button("Done editing", key=f"done_{spec['id']}"):
                            _close_editor()
                            st.rerun()
                else:
                    if st.button("Edit view & details", key=f"edit_{spec['id']}"):
                        _edit_view(spec["id"])
                        st.rerun()
                slot = st.container()
                summary_slots.append((spec, slot))

        views = ui.client_views(res)
        taa = ui.get_taa(currency, profile, tuple(views), ui.exclusions())
        prior = taa["returns_held"]["Prior"]
        posterior = taa["returns_held"]["Posterior"]
        for spec, slot in summary_slots:
            view_a, view_b = spec["a"], spec["b"]
            summary = bl.view_summary(view_a, view_b, spec["size"], prior, posterior, baskets)
            with slot:
                values = st.columns(3)
                for column, label, value in zip(values, ("SAA assumes", "Your view", "After Black-Litterman"),
                                                 (summary["assumed"], summary["target"], summary["posterior"])):
                    column.markdown(f"<div class='view-value-label'>{label}</div><div class='view-value'>{value:+.2%}</div>", unsafe_allow_html=True)
                with st.expander("Technical details", expanded=False):
                    st.caption(f"**Our SAA assumes:** {_choice_label(view_a)} {summary['return_a']:.1%} · {_choice_label(view_b)} {summary['return_b']:.1%} → gap of {summary['assumed']:+.1%} per year")
                    st.caption(f"**Your view:** {spec['size']:.1%} more → target gap of {summary['target']:+.1%} per year")
                    st.caption(f"**After Black-Litterman:** gap of {summary['posterior']:+.1%} per year, with all your views and their confidence")
                    st.caption(f"**Effect:** {_effect_text(view_a, view_b)}")

    st.button("Review portfolio impact →", key="review_impact", type="primary", width="stretch",
              on_click=_set_screen, args=(1,))

else:
    views = ui.client_views(res)
    taa = ui.get_taa(currency, profile, tuple(views), ui.exclusions())
    st.subheader("Portfolio impact")
    if not any(view.confidence > 0 for view in views):
        st.info("No view yet: your portfolio stays exactly your strategic allocation.")
    expected = taa["expected_return"]
    volatility = taa["vol"]
    usage = taa["te"] / te_max if te_max else 0.0

    first_left, first_right = st.columns(2, gap="medium")
    with first_left:
        with st.container(border=True, key="impact-expected-return"):
            st.metric(
                "Expected return",
                f"{expected['With views']:.2%}",
                f"{100 * (expected['With views'] - expected['SAA']):+.2f} pts",
                help=f"Expected return per year. SAA before views: {expected['SAA']:.2%}. The difference is what your views add if they come true.",
            )
            st.caption(f"Before views: {expected['SAA']:.2%}")
    with first_right:
        with st.container(border=True, key="impact-expected-volatility"):
            st.metric(
                "Expected volatility",
                f"{volatility['With views']:.2%}",
                f"{100 * (volatility['With views'] - volatility['SAA']):+.2f} pts",
                delta_color="off",
                delta_arrow="off",
                help=f"How much the portfolio itself moves per year. SAA before views: {volatility['SAA']:.2%}.",
            )
            st.caption(f"Before views: {volatility['SAA']:.2%}")

    second_left, second_right = st.columns(2, gap="medium")
    with second_left:
        with st.container(border=True, key="impact-tracking-error"):
            st.metric(
                "Tracking error",
                f"{taa['te']:.2%}",
                help="How far your portfolio is from your SAA: the volatility of the gap between their returns. It is not the change of volatility.",
            )
            st.markdown(
                f"<div class='usage-label'>Limit {te_max:.2%} · {min(max(usage, 0.0), 1.0):.0%} used</div>",
                unsafe_allow_html=True,
            )
            st.progress(min(max(usage, 0.0), 1.0))
    with second_right:
        with st.container(border=True, key="impact-information-ratio"):
            st.metric(
                "Information ratio",
                f"{taa['metrics']['information ratio']:.2f}",
                help="Extra return expected from your views per point of tracking error. Higher means your views are used more efficiently, according to you.",
            )
            st.caption("Expected return added divided by tracking error.")
    back, forward = st.columns([1, 1])
    with back:
        st.button("← Edit my views", key="edit_views", on_click=_set_screen, args=(0,))
    with forward:
        if st.button("See my portfolio →", key="see_portfolio", type="primary", width="stretch"):
            st.switch_page("app_pages/3_Portfolio.py")
