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
               ("Equity", "Gov. Bonds"), ("Gov. Bonds", "Equity"), ("Gold", None)]   # (a, b): a beats b; b = None: a goes up


ui.page_label("2 · Your views")

if "profile" not in st.session_state:   # questionnaire not filled yet
    st.info("Start with the questionnaire: your views are added to your portfolio, which depends on your profile.")
    if st.button("Go to the questionnaire →", type="primary"):
        st.switch_page("app_pages/1_Profile.py")
    st.stop()

profile = st.session_state["profile"]
currency = st.session_state["currency"]
res = ui.get_saa(currency)
baskets = bl.view_baskets(res["A"])                                   # what a view can talk about: the classes and each line
classes, lines = list(res["A"].columns), list(res["A"].index)
te_max = bl.TE_MAX[profile]
prior = ui.get_taa(currency, profile, ())["returns"]["Prior"]        # returns that the SAA assumes, for each line


def name_label(name):
    return f"{name} (asset class)" if name in classes else name


def points(change):
    """A change of a share, in points of the portfolio ("-0.0" is written "0.0")."""
    return f"{round(100 * change, 1) + 0.0:+.1f} pts"


def add_view(a, b, size):
    """Adds a view (callback of the buttons): at most MAX_VIEWS, two different markets, each view once."""
    specs = st.session_state["view_specs"]
    if len(specs) >= MAX_VIEWS:
        st.session_state["views_message"] = f"{MAX_VIEWS} views at most: remove one first."
    elif a == b:
        st.session_state["views_message"] = "Pick two different markets."
    elif any(spec["a"] == a and spec["b"] == b for spec in specs):
        st.session_state["views_message"] = "You already added this view."
    else:
        st.session_state["view_counter"] = st.session_state.get("view_counter", 0) + 1
        specs.append({"id": st.session_state["view_counter"], "a": a, "b": b, "size": size, "confidence": 0.5})
        st.session_state["views_message"] = ""


def add_custom_view():
    """Callback of the button "Add this view": reads the widgets of the builder."""
    a = st.session_state["new_a"]
    if st.session_state["new_kind"] == "returns":
        add_view(a, None, st.session_state[f"new_return_{a}"] / 100)
    else:
        add_view(a, st.session_state["new_b"], STRENGTH_LABELS[st.session_state["new_strength"]])


def remove_view(view_id):
    st.session_state["view_specs"] = [spec for spec in st.session_state["view_specs"] if spec["id"] != view_id]
    st.session_state["views_message"] = ""


specs = st.session_state.setdefault("view_specs", [])
momentum_spec = st.session_state.setdefault("momentum_spec", {"on": False, "confidence": bl.MOMENTUM_CONFIDENCE})
st.session_state.setdefault("views_message", "")

# A view about a line that this client does not hold (e.g. Swiss bonds, after a change of currency) is removed
valid = [spec for spec in specs if spec["a"] in baskets.columns and (spec["b"] is None or spec["b"] in baskets.columns)]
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
        weights = bl.momentum_view(res["returns"]).weights
        st.write("Top third: " + ", ".join(name for name, weight in weights if weight > 0))
        st.write("Bottom third: " + ", ".join(name for name, weight in weights if weight < 0))
        momentum_spec["confidence"] = st.slider("Confidence of the momentum view", 0, 100, round(100 * momentum_spec["confidence"]),
                                                5, format="%d%%", key="momentum_confidence") / 100
    momentum_spec["on"] = momentum_on

# ---- Quick views ----------------------------------------------------------------------------------
st.markdown("**Quick views, one click**")
with st.container(horizontal=True):
    for i, (a, b) in enumerate(QUICK_VIEWS):
        size = 0.02 if b else round(200 * (baskets[a] @ prior + 0.02)) / 200      # a view on the return itself starts 2% above what is assumed
        st.button(f"{a} beats {b}" if b else f"{a} goes up", key=f"quick_{i}", on_click=add_view, args=(a, b, size))

