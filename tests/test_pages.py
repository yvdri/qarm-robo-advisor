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


def test_the_other_market_is_of_the_same_level():
    """A class is compared with another class, a market with another market."""
    at = run_page("2_Views.py")
    at.selectbox(key="new_a").set_value("Equity").run()
    assert not at.exception
    assert set(at.selectbox(key="new_b").options) == {"Gov. Bonds (asset class)", "Credit (asset class)", "Alternatives (asset class)"}
    at.selectbox(key="new_a").set_value("Gold").run()
    assert not at.exception
    options = at.selectbox(key="new_b").options
    assert "Gold" not in options and not any("asset class" in option or "S&P 500" in option for option in options)
    at.selectbox(key="new_a").set_value("US Information Technology Sector").run()
    assert not at.exception
    options = at.selectbox(key="new_b").options
    assert len(options) == 10 and all("Sector (S&P 500)" in option for option in options)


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


def test_a_sector_view_shows_the_detail_of_us_large_cap():
    specs = [{"id": 1, "a": "US Information Technology Sector", "b": "US Health Care Sector", "size": 0.02, "confidence": 0.5}]
    for page in ["2_Views.py", "3_Portfolio.py"]:
        at = run_page(page, view_specs=specs)
        assert not at.exception
        assert any("Inside US Large Cap" in markdown.value for markdown in at.markdown)
