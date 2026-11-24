"""Home page: short presentation and the "Get started" button. Interface only."""

import streamlit as st

st.write("")
st.write("")
left, _ = st.columns([3, 2])
with left:
    st.caption("QARM II · ETF ROBO-ADVISOR")
    st.title("A portfolio built around your risk, not around a forecast.")
    st.write(
        "Answer six questions, choose your currency, and get a diversified portfolio of equities, bonds, "
        "credit and alternatives, sized to the volatility you can live with."
    )
    st.write("")
    if st.button("Get started →", type="primary"):
        st.switch_page("app_pages/1_Profile.py")

st.write("")
st.write("")
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.subheader("1 · Your profile")
    st.write("A short questionnaire measures how much risk you can afford and how much you are willing to take.")
with c2:
    st.subheader("2 · Your views")
    st.write("Tell us what you think of the markets: your views move the portfolio a little, within a limit set by your profile.")
with c3:
    st.subheader("3 · Your portfolio")
    st.write("Risk is shared across four asset classes, then mixed with cash to reach your target volatility.")
with c4:
    st.subheader("4 · Your analyses")
    st.write("See how today's portfolio would have behaved in 2008, March 2020 and 2022.")
