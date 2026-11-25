"""Page 1 - AXIOM questionnaire and client choices. Interface only."""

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


def answer(q, option):
    """Click on an answer: store it and move to the next question."""
    st.session_state["answers"][q] = option
    st.session_state["q_step"] += 1


def progress_segments(current_step):
    """Display the six-step progress indicator without changing questionnaire state."""
    segments = []
    for index in range(N):
        state = "complete" if index < current_step else "current" if index == current_step else "upcoming"
        segments.append(f'<span class="axiom-progress-segment {state}"></span>')
    label = f"{min(current_step + 1, N)} / {N}" if current_step < N else "Complete"
    st.markdown(
        f'<div class="axiom-progress" role="progressbar" aria-valuemin="0" aria-valuemax="{N}" '
        f'aria-valuenow="{current_step}" aria-label="Questionnaire progress">'
        f'<div class="axiom-progress-track">{"".join(segments)}</div>'
        f'<span class="axiom-progress-label">{label}</span></div>',
        unsafe_allow_html=True,
    )


ui.page_label("1 · Your profile")

st.markdown(
    f"""
    <style>
    .axiom-profile-page {{ padding-top: clamp(.75rem, 2vh, 1.5rem); }}
    .axiom-profile-layout {{ min-height: min(690px, 76vh); align-items: center; }}
    .axiom-profile-copy {{ padding: 1rem 1.5rem 1rem 0; }}
    .axiom-profile-eyebrow {{ color: {ui.ACCENT}; font: 600 .72rem/1 Inter, sans-serif; letter-spacing: .17em; text-transform: uppercase; }}
    .axiom-profile-title {{ max-width: 540px; margin: .9rem 0 1rem; color: {ui.TEXT}; font: 600 clamp(2.7rem, 5vw, 5.5rem)/.94 'Space Grotesk', sans-serif; letter-spacing: -.07em; }}
    .axiom-profile-subtitle {{ max-width: 390px; color: {ui.MUTED}; font: 400 1.05rem/1.5 Inter, sans-serif; }}
    .axiom-profile-art {{ position: relative; display: grid; place-items: center; min-height: 310px; overflow: hidden; contain: paint; }}
    .axiom-profile-art svg {{ width: min(100%, 390px); max-height: 360px; display: block; animation: axiom-profile-float 8s ease-in-out infinite; }}
    .axiom-profile-art .orbit {{ fill: none; stroke: url(#profile-orbit); stroke-width: 1.2; transform-box: fill-box; transform-origin: center; }}
    .axiom-profile-art .orbit-dash {{ fill: none; stroke: {ui.ACCENT}; stroke-width: 2; opacity: .75; stroke-dasharray: 2 12; }}
    .axiom-profile-art .particle {{ fill: {ui.TEXT}; filter: drop-shadow(0 0 6px {ui.ACCENT}); }}
    @keyframes axiom-profile-spin {{ to {{ transform: rotate(360deg); }} }}
    @keyframes axiom-profile-spin-reverse {{ to {{ transform: rotate(-360deg); }} }}
    @keyframes axiom-profile-float {{ 0%, 100% {{ transform: translateY(0); }} 50% {{ transform: translateY(-7px); }} }}
    .profile-orbit-1 {{ animation: axiom-profile-spin 24s linear infinite; }}
    .profile-orbit-2 {{ animation: axiom-profile-spin-reverse 32s linear infinite; }}
    .profile-orbit-3 {{ animation: axiom-profile-spin 40s linear infinite; }}
    .axiom-question-panel {{ padding: 1.25rem 0 1rem; }}
    .axiom-progress {{ display: flex; align-items: center; gap: 12px; margin: 0 0 2rem; }}
    .axiom-progress-track {{ display: grid; grid-template-columns: repeat(6, minmax(22px, 1fr)); gap: 6px; flex: 1; }}
    .axiom-progress-segment {{ height: 4px; border-radius: 999px; background: {ui.LINE}; }}
    .axiom-progress-segment.complete, .axiom-progress-segment.current {{ background: {ui.ACCENT}; }}
    .axiom-progress-segment.current {{ box-shadow: 0 0 12px rgba({ui.ACCENT_RGB}, .75); }}
    .axiom-progress-label {{ color: {ui.MUTED}; font: 600 .72rem/1 Inter, sans-serif; letter-spacing: .12em; white-space: nowrap; }}
    .axiom-question-number {{ color: {ui.ACCENT}; font: 600 .75rem/1 Inter, sans-serif; letter-spacing: .16em; text-transform: uppercase; }}
    .axiom-question-title {{ margin: .7rem 0 1.45rem; color: {ui.TEXT}; font: 600 clamp(1.55rem, 2.4vw, 2.35rem)/1.05 'Space Grotesk', sans-serif; letter-spacing: -.045em; }}
    [class*='st-key-ans_'] button {{ min-height: 44px; padding: 0 18px; border-radius: 999px; border: 1px solid {ui.LINE}; background: {ui.PANEL}; transition: all .15s ease; }}
    [class*='st-key-ans_'] button p {{ font-size: .94rem; font-weight: 400; }}
    [class*='st-key-ans_'] button:hover {{ border-color: {ui.ACCENT}; background: rgba({ui.ACCENT_RGB}, .08); color: {ui.TEXT}; transform: translateY(-1px); }}
    [class*='st-key-ans_'] button[kind='primary'] {{ border-color: {ui.ACCENT}; background: rgba({ui.ACCENT_RGB}, .15); color: {ui.TEXT}; }}
    [class*='st-key-nav_'] button {{ border-radius: 999px; min-height: 38px; border-color: transparent; color: {ui.MUTED}; }}
    [class*='st-key-nav_'] button:hover {{ color: {ui.TEXT}; }}
    .axiom-result {{ padding-top: clamp(.75rem, 2vh, 1.5rem); }}
    .axiom-result-title {{ margin: .7rem 0 .4rem; color: {ui.TEXT}; font: 600 clamp(2.5rem, 5vw, 5rem)/.94 'Space Grotesk', sans-serif; letter-spacing: -.07em; }}
    .axiom-result-copy {{ color: {ui.MUTED}; font: 1rem/1.5 Inter, sans-serif; }}
    .axiom-profile-orb {{ min-height: 250px; display: grid; place-items: center; position: relative; overflow: hidden; contain: paint; }}
    .axiom-profile-orb::before {{ content: ''; position: absolute; width: 180px; height: 180px; border-radius: 50%; background: {ui.ACCENT}; opacity: .18; filter: blur(45px); }}
    .axiom-profile-orb svg {{ position: relative; width: min(100%, 290px); animation: axiom-profile-float 8s ease-in-out infinite; }}
    .axiom-profile-orb .profile-orb-ring {{ fill: none; stroke: {ui.ACCENT}; stroke-width: 1.3; opacity: .7; transform-box: fill-box; transform-origin: center; }}
    .axiom-profile-orb .profile-orb-ring.light {{ stroke: {ui.ACCENT}; stroke-dasharray: 2 10; stroke-width: 2; opacity: .85; }}
    .axiom-profile-orb .profile-orb-core {{ fill: url(#result-core); }}
    .axiom-profile-name {{ position: absolute; color: {ui.TEXT}; font: 600 1.35rem/1 'Space Grotesk', sans-serif; letter-spacing: -.03em; text-align: center; }}
    .axiom-secondary-cards {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 1rem; margin-top: 1.3rem; }}
    .axiom-secondary-card {{ padding: 1rem 1.1rem; background: rgba(24, 17, 37, .72); border: 1px solid {ui.LINE}; border-radius: 16px; }}
    .axiom-secondary-card-label {{ color: {ui.MUTED}; font: 600 .68rem/1 Inter, sans-serif; letter-spacing: .12em; text-transform: uppercase; }}
    .axiom-secondary-card-value {{ margin-top: .45rem; color: {ui.TEXT}; font: 600 1.15rem/1 'Space Grotesk', sans-serif; }}
    .axiom-recommendation-rule {{ margin-top: 1rem; color: {ui.MUTED}; font: .88rem/1.45 Inter, sans-serif; }}
    .axiom-make-yours {{ margin-top: 1.5rem; padding-top: 1.25rem; border-top: 1px solid {ui.LINE}; }}
    .axiom-make-yours h2 {{ margin: 0 0 .35rem; color: {ui.TEXT}; font: 600 1.75rem/1 'Space Grotesk', sans-serif; letter-spacing: -.05em; }}
    .axiom-make-yours p {{ margin: 0 0 1rem; color: {ui.MUTED}; font: .88rem/1.4 Inter, sans-serif; }}
    @media (max-width: 850px) {{ .axiom-profile-layout {{ min-height: 0; }} .axiom-profile-copy {{ padding-right: 0; }} .axiom-profile-art {{ min-height: 230px; }} .axiom-questions {{ margin-top: 1rem; }} }}
    </style>
    """,
    unsafe_allow_html=True,
)

