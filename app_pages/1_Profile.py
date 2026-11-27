"""Page 1 - questionnaire and client choices. Interface only."""

import streamlit as st

import ui
from src import profile, saa

QUESTION_IDS = list(profile.QUESTIONS)
N = len(QUESTION_IDS)
PART_LABEL = {"capacity": "Your capacity to take risk", "tolerance": "Your willingness to take risk"}

answers = st.session_state.setdefault("answers", {})
step = st.session_state.setdefault("q_step", 0)


def go_to(new_step):
    st.session_state["q_step"] = new_step


def answer(q, option):
    """Click on an answer: store it and move to the next question."""
    st.session_state["answers"][q] = option
    st.session_state["q_step"] += 1


def progress_segments(current_step):
    """Display the six-step progress indicator without changing questionnaire state."""
    segments = []
    for index in range(N):
        state = "complete" if index < current_step else "current" if index == current_step else "upcoming"
        segments.append(f'<span class="progress-segment {state}"></span>')
    label = f"{min(current_step + 1, N)} / {N}" if current_step < N else "Complete"
    st.markdown(
        f'<div class="progress" role="progressbar" aria-valuemin="0" aria-valuemax="{N}" aria-valuenow="{current_step}" aria-label="Questionnaire progress">'
        f'<div class="progress-track">{"".join(segments)}</div><span class="progress-label">{label}</span></div>',
        unsafe_allow_html=True,
    )


ui.page_label("1 · Your profile")

