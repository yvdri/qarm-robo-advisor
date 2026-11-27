"""Quantitative engine of the QARM II robo-advisor.

Rules (see the README, "Architecture rules"):
- No ``import streamlit`` anywhere in this package.
- Pure, testable functions with a short docstring; each one has at least one test in ``tests/``.
- Monthly returns; annualisation is always mu * 12, Sigma * 12, sigma * sqrt(12).

Conventions:
- ``saa.build_saa`` returns weights and covariances as labelled pandas objects (one label per line or class).
- Weights ``x`` add up to 1: the SAA and the portfolio with views are fully invested (no cash line).
- The 11 S&P 500 sectors are held, and shown as one line "US Large Cap Equity" (see ``saa.by_line``).
"""