# ---- Build your own view --------------------------------------------------------------------------
with st.container(border=True):
    st.markdown("**Or build your own view**")
    options = classes + lines
    with st.container(horizontal=True, vertical_alignment="bottom"):
        a = st.selectbox("Market", options, index=options.index("Emerging Markets Equity"), format_func=name_label, key="new_a")
        kind = st.segmented_control("Your view", ["beats", "returns"], default="beats", required=True, key="new_kind")
        if kind == "beats":
            b = st.selectbox("Other market", options, index=options.index("US Large Cap Equity"), format_func=name_label, key="new_b")
        else:
            st.number_input("Expected return, % per year", -20.0, 40.0, round(200 * (baskets[a] @ prior + 0.02)) / 2, 0.5, key=f"new_return_{a}")   # starts 2% above what is assumed for this market
    if kind == "beats":
        st.caption(f"Your portfolio assumes {a} to beat {b} by {(baskets[a] - baskets[b]) @ prior:+.1%} per year. "
                   "The strength is how much more than that you expect.")
        st.segmented_control("Strength", list(STRENGTH_LABELS), default=list(STRENGTH_LABELS)[1], required=True, key="new_strength")
    else:
        st.caption(f"Your portfolio assumes {baskets[a] @ prior:.1%} per year for {a}.")
    st.button("Add this view", icon=":material/add:", on_click=add_custom_view)
    if st.session_state["views_message"]:
        st.warning(st.session_state["views_message"])

# ---- Your views: strength and confidence of each one ---------------------------------------------
st.markdown(f"**Your views** ({len(specs)} of {MAX_VIEWS})")
if not specs:
    st.caption("No view of your own yet.")
for spec in specs:
    view_id = spec["id"]
    relative = spec["b"] is not None
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown(f"**{spec['a']} beats {spec['b']}**" if relative else f"**{spec['a']} returns**")
            st.button("Remove", icon=":material/close:", key=f"remove_{view_id}", on_click=remove_view, args=(view_id,))
        left, right = st.columns(2)
        if relative:
            assumed = (baskets[spec["a"]] - baskets[spec["b"]]) @ prior
            size = left.slider("Strength, % per year more than assumed", 0.0, 8.0, min(round(100 * spec["size"], 1), 8.0), 0.5,
                               format="%.1f%%", key=f"size_{view_id}")
            left.caption(f"Assumed by your portfolio: {assumed:+.1%} per year. Your view: {assumed + size / 100:+.1%}.")
        else:
            assumed = baskets[spec["a"]] @ prior
            size = left.slider("Expected return, % per year", -10.0, 30.0, min(max(round(100 * spec["size"], 1), -10.0), 30.0), 0.5,
                               format="%.1f%%", key=f"size_{view_id}")
            gap = size / 100 - assumed                                    # your view against what the portfolio assumes
            direction = "in line with what your portfolio assumes." if abs(gap) < 0.0005 else (
                f"{abs(gap) * 100:.1f} points {'above' if gap > 0 else 'below'} that: the view pushes its weight {'up' if gap > 0 else 'down'}.")
            left.caption(f"Assumed by your portfolio: {assumed:.1%} per year. Your view: {size / 100:.1%}, {direction}")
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
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tracking error", f"{taa['te']:.2%}")
    c2.metric("Volatility", f"{taa['vol']['With views']:.1%}", points(taa["vol"]["With views"] - taa["vol"]["SAA"]), delta_color="off", delta_arrow="off")
    c3.metric("Cash", f"{taa['cash']['With views']:.0%}", points(taa["cash"]["With views"] - taa["cash"]["SAA"]), delta_color="off", delta_arrow="off")
    c4.metric("Information ratio", f"{taa['metrics']['information ratio']:.2f}", help="Extra return expected from the views, per unit of tracking error.")
    if taa["vol"]["With views"] > taa["target_vol"] + 0.0005:                                   # alert 3
        st.warning(f"With your views the volatility is {taa['vol']['With views']:.1%}, above the {taa['target_vol']:.1%} target of your "
                   f"{profile} profile.", title="More risk than your target")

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