st.markdown(
    f"""
    <style>
    .profile-page {{ padding-top:clamp(.5rem,1.5vh,1.25rem); }}
    .profile-layout {{ min-height:min(590px,72vh); align-items:center; }}
    .profile-copy {{ padding:1rem 1.5rem 1rem 0; }}
    .profile-eyebrow {{ color:{ui.ACCENT}; font:600 .72rem/1 Inter,sans-serif; letter-spacing:.17em; text-transform:uppercase; }}
    .profile-title {{ max-width:540px; margin:.9rem 0 1rem; color:{ui.TEXT}; font:600 clamp(2.7rem,5vw,5.5rem)/.94 'Space Grotesk',sans-serif; letter-spacing:-.07em; }}
    .profile-subtitle {{ max-width:390px; color:{ui.MUTED}; font:400 1.05rem/1.5 Inter,sans-serif; }}
    .question-panel {{ padding:1.25rem 0 1rem; }}
    .progress {{ display:flex; align-items:center; gap:12px; margin:0 0 2rem; }}
    .progress-track {{ display:grid; grid-template-columns:repeat(6,minmax(22px,1fr)); gap:6px; flex:1; }}
    .progress-segment {{ height:4px; border-radius:999px; background:{ui.LINE}; }}
    .progress-segment.complete,.progress-segment.current {{ background:{ui.ACCENT}; }}
    .progress-segment.current {{ box-shadow:0 0 12px rgba({ui.ACCENT_RGB},.75); }}
    .progress-label {{ color:{ui.MUTED}; font:600 .72rem/1 Inter,sans-serif; letter-spacing:.12em; white-space:nowrap; }}
    .question-number {{ color:{ui.ACCENT}; font:600 .75rem/1 Inter,sans-serif; letter-spacing:.16em; text-transform:uppercase; }}
    .question-title {{ margin:.7rem 0 1.45rem; color:{ui.TEXT}; font:600 clamp(1.55rem,2.4vw,2.35rem)/1.05 'Space Grotesk',sans-serif; letter-spacing:-.045em; }}
    [class*='st-key-ans_'] button {{ min-height:44px; padding:0 18px; border-radius:999px; border:1px solid {ui.LINE}; background:{ui.PANEL}; transition:all .15s ease; }}
    [class*='st-key-ans_'] button:hover {{ border-color:{ui.ACCENT}; background:rgba({ui.ACCENT_RGB},.08); color:{ui.TEXT}; transform:translateY(-1px); }}
    .result {{ padding-top:clamp(.5rem,1.5vh,1.25rem); }}
    .result-title {{ margin:.7rem 0 .4rem; color:{ui.TEXT}; font:600 clamp(2.5rem,5vw,5rem)/.94 'Space Grotesk',sans-serif; letter-spacing:-.07em; }}
    .result-copy {{ color:{ui.MUTED}; font:1rem/1.5 Inter,sans-serif; }}
    .recommended-card {{ padding:1rem 1.2rem 1.1rem; border:1px solid {ui.ACCENT}; border-radius:16px; background:linear-gradient(110deg,rgba({ui.ACCENT_RGB},.16),rgba(24,17,37,.82)); }}
    .recommended-card-header {{ display:flex; align-items:center; gap:.75rem; }}
    .recommended-icon {{ width:34px; height:34px; display:grid; place-items:center; border:1px solid {ui.ACCENT}; border-radius:50%; color:{ui.ACCENT}; font:600 1rem/1 'Space Grotesk',sans-serif; }}
    .recommended-label {{ color:{ui.MUTED}; font:600 .68rem/1 Inter,sans-serif; letter-spacing:.12em; text-transform:uppercase; }}
    .recommended-name {{ margin-top:.35rem; color:{ui.TEXT}; font:600 clamp(1.8rem,3vw,2.7rem)/1 'Space Grotesk',sans-serif; }}
    .profile-scale {{ display:grid; grid-template-columns:repeat(3,1fr); gap:6px; margin-top:1.15rem; }}
    .profile-scale-segment {{ height:7px; border-radius:99px; background:{ui.LINE}; }}
    .profile-scale-segment.active {{ background:{ui.ACCENT}; box-shadow:0 0 12px rgba({ui.ACCENT_RGB},.55); }}
    .profile-scale-labels {{ display:grid; grid-template-columns:repeat(3,1fr); margin-top:.4rem; color:{ui.MUTED}; font:.68rem/1 Inter,sans-serif; }}
    .profile-scale-labels span:nth-child(2) {{ text-align:center; }}
    .profile-scale-labels span:last-child {{ text-align:right; }}
    .secondary-cards {{ display:grid; grid-template-columns:repeat(2,1fr); gap:1rem; margin-top:1rem; }}
    .secondary-card {{ min-height:82px; padding:.9rem 1.1rem; background:rgba(24,17,37,.72); border:1px solid {ui.LINE}; border-radius:16px; }}
    .secondary-card-label {{ color:{ui.MUTED}; font:600 .68rem/1 Inter,sans-serif; letter-spacing:.12em; text-transform:uppercase; }}
    .secondary-card-value {{ margin-top:.45rem; color:{ui.TEXT}; font:600 1.15rem/1 'Space Grotesk',sans-serif; }}
    .recommendation-rule {{ margin-top:1rem; color:{ui.MUTED}; font:.88rem/1.45 Inter,sans-serif; }}
    .make-yours {{ margin-top:1.15rem; padding-top:1rem; border-top:1px solid {ui.LINE}; }}
    .make-yours h2 {{ margin:0 0 .35rem; color:{ui.TEXT}; font:600 1.75rem/1 'Space Grotesk',sans-serif; letter-spacing:-.05em; }}
    @media (max-width:850px) {{ .profile-layout {{ min-height:0; }} .profile-copy {{ padding-right:0; }} }}
    </style>
    """,
    unsafe_allow_html=True,
)

if step < N:
    left, right = st.columns([1, 1.05], gap="large", vertical_alignment="center")
    with left:
        st.markdown(
            '<div class="profile-page profile-copy"><div class="profile-eyebrow">Your profile</div><div class="profile-title">Every investor is different.</div><div class="profile-subtitle">Let\'s understand what matters to you.</div></div>',
            unsafe_allow_html=True,
        )
    with right:
        st.markdown('<div class="question-panel">', unsafe_allow_html=True)
        progress_segments(step)
        q = QUESTION_IDS[step]
        spec = profile.QUESTIONS[q]
        st.markdown(f'<div class="question-number">Question {step + 1} · {PART_LABEL[spec["part"]]}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="question-title">{spec["text"]}</div>', unsafe_allow_html=True)
        for i, option in enumerate(spec["options"]):
            st.button(option, key=f"ans_{q}_{i}", type="primary" if answers.get(q) == option else "secondary", on_click=answer, args=(q, option), width="stretch")
        if step > 0:
            st.write("")
            st.button("← Back", key="nav_back", on_click=go_to, args=(step - 1,), width="stretch")
        st.markdown('</div>', unsafe_allow_html=True)
    st.stop()

