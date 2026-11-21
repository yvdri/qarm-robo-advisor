"""Page 4 - analyses. Interface only: read inputs, call ``src/``, display."""

import streamlit as st

st.set_page_config(page_title="Analyses", layout="wide")

st.title("4 · Analyses")
st.write("This page will contain:")
st.markdown(
    """
- the **stress tests** (2008 financial crisis, Covid in March 2020, 2022);
- the **probability of loss** over the horizon, with Gaussian VaR and ES;
- the **backtest** (60-month rolling window, quarterly rebalancing, turnover and costs)
  of the SAA alone, of the SAA + momentum Black-Litterman and of a simple benchmark.
"""
)
st.info("Skeleton: no logic yet.")
