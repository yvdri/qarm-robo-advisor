"""Page 2 - market views. Interface only: read inputs, call ``src/``, display.

The views are kept in st.session_state["view_specs"] (a list of {"id", "a", "b", "size", "confidence"}) and the
momentum view in st.session_state["momentum_spec"]. The Portfolio page reads them too (ui.client_views).
"""

import plotly.graph_objects as go
import streamlit as st

import ui
from src import black_litterman as bl

MAX_VIEWS = 5
STRENGTH_LABELS = {f"{name} (+{size:.0%})": size for name, size in bl.STRENGTHS.items()}
QUICK_VIEWS = [("Emerging Markets Equity", "US Large Cap Equity"), ("Europe Equity", "US Large Cap Equity"),
               ("Equity", "Gov. Bonds"), ("Gov. Bonds", "Equity"), ("Credit", "Gov. Bonds")]   # (a, b): a beats b


ui.page_label("2 · Your views")

if "profile" not in st.session_state:   # questionnaire not filled yet
    st.info("Start with the questionnaire: your views are added to your portfolio, which depends on your profile.")
    if st.button("Go to the questionnaire →", type="primary"):
        st.switch_page("app_pages/1_Profile.py")
    st.stop()

profile = st.session_state["profile"]
currency = st.session_state["currency"]
res = ui.get_saa(currency)
baskets = bl.view_baskets(res)                                        # what a view can talk about: the classes, the markets, the sectors
classes, lines, sectors = list(res["A"].columns), list(res["A"].index), list(bl.SECTORS)
te_max = bl.TE_MAX[profile]
prior = ui.get_taa(currency, profile, ())["returns_held"]["Prior"]   # returns that the SAA assumes, for each line held (sectors apart)


def same_level(name):
    """What a view on name can be compared with: another class, another market, or another sector."""
    return [other for other in classes + lines + sectors if other != name and bl.level(other) == bl.level(name)]


def name_label(name):
    return f"{name} (asset class)" if name in classes else f"{name} (S&P 500)" if name in sectors else name


def add_view(a, b, size):
    """Adds a view (callback of the buttons): at most MAX_VIEWS, two different markets of the same level, each view once."""
    specs = st.session_state["view_specs"]
    if len(specs) >= MAX_VIEWS:
        st.session_state["views_message"] = f"{MAX_VIEWS} views at most: remove one first."
    elif not bl.can_compare(a, b, baskets):
        st.session_state["views_message"] = "Pick two different asset classes, two different markets, or two different sectors."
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
momentum_spec = st.session_state.setdefault("momentum_spec", {"on": False, "confidence": bl.MOMENTUM_CONFIDENCE})
st.session_state.setdefault("views_message", "")

# A view about a line that this client does not hold (e.g. Swiss bonds, after a change of currency) is removed
valid = [spec for spec in specs if spec["b"] is not None and bl.can_compare(spec["a"], spec["b"], baskets)]
if len(valid) < len(specs):
    st.info(f"{len(specs) - len(valid)} view(s) removed: they do not apply to a {currency} client.")
    st.session_state["view_specs"] = specs = valid

st.subheader("What do you think the markets will do?")
st.caption(f"Add up to {MAX_VIEWS} views, each with its own confidence. Whatever you choose, your portfolio never moves "
           f"further than {te_max:.0%} (tracking error) away from your {profile} strategic allocation.")

# ---- Momentum view suggested by the app -----------------------------------------------------------
with st.container(border=True):
    momentum_on = st.toggle("Add the momentum view suggested by the app", value=momentum_spec["on"], key="momentum_on")
    st.caption("The markets that rose the most over the last 12 months (without the last one) keep beating the ones that rose the least.")
    if momentum_on:
        top, bottom = bl.momentum_groups(res["returns"])
        st.write("Top third: " + ", ".join(top))
        st.write("Bottom third: " + ", ".join(bottom))
        momentum_spec["confidence"] = st.slider("Confidence of the momentum view", 0, 100, round(100 * momentum_spec["confidence"]),
                                                5, format="%d%%", key="momentum_confidence") / 100
    momentum_spec["on"] = momentum_on

# ---- Quick views ----------------------------------------------------------------------------------
st.markdown("**Quick views, one click**")
with st.container(horizontal=True):
    for i, (a, b) in enumerate(QUICK_VIEWS):
        st.button(f"{a} beats {b}", key=f"quick_{i}", on_click=add_view, args=(a, b, bl.STRENGTHS["Moderately"]))

# ---- Build your own view --------------------------------------------------------------------------
with st.container(border=True):
    st.markdown("**Or build your own view**")
    options = classes + lines + sectors
    with st.container(horizontal=True, vertical_alignment="bottom"):
        a = st.selectbox("Market", options, index=options.index("Emerging Markets Equity"), format_func=name_label, key="new_a")
        st.markdown("**beats**")
        others = same_level(a)                                        # a class against a class, a market against a market, a sector against a sector
        if st.session_state.get("new_b") not in others:               # a changed from a class to a market (or back): pick again
            st.session_state.pop("new_b", None)
        b = st.selectbox("Other market", others, index=others.index("US Large Cap Equity") if "US Large Cap Equity" in others else 0,
                         format_func=name_label, key="new_b")
    st.caption(f"Your portfolio assumes {a} to beat {b} by {bl.assumed_return(a, b, prior, baskets):+.1%} per year. "
               "The strength is how much more than that you expect. The portfolio buys the first and sells the second, nothing else moves.")
    st.segmented_control("Strength", list(STRENGTH_LABELS), default=list(STRENGTH_LABELS)[1], required=True, key="new_strength")
    st.button("Add this view", icon=":material/add:", on_click=add_custom_view)
    if st.session_state["views_message"]:
        st.warning(st.session_state["views_message"])