recommended, by_capacity, by_tolerance = profile.recommended_profile(answers)

st.markdown('<div class="result">', unsafe_allow_html=True)
progress_segments(step)
st.markdown('<div class="profile-eyebrow">Your profile is ready</div>', unsafe_allow_html=True)
st.markdown('<div class="result-title">Meet your investment profile.</div>', unsafe_allow_html=True)
st.markdown('<div class="result-copy">A profile built from what you can take and what you are ready to take.</div>', unsafe_allow_html=True)
st.write("")

profile_index = profile.PROFILES.index(recommended)
reasons = profile.cap_reasons(answers)                           # a short horizon or a small acceptable loss caps the profile
cap_note = f'<div class="recommendation-rule">It is {recommended} because {" and ".join(reasons)}.</div>' if reasons else ""
scale_segments = "".join(
    f'<span class="profile-scale-segment {"active" if index == profile_index else ""}"></span>'
    for index in range(3)
)
st.markdown(
    f"""
    <div class="recommended-card">
      <div class="recommended-card-header">
        <div class="recommended-icon" aria-hidden="true">•</div>
        <div class="recommended-label">Recommended profile</div>
      </div>
      <div class="recommended-name">{recommended}</div>
      <div class="profile-scale" aria-label="Risk profile scale">{scale_segments}</div>
      <div class="profile-scale-labels"><span>Conservative</span><span>Balanced</span><span>Dynamic</span></div>
    </div>
    <div class="secondary-cards">
      <div class="secondary-card"><div class="secondary-card-label">Risk Capacity</div><div class="secondary-card-value">{by_capacity}</div></div>
      <div class="secondary-card"><div class="secondary-card-label">Risk Willingness</div><div class="secondary-card-value">{by_tolerance}</div></div>
    </div>
    <div class="recommendation-rule">The recommended profile is the more prudent of the two: you need both the means and the will to take risk.</div>
    {cap_note}
    """,
    unsafe_allow_html=True,
)

st.button("← Change my answers", on_click=go_to, args=(0,))

if st.session_state.get("last_recommended") != recommended:
    st.session_state["profile"] = recommended
    st.session_state["last_recommended"] = recommended

st.markdown('<div class="make-yours"><h2>Make it yours.</h2></div>', unsafe_allow_html=True)
choice_left, choice_right = st.columns(2)
with choice_left:
    chosen = st.selectbox("Risk profile", saa.PROFILES, index=saa.PROFILES.index(st.session_state["profile"]))
with choice_right:
    currency = st.selectbox("Reference currency", saa.CURRENCIES, index=saa.CURRENCIES.index(st.session_state.get("currency", "USD")))
st.session_state["profile"] = chosen
st.session_state["currency"] = currency

excluded = st.multiselect(
    "Exclude from my portfolio (optional)", saa.EXCLUDABLE, default=st.session_state.get("exclusions", []),
    help="For example a sector you do not want to finance. The weight of an excluded line goes to the other lines of "
         "its asset class; the share of the risk taken by each class does not change.",
)
try:
    saa.check_exclusions(excluded)
    st.session_state["exclusions"] = excluded
except ValueError as problem:
    st.error(f"{problem} The previous choice is kept.")

if profile.is_more_aggressive(chosen, recommended):
    st.warning(f"You chose a **{chosen}** profile, riskier than the **{recommended}** profile recommended by the questionnaire. You can keep it, but your portfolio may lose more than you said you could accept.")

if st.button("Next: my views →", type="primary", width="stretch"):
    st.switch_page("app_pages/2_Views.py")
