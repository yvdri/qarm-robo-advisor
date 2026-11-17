"""Invariant tests for src/saa.py (docs/METHODOLOGY.md, "Tests de cohérence")."""

import pytest

pytestmark = pytest.mark.skip(reason="src/saa.py not implemented yet")


def test_exact_risk_budgeting_matches_budgets():
    """Without bounds, RC%_i = b_i (tolerance 1e-6); b_i = 1/n gives the ERC portfolio."""


def test_target_volatility_is_reached():
    """sigma(x0) = min(sigma_target, sigma(x_RB))."""
