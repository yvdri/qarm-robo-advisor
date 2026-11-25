"""Client views: conviction entry on one screen and portfolio impact on the next."""

import streamlit as st

import ui
from src import black_litterman as bl


MAX_VIEWS = 5
STRENGTH_LABELS = {f"{name} (+{size:.0%})": size for name, size in bl.STRENGTHS.items()}


def _choice_label(name):
    if name == bl.PORTFOLIO:
        return "Portfolio (your whole SAA)"
    if name in bl.SECTORS:
        return f"{name} (Sector (S&P 500))"
    if name in ("Equity", "Gov. Bonds", "Credit", "Alternatives"):
        return f"{name} (asset class)"
    if name == bl.US_LINE:
        return name
    return name


def _raw_choice(label):
    suffixes = (" (Sector (S&P 500))", " (asset class)", " (S&P 500)")
    for suffix in suffixes:
        if label.endswith(suffix):
            return label[: -len(suffix)]
    return bl.PORTFOLIO if label == "Portfolio (your whole SAA)" else label


def _choice_options(names):
    return [_choice_label(name) for name in names]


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


def _add_view(a, b, size, confidence):
    specs = st.session_state.setdefault("view_specs", [])
    baskets = st.session_state["_view_baskets"]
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
    </style>""",
    unsafe_allow_html=True,
)

ui.page_label("AXIOM · Your convictions")

if "profile" not in st.session_state or "currency" not in st.session_state:
    st.title("Make your convictions count.")
    st.info("Complete your profile first to create views.")
    if st.button("Go to questionnaire →", type="primary"):
        st.switch_page("app_pages/1_Profile.py")
    st.stop()

profile = st.session_state["profile"]
currency = st.session_state["currency"]
screen = st.session_state.setdefault("views_screen", 0)
st.session_state.setdefault("editing_view_id", None)
st.session_state.setdefault("view_specs", [])

res = ui.get_saa(currency)
baskets = bl.view_baskets(res, profile)
st.session_state["_view_baskets"] = baskets
classes = list(res["A"].columns)
lines = list(res["A"].index)
te_max = bl.TE_MAX[profile]

# A currency change can make a previously stored market unavailable. Keep the remaining views valid.
st.session_state["view_specs"] = [
    spec for spec in st.session_state["view_specs"]
    if spec["a"] in baskets.columns and (spec["b"] is None or spec["b"] in baskets.columns)
]
specs = st.session_state["view_specs"]

st.title("Make your convictions count." if screen == 0 else "See the impact of your convictions.")
st.markdown(
    "Personalise your portfolio with your market expectations." if screen == 0
    else "Review how your convictions change the portfolio built around your profile."
)
st.markdown(
    f"<div class='views-meta'><b>{profile}</b> profile &nbsp;·&nbsp; {currency} reference currency &nbsp;·&nbsp; "
    f"{te_max:.0%} tracking-error limit" + (f" &nbsp;·&nbsp; {len(specs)} active view{'s' if len(specs) != 1 else ''}" if screen else "") + "</div>",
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
        a_options = [_choice_label(name) if name == bl.PORTFOLIO else name for name in all_choices]
        a_value = st.selectbox("I expect", a_options, key="new_a")
        a = _raw_choice(a_value)
        b_choices = [name for name in all_choices if name != a and bl.can_compare(a, name, baskets)]
        b_label = st.selectbox("to outperform", _choice_options(b_choices), key="new_b")
        b = _raw_choice(b_label)
        prior = ui.get_taa(currency, profile, ())['returns_held']['Prior']
        assumed = bl.assumed_return(a, b, prior, baskets)
        st.markdown(f"**Initial annual return gap**  \n<span style='font-size:1.35rem;color:{ui.TEXT};'>{assumed:+.2%}</span>", unsafe_allow_html=True)
        st.caption("Strength is the additional annual return you expect on top of this initial gap.")
        strength_label = st.radio("How strong is your conviction?", list(STRENGTH_LABELS), key="new_strength", horizontal=True)
        strength = STRENGTH_LABELS[strength_label]
        target = assumed + strength
        st.markdown(f"**Expected relative return after your view**  \n<span style='font-size:1.15rem;color:{ui.TEXT};'>{target:+.2%} per year</span>", unsafe_allow_html=True)
        confidence_pct = st.slider("Confidence", 0, 100, 50, 5, key="new_confidence")
        if st.button("Add this view", key="add_view", icon=":material/add:", type="primary", use_container_width=True):
            _add_view(a, b, strength, confidence_pct / 100)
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
        taa = ui.get_taa(currency, profile, tuple(views))
        prior = taa["returns_held"]["Prior"]
        posterior = taa["returns_held"]["Posterior"]
        for spec, slot in summary_slots:
            view_a, view_b = spec["a"], spec["b"]
            summary = bl.view_summary(view_a, view_b, spec["size"], prior, posterior, baskets)
            with slot:
                values = st.columns(3)
                for column, label, value in zip(values, ("Baseline", "Your view", "BL estimate"),
                                                 (summary["assumed"], summary["target"], summary["posterior"])):
                    column.markdown(f"<div class='view-value-label'>{label}</div><div class='view-value'>{value:+.2%}</div>", unsafe_allow_html=True)
                with st.expander("Technical details", expanded=False):
                    st.caption(f"**Our SAA assumes:** {_choice_label(view_a)} {summary['return_a']:.1%} · {_choice_label(view_b)} {summary['return_b']:.1%} → gap of {summary['assumed']:+.1%} per year")
                    st.caption(f"**Your view:** {spec['size']:.1%} more → target gap of {summary['target']:+.1%} per year")
                    st.caption(f"**After Black-Litterman:** gap of {summary['posterior']:+.1%} per year, with all your views and their confidence")
                    st.caption(f"**Effect:** {_effect_text(view_a, view_b)}")

    st.button("Review portfolio impact →", key="review_impact", type="primary", use_container_width=True,
              on_click=_set_screen, args=(1,))

else:
    views = ui.client_views(res)
    taa = ui.get_taa(currency, profile, tuple(views))
    st.subheader("Portfolio impact")
    if not any(view.confidence > 0 for view in views):
        st.info("No view yet: your portfolio stays exactly your strategic allocation.")
    else:
        ui.views_effect(taa, profile)
        usage = taa["te"] / te_max if te_max else 0.0
        st.markdown(f"**Tracking-error budget** · {taa['te']:.2%} of {te_max:.0%}")
        st.progress(min(max(usage, 0.0), 1.0))
    back, forward = st.columns([1, 1])
    with back:
        st.button("← Edit my views", key="edit_views", on_click=_set_screen, args=(0,))
    with forward:
        if st.button("See my portfolio →", key="see_portfolio", type="primary", use_container_width=True):
            st.switch_page("app_pages/3_Portfolio.py")
