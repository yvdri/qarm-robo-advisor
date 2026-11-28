"""Tests of src/profile.py: questionnaire -> recommended profile."""

import pandas as pd

from src import profile, saa


def answers_with(points):
    """Answers that give the same rank (0 = most prudent) to every question, capped at its last option."""
    return {q: list(spec["options"])[min(points, len(spec["options"]) - 1)] for q, spec in profile.QUESTIONS.items()}


def test_scores_are_between_0_and_1():
    for p in range(4):
        for part in ["capacity", "tolerance"]:
            assert 0 <= profile.score(answers_with(p), part) <= 1


def test_extreme_answers():
    assert profile.recommended_profile(answers_with(0))[0] == "Conservative"
    assert profile.recommended_profile(answers_with(3))[0] == "Dynamic"


def test_recommended_profile_is_the_most_prudent_of_the_two_scores():
    answers = answers_with(3)                                     # very high tolerance and capacity...
    for q, spec in profile.QUESTIONS.items():
        if spec["part"] == "capacity":
            answers[q] = list(spec["options"])[0]                 # ...but no capacity at all
    rec, by_capacity, by_tolerance = profile.recommended_profile(answers)
    assert (by_capacity, by_tolerance, rec) == ("Conservative", "Dynamic", "Conservative")


def test_alert_when_the_chosen_profile_is_riskier():
    assert profile.is_more_aggressive("Dynamic", "Balanced")
    assert not profile.is_more_aggressive("Conservative", "Balanced")


def test_same_profiles_as_the_saa():
    assert profile.PROFILES == saa.PROFILES


def test_a_short_horizon_caps_the_profile_whatever_the_other_answers():
    answers = answers_with(3)
    answers["horizon"] = "In less than 3 years"
    assert profile.recommended_profile(answers) == ("Conservative", "Conservative", "Dynamic")
    assert "less than 3 years" in profile.cap_reasons(answers)[0]
    answers["horizon"] = "In 3 to 7 years"
    assert profile.recommended_profile(answers)[0] == "Balanced"


def test_the_largest_acceptable_loss_caps_the_profile():
    answers = answers_with(3)
    for max_loss, allowed in [("Less than 5%", "Conservative"), ("5% to 15%", "Conservative"), ("15% to 25%", "Balanced"), ("More than 25%", "Dynamic")]:
        answers["max_loss"] = max_loss
        assert profile.recommended_profile(answers)[0] == allowed


def test_no_reason_is_shown_when_no_cap_binds():
    assert profile.cap_reasons(answers_with(3)) == []
    assert profile.cap_reasons(answers_with(0)) == []                # Conservative by its scores already


def test_the_loss_caps_match_the_2008_losses_of_the_saa():
    """A profile is allowed only if its SAA lost less in 2008 than the largest loss the client accepts."""
    data = saa.load_returns()
    worst = pd.concat([(1 + saa.build_saa(cur, data)["history"].loc["2008"]).prod() - 1 for cur in saa.CURRENCIES], axis=1).min(axis=1)
    assert -worst["Conservative"] < 0.15 < -worst["Balanced"] < 0.25 < -worst["Dynamic"]

