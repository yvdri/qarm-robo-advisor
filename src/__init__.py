"""Pure quantitative engine of the QARM II robo-advisor.

Rules (see the README, "Règles d'architecture"):
- No ``import streamlit`` anywhere in this package.
- Pure, testable functions with type hints; docstrings give the formula and the
  course reference (e.g. "LN5 - risk contributions").
- Monthly returns; annualisation is always mu * 12, Sigma * 12, sigma * sqrt(12).

Data conventions (provisional, to confirm when the first module is implemented):
- Weights ``x`` and expected returns (``mu_hat``, ``mu_implied``, ``mu_bar``) are
  ``pd.Series`` indexed by asset name.
- ``Sigma`` is a ``pd.DataFrame`` indexed and labelled by asset name.
- ``x`` holds the risky weights only; cash is ``1 - x.sum()`` and stays out of ``Sigma``.
"""
