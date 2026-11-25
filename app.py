"""Entry point of the AXIOM robo-advisor: page setup, shared style and top navigation.

Run with:  streamlit run app.py
Interface only: no financial computation here (that is in ``src/``).
"""

import streamlit as st

import ui

st.set_page_config(page_title="AXIOM · Invest beyond the ordinary", layout="wide")
ui.apply_style()

pages = [
    st.Page("app_pages/0_Home.py", title="Home", default=True),
    st.Page("app_pages/1_Profile.py", title="Profile"),
    st.Page("app_pages/2_Views.py", title="Views"),
    st.Page("app_pages/3_Portfolio.py", title="Portfolio"),
    st.Page("app_pages/4_Analyses.py", title="Analyses"),
]
st.navigation(pages, position="top").run()
