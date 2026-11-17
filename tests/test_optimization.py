"""Invariant tests for src/optimization.py (docs/METHODOLOGY.md, "Tests de cohérence")."""

import pytest

pytestmark = pytest.mark.skip(reason="src/optimization.py not implemented yet")


def test_no_views_final_portfolio_equals_saa():
    """Without views, x* = x0 (main consistency test)."""


def test_constraints_are_respected():
    """x >= 0, 1'x <= 1, class bounds respected, TE <= TE*."""