# ---- Your views: strength and confidence of each one ---------------------------------------------
st.markdown(f"**Your views** ({len(specs)} of {MAX_VIEWS})")
if not specs:
    st.caption("No view of your own yet.")
for spec in specs:
    view_id = spec["id"]
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown(f"**{spec['a']} beats {spec['b']}**")
            st.button("Remove", icon=":material/close:", key=f"remove_{view_id}", on_click=remove_view, args=(view_id,))
        left, right = st.columns(2)
        assumed = bl.assumed_return(spec["a"], spec["b"], prior, baskets)      # the gap that the SAA assumes
        size = left.slider("Strength, % per year more than assumed", 0.0, 8.0, min(round(100 * spec["size"], 1), 8.0), 0.5,
                           format="%.1f%%", key=f"size_{view_id}")
        left.caption(f"Assumed by your portfolio: {assumed:+.1%} per year. Your view: {assumed + size / 100:+.1%}.")
        confidence = right.slider("Confidence", 0, 100, round(100 * spec["confidence"]), 5, format="%d%%", key=f"confidence_{view_id}")
        right.caption("0% ignores the view, 100% imposes it.")
        spec["size"], spec["confidence"] = size / 100, confidence / 100

# ---- What the views change ------------------------------------------------------------------------
views = ui.client_views(res)                                          # the views of the client, with the values of the sliders above
taa = ui.get_taa(currency, profile, tuple(views))

st.divider()
st.subheader("What your views change")
if not any(view.confidence > 0 for view in views):
    st.info("No view yet: your portfolio stays exactly your strategic allocation.")
else:
    st.progress(min(taa["te"] / te_max, 1.0), text=f"Tracking error: {taa['te']:.2%} of the {te_max:.0%} budget of your profile")
    ui.views_effect(taa, profile)                                                  # expected return, tracking error, information ratio, volatility, cash, alert 3

    returns = taa["returns"]
    tilt = taa["weights"]["With views"] - taa["weights"]["SAA"]
    left, right = st.columns(2)                                         # the two charts show the same markets, in the same order
    with left:
        st.markdown("**Expected return of each market, % per year**")
        fig = go.Figure()
        fig.add_bar(y=returns.index, x=100 * returns["Prior"], orientation="h", name="Assumed", marker_color=ui.MUTED)
        fig.add_bar(y=returns.index, x=100 * returns["Posterior"], orientation="h", name="With your views", marker_color=ui.ACCENT)
        ui.plotly_layout(fig, height=60 + 55 * len(returns))
        fig.update_layout(barmode="group", margin=dict(t=40, b=10, l=10, r=10))
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(fig, width="stretch", config=ui.PLOTLY_CONFIG, alt="Bars of the expected return of the markets moved by your views, before and after")
    with right:
        st.markdown("**Change of weight, points of the portfolio**")
        fig = go.Figure(go.Bar(y=tilt.index, x=100 * tilt.values, orientation="h",
                               marker_color=[ui.ACCENT if value > 0 else ui.NEGATIVE for value in tilt.values]))
        ui.plotly_layout(fig, height=60 + 55 * len(returns))
        fig.update_layout(showlegend=False, margin=dict(t=40, b=10, l=10, r=10))
        fig.update_yaxes(autorange="reversed", showticklabels=False)
        st.plotly_chart(fig, width="stretch", config=ui.PLOTLY_CONFIG, alt="Bars of the change of weight of each market caused by your views")
    ui.sector_detail(taa)                                               # inside US Large Cap, when a view changes its split

    effect = taa["views"].rename(columns={"view": "View"})
    effect[["prior", "target", "confidence", "posterior"]] = 100 * effect[["prior", "target", "confidence", "posterior"]]
    st.dataframe(
        effect.rename(columns={"prior": "Assumed", "target": "Your view", "confidence": "Confidence", "posterior": "Result"}),
        hide_index=True, width="stretch", alt="Table of the views: return assumed by the portfolio, your view, confidence and result",
        column_config={"View": st.column_config.TextColumn(width="large"),
                       "Assumed": st.column_config.NumberColumn(format="%.1f%%"), "Your view": st.column_config.NumberColumn(format="%.1f%%"),
                       "Confidence": st.column_config.NumberColumn(format="%.0f%%"), "Result": st.column_config.NumberColumn(format="%.1f%%")},
    )
    st.caption("The result is a compromise between what the portfolio assumes and your view: the more confident you are, the closer it is to your view.")

st.write("")
if st.button("See my portfolio →", type="primary"):
    st.switch_page("app_pages/3_Portfolio.py")
