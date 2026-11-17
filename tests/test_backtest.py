"""Invariant tests for src/backtest.py (docs/METHODOLOGY.md, "Tests de cohérence")."""

import pytest

pytestmark = pytest.mark.skip(reason="src/backtest.py not implemented yet")


def test_no_look_ahead():
    """No data posterior to t is used to compute the weights of date t."""
