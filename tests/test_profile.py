"""Invariant tests for src/profile.py (docs/METHODOLOGY.md section 1)."""

import pytest

pytestmark = pytest.mark.skip(reason="src/profile.py not implemented yet")


def test_recommended_profile_is_the_most_prudent_of_the_two_scores():
    """Recommended profile = min(capacity-based, tolerance-based) in prudence order."""


def test_etf_budgets_sum_to_one_and_are_equal_within_a_class():
    """sum_i b_i = 1 and b_i = B_g / n_g for every ETF of class g."""


def test_budgets_are_renormalised_after_exclusions():
    """Removing ETFs (or a whole class) keeps sum_i b_i = 1 on the remaining universe."""