if step < N:
    left, right = st.columns([1, 1.05], gap="large", vertical_alignment="center")
    with left:
        st.markdown(
            """
            <div class="axiom-profile-page axiom-profile-copy">
              <div class="axiom-profile-eyebrow">AXIOM · Your profile</div>
              <div class="axiom-profile-title">Every investor is different.</div>
              <div class="axiom-profile-subtitle">Let's understand what matters to you.</div>
            </div>
            <div class="axiom-profile-art" aria-label="Decorative geometric AXIOM illustration">
              <svg viewBox="0 0 420 340" role="img">
                <defs><linearGradient id="profile-orbit" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8B5CF6" stop-opacity=".15"/><stop offset=".5" stop-color="#B59AFF" stop-opacity=".9"/><stop offset="1" stop-color="#8B5CF6" stop-opacity=".12"/></linearGradient></defs>
                <g transform="translate(210 170)"><ellipse class="orbit profile-orbit-1" rx="156" ry="52" transform="rotate(-20)"/><ellipse class="orbit profile-orbit-2" rx="145" ry="88" transform="rotate(34)"/><ellipse class="orbit orbit-dash profile-orbit-3" rx="150" ry="112" transform="rotate(78)"/><path d="M-27 38 0-35 27 38M-12 13h24" fill="none" stroke="#F5F2FA" stroke-width="3" stroke-linecap="round"/><circle cx="0" cy="0" r="12" fill="#8B5CF6" opacity=".8"/></g>
                <circle class="particle" cx="62" cy="108" r="3"/><circle class="particle" cx="363" cy="113" r="3.5"/><circle class="particle" cx="302" cy="292" r="2.5"/>
              </svg>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with right:
        st.markdown('<div class="axiom-question-panel">', unsafe_allow_html=True)
        progress_segments(step)
        q = QUESTION_IDS[step]
        spec = profile.QUESTIONS[q]
        st.markdown(f'<div class="axiom-question-number">Question {step + 1} · {PART_LABEL[spec["part"]]}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="axiom-question-title">{spec["text"]}</div>', unsafe_allow_html=True)
        for i, option in enumerate(spec["options"]):   # the saved answer, if any, is highlighted
            st.button(option, key=f"ans_{q}_{i}", type="primary" if answers.get(q) == option else "secondary",
                      on_click=answer, args=(q, option), width="stretch")
        if step > 0:
            st.write("")
            st.button("← Back", key="nav_back", on_click=go_to, args=(step - 1,), width="stretch")
        st.markdown('</div>', unsafe_allow_html=True)
    st.stop()

# ---- Result ------------------------------------------------------------------------------------
recommended, by_capacity, by_tolerance = profile.recommended_profile(answers)
st.session_state["horizon"] = profile.HORIZONS[answers["horizon"]]

st.markdown('<div class="axiom-result">', unsafe_allow_html=True)
progress_segments(step)
st.markdown('<div class="axiom-profile-eyebrow">Your profile is ready</div>', unsafe_allow_html=True)
st.markdown('<div class="axiom-result-title">Meet your investment profile.</div>', unsafe_allow_html=True)
st.markdown('<div class="axiom-result-copy">A profile built from what you can take and what you are ready to take.</div>', unsafe_allow_html=True)
st.write("")

result_left, result_right = st.columns([1.05, 1], gap="large", vertical_alignment="center")
with result_left:
    st.markdown('<div class="axiom-profile-eyebrow">Recommended profile</div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="axiom-profile-orb" aria-label="Decorative illustration of the recommended profile">
          <svg viewBox="0 0 300 250" role="img">
            <defs><radialGradient id="result-core"><stop offset="0" stop-color="#B59AFF"/><stop offset=".55" stop-color="#8B5CF6"/><stop offset="1" stop-color="#4C1D95"/></radialGradient></defs>
            <g transform="translate(150 125)"><ellipse class="profile-orb-ring" rx="111" ry="42" transform="rotate(-20)"/><ellipse class="profile-orb-ring" rx="104" ry="67" transform="rotate(35)"/><ellipse class="profile-orb-ring light" rx="108" ry="88" transform="rotate(78)"/><circle class="profile-orb-core" r="43"/></g>
          </svg>
          <div class="axiom-profile-name">{recommended}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with result_right:
    st.markdown(
        f"""
        <div class="axiom-secondary-cards">
          <div class="axiom-secondary-card"><div class="axiom-secondary-card-label">Capacity</div><div class="axiom-secondary-card-value">{by_capacity}</div></div>
          <div class="axiom-secondary-card"><div class="axiom-secondary-card-label">Willingness</div><div class="axiom-secondary-card-value">{by_tolerance}</div></div>
        </div>
        <div class="axiom-recommendation-rule">The recommended profile is the more prudent of the two: you need both the means and the will to take risk.</div>
        """,
        unsafe_allow_html=True,
    )

st.button("← Change my answers", on_click=go_to, args=(0,))

if st.session_state.get("last_recommended") != recommended:   # new answers: start from the new recommendation
    st.session_state["profile"] = recommended
    st.session_state["last_recommended"] = recommended

st.markdown('<div class="axiom-make-yours"><h2>Make it yours.</h2></div>', unsafe_allow_html=True)

choice_left, choice_right = st.columns(2)
with choice_left:
    chosen = st.selectbox("Risk profile", saa.PROFILES, index=saa.PROFILES.index(st.session_state["profile"]))
with choice_right:
    currency = st.selectbox("Reference currency", saa.CURRENCIES,
                            index=saa.CURRENCIES.index(st.session_state.get("currency", "USD")))
st.session_state["profile"] = chosen
st.session_state["currency"] = currency

if profile.is_more_aggressive(chosen, recommended):   # alert 1
    st.warning(f"You chose a **{chosen}** profile, riskier than the **{recommended}** profile recommended by "
               "the questionnaire. You can keep it, but your portfolio may lose more than you said you could accept.")

if st.button("Next: my views →", type="primary"):
    st.switch_page("app_pages/2_Views.py")
