"""Invariant tests for src/black_litterman.py (docs/METHODOLOGY.md, "Tests de cohérence")."""

import pytest

pytestmark = pytest.mark.skip(reason="src/black_litterman.py not implemented yet")


def test_prior_is_independent_of_cash_share():
    """mu_tilde is identical for two different values of k."""


def test_no_views_posterior_equals_prior():
    """Without views, mu_bar = mu_tilde."""


def test_single_view_moves_view_return_by_confidence_fraction():
    """One view with confidence c: p' mu_bar = p' mu_tilde + c (q - p' mu_tilde)."""


def test_full_confidence_view_is_imposed():
    """Confidence 100%: p' mu_bar = q."""
