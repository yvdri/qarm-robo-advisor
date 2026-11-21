"""Page 1 - client profile. Interface only: read inputs, call ``src/``, display."""

import streamlit as st

st.set_page_config(page_title="Profile", layout="wide")

st.title("1 · Client profile")
st.write("This page will contain:")
st.markdown(
    """
- the **questionnaire** (risk capacity and tolerance) and the recommended profile;
- the declared **risk profile** (conservative, neutral, aggressive) and the **horizon**;
- the **reference currency** (CHF, EUR, USD);
- the **limits by asset class** and the **exclusion criteria** (regions, sectors, size);
- **sample clients** that can be loaded in one click for the demo.
"""
)
st.info("Skeleton: no logic yet.")
