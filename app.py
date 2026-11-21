"""Home page of the QARM II robo-advisor (Streamlit entry point).

Interface only: no financial computation here (see the README, "Règles d'architecture").
"""

import streamlit as st

st.set_page_config(page_title="QARM II Robo-Advisor", layout="wide")

st.title("QARM II — ETF Robo-Advisor")
st.write(
    "A tailor-made ETF portfolio for each client: adapted to their profile, "
    "horizon, currency and constraints."
)

st.subheader("How it works")
st.markdown(
    """
1. **Profile**: questionnaire, risk profile, horizon, currency, limits and exclusions.
2. **Views**: your market convictions (optional), with a confidence slider.
3. **Portfolio**: recommended allocation, alerts, risk decomposition.
4. **Analyses**: stress tests, probability of loss, backtest.
"""
)

st.info("Skeleton: the app is under construction, no logic is wired in yet.")
