"""Smoke tests of the pages of the app, without a browser (Streamlit AppTest): each page runs without an exception."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src import black_litterman as bl
from src import saa

PAGES = Path(__file__).resolve().parents[1] / "app_pages"


def run_page(name, **state):
    """Runs a page for a Balanced client in CHF; ``state`` adds values to st.session_state."""
    at = AppTest.from_file(str(PAGES / name), default_timeout=120)
    at.session_state["profile"] = "Balanced"
    at.session_state["currency"] = "CHF"
    for key, value in state.items():
        at.session_state[key] = value
    return at.run()


@pytest.mark.parametrize("name", ["0_Home.py", "1_Profile.py", "2_Views.py", "3_Portfolio.py", "4_Analyses.py"])
def test_page_runs_without_an_exception(name):
    assert not run_page(name).exception


def test_views_page_adds_a_quick_view_and_shows_its_effect():
    at = run_page("2_Views.py")
    assert not at.metric                                         # no view yet: nothing to show
    at.button(key="quick_0").click().run()
    assert not at.exception
    assert [metric.label for metric in at.metric] == ["Expected return", "Tracking error", "Information ratio", "Volatility", "Cash"]
    tracking_error = float(at.metric[1].value.strip("%")) / 100
    assert 0 < tracking_error <= 0.02                            # inside the budget of the Balanced profile
    helps = {metric.label: metric.help for metric in at.metric}  # each figure has a short help
    assert all(helps.values())
    assert "not the change of volatility" in helps["Tracking error"]


def test_a_new_absolute_view_starts_above_what_the_portfolio_assumes():
    """The expected return of a new view starts 2% above the return assumed for its market, not at a fixed number."""
    res = saa.build_saa("CHF")
    baskets = bl.view_baskets(res["A"])
    prior = bl.build_taa(res, "Balanced", [])["returns"]["Prior"]
    at = run_page("2_Views.py")
    at.segmented_control(key="new_kind").set_value("returns").run()
    for market in ["Emerging Markets Equity", "Gold", "Equity"]:
        at.selectbox(key="new_a").set_value(market).run()
        starts_at = at.number_input(key=f"new_return_{market}").value
        assert abs(starts_at - 100 * (bl.assumed_return(market, None, prior, baskets) + bl.START_ABOVE)) <= 0.25 + 1e-9      # rounded to 0.5 point
    [button for button in at.button if button.label == "Add this view"][0].click().run()
    card = [caption.value for caption in at.caption if caption.value.startswith("Assumed by your portfolio") and "Your view" in caption.value]
    assert len(card) == 1 and "above that" in card[0]


def test_views_page_refuses_a_sixth_view():
    at = run_page("2_Views.py")
    for i in range(4):
        at.button(key=f"quick_{i}").click().run()
    at.button(key="quick_4").click().run()                       # 5th view
    assert len(at.session_state["view_specs"]) == 5
    at.selectbox(key="new_a").set_value("Japan Equity")
    at.selectbox(key="new_b").set_value("Europe Equity")
    [button for button in at.button if button.label == "Add this view"][0].click().run()
    assert len(at.session_state["view_specs"]) == 5
    assert "5 views at most" in at.session_state["views_message"]


def test_portfolio_page_shows_the_portfolio_with_views():
    specs = [{"id": 1, "a": "Emerging Markets Equity", "b": "US Large Cap Equity", "size": 0.02, "confidence": 0.5}]
    at = run_page("3_Portfolio.py", view_specs=specs)
    assert not at.exception
    assert "With your views" in [subheader.value for subheader in at.subheader]
    assert "Tracking error" in [metric.label for metric in at.metric]
    assert "Expected return" in [metric.label for metric in at.metric]
