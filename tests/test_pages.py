"""Smoke tests of the pages of the app, without a browser (Streamlit AppTest): each page runs without an exception."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src import black_litterman as bl
from src import profile, risk, saa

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


def add_this_view(at):
    [button for button in at.button if button.label == "Add this view"][0].click().run()


def test_views_page_adds_a_view_and_shows_its_effect():
    at = run_page("2_Views.py")
    assert not at.metric                                         # no view yet: nothing to show
    add_this_view(at)                                            # the builder starts with Equity against Gov. Bonds
    assert not at.exception
    assert len(at.session_state["view_specs"]) == 1
    assert not at.metric                                         # the figures are on the second screen
    at = [button for button in at.button if button.label == "Review portfolio impact →"][0].click().run()
    assert not at.exception
    assert [metric.label for metric in at.metric] == ["Expected return", "Expected volatility", "Tracking error", "Information ratio"]
    tracking_error = float(at.metric[2].value.strip("%")) / 100
    assert 0 < tracking_error <= 0.02                            # inside the budget of the Balanced profile
    helps = {metric.label: metric.help for metric in at.metric}  # each figure has a short help
    assert all(helps.values())
    assert "not the change of volatility" in helps["Tracking error"]


def test_views_page_has_no_momentum_switch_and_no_quick_views():
    """The momentum view and the one-click views are not offered for now: the builder is the only way to add a view."""
    at = run_page("2_Views.py")
    assert not at.toggle
    assert not [button for button in at.button if str(button.key).startswith("quick_")]
    assert not any("momentum" in markdown.value.lower() for markdown in at.markdown)


def test_the_profile_page_leads_to_the_views_page():
    """AppTest has no navigation: the page that it cannot find is the one the button points to."""
    answers = {question: list(spec["options"])[1] for question, spec in profile.QUESTIONS.items()}
    at = run_page("1_Profile.py", answers=answers, q_step=len(answers))
    assert not at.exception
    next_button = [button for button in at.button if button.label == "Next: my views →"][0]
    assert not [button for button in at.button if "portfolio" in button.label.lower()]
    at = next_button.click().run()
    assert "app_pages/2_Views.py" in at.exception[0].message


def test_the_other_market_is_of_the_same_level():
    """A class is compared with another class, a market with another market, a sector with another sector; each choice can
    also be compared with the portfolio."""
    portfolio = "Portfolio (your whole SAA)"
    at = run_page("2_Views.py")
    at.selectbox(key="new_a").set_value("Equity").run()
    assert not at.exception
    assert set(at.selectbox(key="new_b").options) == {"Gov. Bonds (asset class)", "Credit (asset class)", "Alternatives (asset class)", portfolio}
    at.selectbox(key="new_a").set_value("Gold").run()
    assert not at.exception
    options = at.selectbox(key="new_b").options
    assert "Gold" not in options and portfolio in options and not any("asset class" in option or "S&P 500" in option for option in options)
    at.selectbox(key="new_a").set_value("US Information Technology Sector").run()
    assert not at.exception
    options = at.selectbox(key="new_b").options
    assert len(options) == 11 and portfolio in options and all(option.endswith("Sector (S&P 500)") for option in options if option != portfolio)
    at.selectbox(key="new_a").set_value(portfolio).run()
    assert not at.exception
    assert len(at.selectbox(key="new_b").options) == 12 + 4 + 11           # everything but the portfolio itself


def test_each_view_shows_what_the_saa_assumes_what_you_say_and_what_the_portfolio_does():
    specs = [{"id": 1, "a": "Gold", "b": "Portfolio", "size": 0.02, "confidence": 0.5},
             {"id": 2, "a": "US Information Technology Sector", "b": "US Health Care Sector", "size": 0.02, "confidence": 0.5}]
    at = run_page("2_Views.py", view_specs=specs)
    assert not at.exception
    captions = [caption.value for caption in at.caption]
    for start in ["**Our SAA assumes:** Gold", "**Your view:**", "**After Black-Litterman:**", "**Effect:** Gold ↑, everything else ↓ in proportion to your SAA",
                  "**Effect:** US Information Technology Sector ↑, US Health Care Sector ↓, the rest does not move"]:
        assert any(caption.startswith(start) for caption in captions), start


def test_views_page_refuses_a_sixth_view():
    pairs = [("Gold", "Commodities"), ("Equity", "Gov. Bonds"), ("Europe Equity", "Japan Equity"),
             ("US Information Technology Sector", "US Health Care Sector"), ("Credit", "Alternatives")]
    specs = [{"id": i, "a": a, "b": b, "size": 0.02, "confidence": 0.5} for i, (a, b) in enumerate(pairs, start=1)]
    at = run_page("2_Views.py", view_specs=specs)
    assert len(at.session_state["view_specs"]) == 5
    at.selectbox(key="new_a").set_value("Japan Equity").run()   # the choices of b depend on a
    at.selectbox(key="new_b").set_value("Europe Equity")
    add_this_view(at)
    assert len(at.session_state["view_specs"]) == 5
    assert "5 views at most" in at.session_state["views_message"]


def test_portfolio_page_shows_the_portfolio_with_views():
    specs = [{"id": 1, "a": "Emerging Markets Equity", "b": "US Large Cap Equity", "size": 0.02, "confidence": 0.5}]
    at = run_page("3_Portfolio.py", view_specs=specs)
    assert not at.exception
    assert any("<h1>Meet your portfolio.</h1>" in markdown.value for markdown in at.markdown)
    assert at.subheader[0].value == "Where the capital goes, and where the risk comes from"   # one portfolio, SAA and views together
    assert [metric.label for metric in at.metric] == ["Expected return", "Expected volatility"]   # the effect of the views is on the Views page
    assert all(metric.delta for metric in at.metric)                                             # change against the SAA
    assert not [button for button in at.button if button.label == "Add my views →"]


def test_portfolio_page_without_views_is_the_saa():
    at = run_page("3_Portfolio.py")
    assert not at.exception
    assert [metric.label for metric in at.metric] == ["Expected return", "Expected volatility"]
    assert not any(metric.delta for metric in at.metric)
    assert [button for button in at.button if button.label == "Add my views →"]
    assert at.subheader[0].value == "Where the capital goes, and where the risk comes from"


def test_a_sector_view_shows_the_detail_of_us_large_cap_on_the_portfolio_page_only():
    specs = [{"id": 1, "a": "US Information Technology Sector", "b": "US Health Care Sector", "size": 0.02, "confidence": 0.5}]
    portfolio, views = run_page("3_Portfolio.py", view_specs=specs, portfolio_screen=1), run_page("2_Views.py", view_specs=specs)
    assert not portfolio.exception and not views.exception
    assert "S&P 500 sector allocation" in [subheader.value for subheader in portfolio.subheader]
    assert any("Inside US Large Cap" in markdown.value for markdown in portfolio.markdown)
    assert not any("Inside US Large Cap" in markdown.value for markdown in views.markdown)


SPECS = [{"id": 1, "a": "US Information Technology Sector", "b": "US Health Care Sector", "size": 0.04, "confidence": 0.8}]


@pytest.mark.parametrize("currency", ["USD", "CHF"])
@pytest.mark.parametrize("screen", [0, 1, 2])
def test_every_screen_of_the_portfolio_page_runs(currency, screen):
    assert not run_page("3_Portfolio.py", currency=currency, view_specs=SPECS, portfolio_screen=screen).exception


@pytest.mark.parametrize("currency", ["USD", "CHF"])
@pytest.mark.parametrize("tab", ["Risk analysis", "Diversification", "Stress tests", "Backtest", "Currency"])
def test_every_tab_of_the_analyses_page_runs(tab, currency):
    at = run_page("4_Analyses.py", currency=currency, view_specs=SPECS, analysis_tab=tab)
    assert not at.exception


def test_pages_without_a_profile_send_the_client_to_the_questionnaire():
    for name in ["2_Views.py", "3_Portfolio.py", "4_Analyses.py"]:
        at = AppTest.from_file(str(PAGES / name), default_timeout=120)
        at.session_state["profile"] = "Balanced"                 # no currency yet
        at.run()
        assert not at.exception, name
        assert at.info, name


def test_the_history_screen_names_the_three_crises():
    at = run_page("3_Portfolio.py", portfolio_screen=2)
    assert not at.exception
    labels = [metric.label for metric in at.metric]
    assert labels[0] == "100 CHF invested in Nov 2001" and labels[-3:] == list(risk.CRISES)
