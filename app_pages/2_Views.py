"""Page 2 - market views. Interface only: read inputs, call ``src/``, display."""

import streamlit as st

st.set_page_config(page_title="Views", layout="wide")

st.title("2 · Market views")
st.write("This page will contain:")
st.markdown(
    """
- the input of **absolute or relative views**, with a **confidence slider** from 0 to 100%;
- otherwise, automatically generated **momentum views**;
- the effect of the views on expected returns (prior against posterior).
"""
)
st.info("Skeleton: no logic yet.")
