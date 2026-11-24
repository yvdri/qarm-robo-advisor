"""Page 2 - market views. Interface only: read inputs, call ``src/``, display.

The views are kept in st.session_state["view_specs"] (a list of {"id", "a", "b", "size", "confidence"}).
The Portfolio page reads them too (ui.client_views) and shows what they do to the weights.
"""

import streamlit as st

import ui
from src import black_litterman as bl

MAX_VIEWS = 5
STRENGTH_LABELS = {f"{name} (+{size:.0%})": size for name, size in bl.STRENGTHS.items()}


ui.page_label("2 · Your views")

if "profile" not in st.session_state:   # questionnaire not filled yet
    st.info("Start with the questionnaire: your views are added to your portfolio, which depends on your profile.")
    if st.button("Go to the questionnaire →", type="primary"):
        st.switch_page("app_pages/1_Profile.py")
    st.stop()

profile = st.session_state["profile"]
currency = st.session_state["currency"]
res = ui.get_saa(currency)
baskets = bl.view_baskets(res, profile)                               # what a view can talk about: the classes, the markets, the sectors, the portfolio
classes, lines, sectors = list(res["A"].columns), list(res["A"].index), list(bl.SECTORS)
te_max = bl.TE_MAX[profile]
prior = ui.get_taa(currency, profile, ())["returns_held"]["Prior"]   # returns that the SAA assumes, for each line held (sectors apart)


def comparable(name):
    """What a view on name can be compared with: another class, another market, another sector, or the rest of the portfolio."""
    return [other for other in classes + lines + sectors + [bl.PORTFOLIO] if bl.can_compare(name, other, baskets)]


def name_label(name):
    if name == bl.PORTFOLIO:
        return "Portfolio (your whole SAA)"
    return f"{name} (asset class)" if name in classes else f"{name} (S&P 500)" if name in sectors else name


def effect_text(a, b):
    """What the portfolio does if the view is followed."""
    if b == bl.PORTFOLIO:
        return f"{a} ↑, everything else ↓ in proportion to your SAA"
    if a == bl.PORTFOLIO:
        return f"{b} ↓, everything else ↑ in proportion to your SAA"
    return f"{a} ↑, {b} ↓, the rest does not move"


def add_view(a, b, size):
    """Adds a view (callback of the button): at most MAX_VIEWS, two different markets of the same level, each view once."""
    specs = st.session_state["view_specs"]
    if len(specs) >= MAX_VIEWS:
        st.session_state["views_message"] = f"{MAX_VIEWS} views at most: remove one first."
    elif not bl.can_compare(a, b, baskets):
        st.session_state["views_message"] = "Pick two different asset classes, two different markets, two different sectors, or one choice and the portfolio."
    elif any(spec["a"] == a and spec["b"] == b for spec in specs):
        st.session_state["views_message"] = "You already added this view."
    else:
        st.session_state["view_counter"] = st.session_state.get("view_counter", 0) + 1
        specs.append({"id": st.session_state["view_counter"], "a": a, "b": b, "size": size, "confidence": 0.5})
        st.session_state["views_message"] = ""


def add_custom_view():
    """Callback of the button "Add this view": reads the widgets of the builder."""
    add_view(st.session_state["new_a"], st.session_state["new_b"], STRENGTH_LABELS[st.session_state["new_strength"]])


def remove_view(view_id):
    st.session_state["view_specs"] = [spec for spec in st.session_state["view_specs"] if spec["id"] != view_id]
    st.session_state["views_message"] = ""


specs = st.session_state.setdefault("view_specs", [])
st.session_state.setdefault("views_message", "")

# A view about a line that this client does not hold (e.g. Swiss bonds, after a change of currency) is removed
valid = [spec for spec in specs if spec["b"] is not None and bl.can_compare(spec["a"], spec["b"], baskets)]
if len(valid) < len(specs):
    st.info(f"{len(specs) - len(valid)} view(s) removed: they do not apply to a {currency} client.")
    st.session_state["view_specs"] = specs = valid

