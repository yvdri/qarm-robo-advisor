"""Page 3 - portfolio. Interface only: read inputs, call ``src/``, display."""

import streamlit as st

st.set_page_config(page_title="Portfolio", layout="wide")

st.title("3 · Recommended portfolio")
st.write("This page will contain:")
st.markdown(
    """
- the **allocation** by ETF and by class, with the investment vehicle and the gap
  between the strategic allocation (SAA) and the final portfolio;
- the **alerts** (profile more aggressive than the questionnaire, contradictory limits,
  volatility above the target);
- the **risk decomposition**: weights against risk contributions, target against achieved
  budget, diversification ratio.
"""
)
st.info("Skeleton: no logic yet.")
