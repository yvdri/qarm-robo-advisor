"""Landing page. Interface only."""

import streamlit as st


st.markdown(
    """
    <style>
    .home { padding: clamp(.75rem, 2vh, 1.5rem) 0 0; }
    .hero { padding:clamp(1.25rem,3vh,2.25rem) 0 2rem; }
    .eyebrow { color:#B59AFF; font:600 .75rem/1 Inter,sans-serif; letter-spacing:.18em; text-transform:uppercase; }
    .title { max-width:760px; margin:.7rem 0 .8rem; color:#F5F2FA; font:600 clamp(3rem,6vw,6.5rem)/.92 'Space Grotesk',sans-serif; letter-spacing:-.075em; }
    .subtitle { max-width:520px; color:#AAA0BD; font:400 clamp(1.05rem,1.7vw,1.35rem)/1.45 Inter,sans-serif; }
    .features { display:grid; grid-template-columns:repeat(3,1fr); gap:clamp(1.25rem,3vw,2.5rem); padding:1.1rem 0 2.2rem; border-top:1px solid #302440; }
    .feature-icon { width:27px; height:27px; color:#B59AFF; margin-bottom:.5rem; }
    .feature h3 { margin:0 0 .3rem; color:#F5F2FA; font:600 1.15rem/1.1 'Space Grotesk',sans-serif; }
    .feature p { max-width:290px; margin:0; color:#AAA0BD; font:400 .86rem/1.35 Inter,sans-serif; }
    .journey { padding:1.15rem 0 .2rem; border-top:1px solid #302440; }
    .journey-label { color:#B59AFF; font:600 .7rem/1 Inter,sans-serif; letter-spacing:.16em; text-transform:uppercase; }
    .journey h2 { margin:.45rem 0 1rem; color:#F5F2FA; font:600 clamp(1.75rem,3vw,2.7rem)/1 'Space Grotesk',sans-serif; letter-spacing:-.05em; }
    .steps { display:grid; grid-template-columns:repeat(4,1fr); gap:1.25rem; }
    .step { padding-right:.75rem; }
    .step-number { color:#8B5CF6; font:600 .75rem/1 Inter,sans-serif; letter-spacing:.12em; }
    .step h3 { margin:.45rem 0 .25rem; color:#F5F2FA; font:600 .95rem/1.1 'Space Grotesk',sans-serif; }
    .step p { margin:0; color:#AAA0BD; font:.8rem/1.3 Inter,sans-serif; }
    @media (max-width:800px) { .features,.steps { grid-template-columns:1fr; gap:1.5rem; } }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="home">
      <div class="hero">
        <div class="eyebrow">Quantitative wealth, made personal</div>
        <div class="title">Invest beyond the ordinary.</div>
        <div class="subtitle">Built on mathematics. Designed around you.</div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if st.button("Build your portfolio →", type="primary", key="hero_build_portfolio"):
    st.switch_page("app_pages/1_Profile.py")

st.markdown(
    """
    <div class="features">
      <div class="feature"><svg class="feature-icon" viewBox="0 0 32 32"><circle cx="16" cy="16" r="11" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M16 9v7l5 3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg><h3>Personalised</h3><p>Built around your individual risk profile.</p></div>
      <div class="feature"><svg class="feature-icon" viewBox="0 0 32 32"><path d="M6 24 13 8l6 16 7-16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg><h3>Quantitative</h3><p>Powered by advanced portfolio construction models.</p></div>
      <div class="feature"><svg class="feature-icon" viewBox="0 0 32 32"><path d="M7 22c4-11 14-12 18-5M7 22l1-7M7 22l7-1" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg><h3>Adaptive</h3><p>Integrating your personal market convictions.</p></div>
    </div>
    <div class="journey"><div class="journey-label">The journey</div><h2>From intention to allocation.</h2>
      <div class="steps">
        <div class="step"><div class="step-number">01</div><h3>Define your profile</h3><p>Tell us what risk means for you.</p></div>
        <div class="step"><div class="step-number">02</div><h3>Share your views</h3><p>Express your convictions with confidence.</p></div>
        <div class="step"><div class="step-number">03</div><h3>Meet your portfolio</h3><p>See the allocation built around you.</p></div>
        <div class="step"><div class="step-number">04</div><h3>Understand the risk</h3><p>Explore the evidence behind every decision.</p></div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)
