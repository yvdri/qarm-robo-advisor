"""Invariant tests for src/data.py (docs/METHODOLOGY.md, "Tests de cohérence")."""

import pytest

pytestmark = pytest.mark.skip(reason="src/data.py not implemented yet")


def test_usd_client_returns_are_unchanged():
    """A client in USD gets the USD returns of the ETFs unchanged."""
