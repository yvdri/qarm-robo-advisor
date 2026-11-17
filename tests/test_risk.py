"""Invariant tests for src/risk.py (docs/METHODOLOGY.md, "Tests de cohérence")."""

import pytest

pytestmark = pytest.mark.skip(reason="src/risk.py not implemented yet")


def test_euler_risk_contributions_sum_to_volatility():
    """sum_i RC_i = sigma(x)."""