st.subheader("What do you think the markets will do?")
st.caption(f"Add up to {MAX_VIEWS} views: a market, an asset class or a sector that you expect to beat another one, with your own confidence. "
           f"Whatever you choose, your portfolio never moves further than {te_max:.0%} (tracking error) away from your {profile} strategic allocation.")

# ---- Add a view -----------------------------------------------------------------------------------
with st.container(border=True):
    options = classes + lines + sectors + [bl.PORTFOLIO]
    with st.container(horizontal=True, vertical_alignment="bottom"):
        a = st.selectbox("Market", options, index=options.index("Emerging Markets Equity"), format_func=name_label, key="new_a")
        st.markdown("**beats**")
        others = comparable(a)                                        # a class against a class, a market against a market, a sector against a sector, or the portfolio
        if st.session_state.get("new_b") not in others:               # a changed from a class to a market (or back): pick again
            st.session_state.pop("new_b", None)
        b = st.selectbox("Other market", others, index=others.index("US Large Cap Equity") if "US Large Cap Equity" in others else 0,
                         format_func=name_label, key="new_b")
    st.caption(f"Your portfolio assumes {a} to beat {b} by {bl.assumed_return(a, b, prior, baskets):+.1%} per year. "
               "The strength is how much more than that you expect.")
    st.segmented_control("Strength", list(STRENGTH_LABELS), default=list(STRENGTH_LABELS)[1], required=True, key="new_strength")
    st.button("Add this view", icon=":material/add:", on_click=add_custom_view)
    if st.session_state["views_message"]:
        st.warning(st.session_state["views_message"])

# ---- Your views: strength and confidence of each one ---------------------------------------------
st.markdown(f"**Your views** ({len(specs)} of {MAX_VIEWS})")
if not specs:
    st.caption("No view yet.")
slots = []                                                            # one slot under each view, filled when the new returns are known (below)
for spec in specs:
    view_id = spec["id"]
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown(f"**{spec['a']} beats {spec['b']}**")
            st.button("Remove", icon=":material/close:", key=f"remove_{view_id}", on_click=remove_view, args=(view_id,))
        left, right = st.columns(2)
        size = left.slider("Strength, % per year more than assumed", 0.0, 8.0, min(round(100 * spec["size"], 1), 8.0), 0.5,
                           format="%.1f%%", key=f"size_{view_id}")
        confidence = right.slider("Confidence", 0, 100, round(100 * spec["confidence"]), 5, format="%d%%", key=f"confidence_{view_id}")
        right.caption("0% ignores the view, 100% imposes it.")
        spec["size"], spec["confidence"] = size / 100, confidence / 100
        slots.append((spec, st.container()))

# ---- What the views change ------------------------------------------------------------------------
views = ui.client_views(res)                                          # the views of the client, with the values of the sliders above
taa = ui.get_taa(currency, profile, tuple(views))

for spec, slot in slots:                                              # under each view: what the SAA assumes, what you say, what Black-Litterman gives, what the portfolio does
    n = bl.view_summary(spec["a"], spec["b"], spec["size"], taa["returns_held"]["Prior"], taa["returns_held"]["Posterior"], baskets)
    with slot:
        st.caption(f"**Our SAA assumes:** {spec['a']} {n['return_a']:.1%} · {spec['b']} {n['return_b']:.1%} → gap of {n['assumed']:+.1%} per year")
        st.caption(f"**Your view:** {spec['size']:.1%} more → target gap of {n['target']:+.1%} per year")
        st.caption(f"**After Black-Litterman:** gap of {n['posterior']:+.1%} per year, with all your views and their confidence")
        st.caption(f"**Effect:** {effect_text(spec['a'], spec['b'])}")

st.divider()
st.subheader("What your views change")
if not any(view.confidence > 0 for view in views):
    st.info("No view yet: your portfolio stays exactly your strategic allocation.")
else:
    ui.views_effect(taa, profile)                                     # expected return, tracking error, information ratio, volatility, alert 3

st.write("")
if st.button("See my portfolio →", type="primary"):
    st.switch_page("app_pages/3_Portfolio.py")
