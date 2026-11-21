"""Page 1 - questionnaire (one question at a time) and client choices.
Interface only: read inputs, call ``src/``, store them in st.session_state, display."""

import streamlit as st

import ui
from src import profile, saa

QUESTION_IDS = list(profile.QUESTIONS)
N = len(QUESTION_IDS)
PART_LABEL = {"capacity": "Your capacity to take risk", "tolerance": "Your willingness to take risk"}

# Answers and current step are kept in st.session_state, so they are still there when the client comes back.
answers = st.session_state.setdefault("answers", {})
step = st.session_state.setdefault("q_step", 0)   # 0 to N-1: question shown; N: questionnaire done


def go_to(new_step):
    st.session_state["q_step"] = new_step


ui.page_label("1 · Your profile")

# ---- Questionnaire: one question per screen, centred -------------------------------------------
def answer(q, option):
    """Click on an answer: store it and move to the next question."""
    st.session_state["answers"][q] = option
    st.session_state["q_step"] += 1


if step < N:
    st.markdown(   # centred title and question; answers as large cards, highlighted on hover (this screen only)
        f"""<style>
        .stApp h3, [data-testid='stCaptionContainer'] {{ text-align: center; }}
        [class*='st-key-ans_'] button {{ min-height: 46px; padding: 0 22px; border-radius: 999px;
            border: 1px solid {ui.LINE}; background: {ui.PANEL}; transition: all 0.15s ease; }}
        [class*='st-key-ans_'] button p {{ font-size: 0.98rem; font-weight: 400; }}
        [class*='st-key-ans_'] button:hover {{ border-color: {ui.ACCENT}; background: rgba({ui.ACCENT_RGB}, 0.08);
            color: {ui.TEXT}; }}
        [class*='st-key-ans_'] button[kind='primary'] {{ border-color: {ui.ACCENT}; background: rgba({ui.ACCENT_RGB}, 0.14);
            color: {ui.TEXT}; }}
        [class*='st-key-nav_'] button {{ border-radius: 999px; min-height: 40px; border-color: transparent; color: {ui.MUTED}; }}
        [class*='st-key-nav_'] button:hover {{ color: {ui.TEXT}; }}
        [data-testid='stVerticalBlock'] {{ gap: 1.1rem; }}
        </style>""",
        unsafe_allow_html=True,
    )
    ui.progress_dots(step, N, center=True)
    q = QUESTION_IDS[step]
    spec = profile.QUESTIONS[q]
    _, col, _ = st.columns([1, 2, 1])
    with col:
        st.caption(PART_LABEL[spec["part"]].upper())
        st.subheader(spec["text"])
        st.write("")
        for i, option in enumerate(spec["options"]):   # the saved answer, if any, is highlighted
            st.button(option, key=f"ans_{q}_{i}", type="primary" if answers.get(q) == option else "secondary",
                      on_click=answer, args=(q, option), width="stretch")
        st.write("")
        if step > 0:   # clicking an answer moves on by itself: only a way back is needed
            _, back, _ = st.columns([1, 1, 1])
            back.button("← Back", key="nav_back", on_click=go_to, args=(step - 1,), width="stretch")
    st.stop()

# ---- Result ------------------------------------------------------------------------------------
ui.progress_dots(step, N)
recommended, by_capacity, by_tolerance = profile.recommended_profile(answers)
st.session_state["horizon"] = profile.HORIZONS[answers["horizon"]]

st.subheader("Your result")
c1, c2, c3 = st.columns(3)
c1.metric("Capacity to take risk", by_capacity)
c2.metric("Willingness to take risk", by_tolerance)
c3.metric("Recommended profile", recommended)
st.caption("The recommended profile is the more prudent of the two: you need both the means and the will to take risk.")
st.button("← Change my answers", on_click=go_to, args=(0,))

# ---- Choices -----------------------------------------------------------------------------------
st.divider()
st.subheader("Your choices")
col1, col2 = st.columns(2)
with col1:
    if st.session_state.get("last_recommended") != recommended:   # new answers: start from the new recommendation
        st.session_state["profile"] = recommended
        st.session_state["last_recommended"] = recommended
    chosen = st.selectbox("Risk profile", saa.PROFILES, index=saa.PROFILES.index(st.session_state["profile"]))
with col2:
    currency = st.selectbox("Reference currency", saa.CURRENCIES,
                            index=saa.CURRENCIES.index(st.session_state.get("currency", "USD")))
st.session_state["profile"] = chosen
st.session_state["currency"] = currency

if profile.is_more_aggressive(chosen, recommended):   # alert 1
    st.warning(f"You chose a **{chosen}** profile, riskier than the **{recommended}** profile recommended by "
               "the questionnaire. You can keep it, but your portfolio may lose more than you said you could accept.")

st.write("")
if st.button("See my portfolio →", type="primary"):
    st.switch_page("app_pages/3_Portfolio.py")
