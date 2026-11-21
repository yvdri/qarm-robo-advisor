"""Tests for src/profile.py: questionnaire -> recommended profile."""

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
