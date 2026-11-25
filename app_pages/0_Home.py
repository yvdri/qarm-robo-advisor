"""AXIOM landing page. Interface only."""

import streamlit as st


st.markdown(
    """
    <style>
    .axiom-home { padding: clamp(1rem, 2.5vh, 2rem) 0 0; }
    .axiom-logo { display: flex; align-items: center; gap: 12px; color: #F5F2FA; font: 600 1rem/1 Inter, sans-serif; letter-spacing: .22em; }
    .axiom-logo svg { width: 28px; height: 28px; }
    .axiom-hero { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(300px, .9fr); gap: clamp(1.5rem, 4vw, 3rem); align-items: center; padding: clamp(1.5rem, 3.5vh, 2.75rem) 0 clamp(1.5rem, 3.5vh, 2.75rem); }
    .axiom-eyebrow { color: #B59AFF; font: 600 .75rem/1 Inter, sans-serif; letter-spacing: .18em; text-transform: uppercase; }
    .axiom-title { max-width: 760px; margin: .7rem 0 .8rem; color: #F5F2FA; font: 600 clamp(3rem, 6vw, 6.5rem)/.92 'Space Grotesk', sans-serif; letter-spacing: -.075em; }
    .axiom-subtitle { max-width: 520px; color: #AAA0BD; font: 400 clamp(1.05rem, 1.7vw, 1.35rem)/1.45 Inter, sans-serif; }
    .axiom-orbit-wrap { width: 100%; height: clamp(210px, 29vh, 315px); display: grid; place-items: center; position: relative; overflow: hidden; contain: paint; }
    .axiom-orbit-glow { position: absolute; width: 210px; height: 210px; border-radius: 50%; background: #8B5CF6; filter: blur(72px); opacity: .16; }
    .axiom-orbit { width: min(100%, 470px); height: 100%; display: block; overflow: hidden; animation: axiom-float 10s ease-in-out infinite; }
    .axiom-orbit .ring { fill: none; stroke: url(#axiom-ring); stroke-width: 1.15; opacity: .8; transform-box: fill-box; transform-origin: center; }
    .axiom-orbit .ring-light { fill: none; stroke: url(#axiom-light); stroke-width: 1.8; opacity: .82; stroke-dasharray: 2 13; transform-box: fill-box; transform-origin: center; }
    .axiom-orbit .ring-highlight { fill: none; stroke: url(#axiom-highlight); stroke-width: 2.4; opacity: .68; stroke-dasharray: 1 34; transform-box: fill-box; transform-origin: center; }
    .axiom-orbit .core { fill: url(#axiom-core); filter: drop-shadow(0 0 18px rgba(139, 92, 246, .85)); }
    .axiom-orbit .node { fill: #F5F2FA; filter: drop-shadow(0 0 7px #B59AFF); }
    .axiom-orbit .r1 { animation: axiom-spin 27s linear infinite; }
    .axiom-orbit .r2 { animation: axiom-spin-reverse 34s linear infinite; }
    .axiom-orbit .r3 { animation: axiom-spin 43s linear infinite; }
    .axiom-orbit .r4 { animation: axiom-spin-reverse 51s linear infinite; }
    @keyframes axiom-spin { to { transform: rotate(360deg); } }
    @keyframes axiom-spin-reverse { to { transform: rotate(-360deg); } }
    @keyframes axiom-float { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-7px); } }
    .axiom-features { display: grid; grid-template-columns: repeat(3, 1fr); gap: clamp(1.25rem, 3vw, 2.5rem); padding: 1.2rem 0 clamp(1.75rem, 4vh, 3rem); border-top: 1px solid #302440; }
    .axiom-feature-icon { width: 27px; height: 27px; color: #B59AFF; margin-bottom: .55rem; }
    .axiom-feature h3 { margin: 0 0 .3rem; color: #F5F2FA; font: 600 1.15rem/1.1 'Space Grotesk', sans-serif; }
    .axiom-feature p { max-width: 290px; margin: 0; color: #AAA0BD; font: 400 .86rem/1.35 Inter, sans-serif; }
    .axiom-journey { padding: 1.25rem 0 .25rem; border-top: 1px solid #302440; }
    .axiom-journey-label { color: #B59AFF; font: 600 .7rem/1 Inter, sans-serif; letter-spacing: .16em; text-transform: uppercase; }
    .axiom-journey h2 { margin: .45rem 0 1.15rem; color: #F5F2FA; font: 600 clamp(1.75rem, 3vw, 2.7rem)/1 'Space Grotesk', sans-serif; letter-spacing: -.05em; }
    .axiom-steps { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1.25rem; }
    .axiom-step { padding-right: .75rem; }
    .axiom-step-number { color: #8B5CF6; font: 600 .75rem/1 Inter, sans-serif; letter-spacing: .12em; }
    .axiom-step h3 { margin: .45rem 0 .25rem; color: #F5F2FA; font: 600 .95rem/1.1 'Space Grotesk', sans-serif; }
    .axiom-step p { margin: 0; color: #AAA0BD; font: .8rem/1.3 Inter, sans-serif; }
    @media (max-width: 800px) { .axiom-hero { grid-template-columns: 1fr; gap: 1rem; padding-top: 2.5rem; } .axiom-orbit-wrap { height: 280px; } .axiom-features, .axiom-steps { grid-template-columns: 1fr; gap: 1.75rem; } }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="axiom-home">
      <div class="axiom-logo">
        <svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 2 29 9.5v13L16 30 3 22.5v-13L16 2Z" fill="none" stroke="#B59AFF" stroke-width="1.5"/><path d="m10 21 6-12 6 12M12.5 17h7" fill="none" stroke="#8B5CF6" stroke-width="2" stroke-linecap="round"/></svg>
        <span>AXIOM</span>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

hero_left, hero_right = st.columns([1.1, .9], gap="large", vertical_alignment="center")
with hero_left:
    st.markdown(
        """
        <div class="axiom-hero" style="display:block; padding-bottom: 0;">
          <div class="axiom-eyebrow">Quantitative wealth, made personal</div>
          <div class="axiom-title">Invest beyond the ordinary.</div>
          <div class="axiom-subtitle">Built on mathematics. Designed around you.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Build your portfolio →", type="primary", key="hero_build_portfolio"):
        st.switch_page("app_pages/1_Profile.py")
with hero_right:
    st.markdown(
        """
        <div class="axiom-orbit-wrap" aria-label="Orbital illustration of an investment universe">
          <div class="axiom-orbit-glow"></div>
          <svg class="axiom-orbit" viewBox="0 0 500 420" role="img">
            <defs>
              <linearGradient id="axiom-ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8B5CF6" stop-opacity=".15"/><stop offset=".5" stop-color="#B59AFF" stop-opacity=".95"/><stop offset="1" stop-color="#8B5CF6" stop-opacity=".18"/></linearGradient>
              <linearGradient id="axiom-light" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#8B5CF6" stop-opacity=".1"/><stop offset=".5" stop-color="#F5F2FA" stop-opacity=".95"/><stop offset="1" stop-color="#B59AFF" stop-opacity=".1"/></linearGradient>
              <linearGradient id="axiom-highlight" x1="1" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#B59AFF" stop-opacity=".05"/><stop offset=".5" stop-color="#B59AFF" stop-opacity=".9"/><stop offset="1" stop-color="#8B5CF6" stop-opacity=".05"/></linearGradient>
              <radialGradient id="axiom-core"><stop offset="0" stop-color="#B59AFF"/><stop offset=".55" stop-color="#8B5CF6"/><stop offset="1" stop-color="#4C1D95"/></radialGradient>
            </defs>
            <g transform="translate(250 210)">
              <ellipse class="ring r1" rx="185" ry="55" transform="rotate(-22)"/>
              <ellipse class="ring r2" rx="184" ry="82" transform="rotate(30)"/>
              <ellipse class="ring r3" rx="182" ry="116" transform="rotate(78)"/>
              <ellipse class="ring-light r4" rx="190" ry="145" transform="rotate(-52)"/>
              <ellipse class="ring-highlight r2" rx="184" ry="82" transform="rotate(30)"/>
              <circle class="core" r="31"/>
              <path d="M-15 21 0-18 15 21M-7 8h14" fill="none" stroke="#F5F2FA" stroke-width="3" stroke-linecap="round"/>
            </g>
            <g class="node"><circle cx="74" cy="142" r="3"/><circle cx="416" cy="146" r="3.5"/><circle cx="344" cy="365" r="3"/><circle cx="144" cy="333" r="2.5"/></g>
          </svg>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown(
    """
    <div class="axiom-features">
      <div class="axiom-feature"><svg class="axiom-feature-icon" viewBox="0 0 32 32"><circle cx="16" cy="16" r="11" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M16 9v7l5 3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg><h3>Personalised</h3><p>Built around your individual risk profile.</p></div>
      <div class="axiom-feature"><svg class="axiom-feature-icon" viewBox="0 0 32 32"><path d="M6 24 13 8l6 16 7-16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg><h3>Quantitative</h3><p>Powered by advanced portfolio construction models.</p></div>
      <div class="axiom-feature"><svg class="axiom-feature-icon" viewBox="0 0 32 32"><path d="M7 22c4-11 14-12 18-5M7 22l1-7M7 22l7-1" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg><h3>Adaptive</h3><p>Integrating your personal market convictions.</p></div>
    </div>
    <div class="axiom-journey"><div class="axiom-journey-label">The AXIOM journey</div><h2>From intention to allocation.</h2>
      <div class="axiom-steps">
        <div class="axiom-step"><div class="axiom-step-number">01</div><h3>Define your profile</h3><p>Tell us what risk means for you.</p></div>
        <div class="axiom-step"><div class="axiom-step-number">02</div><h3>Share your views</h3><p>Express your convictions with confidence.</p></div>
        <div class="axiom-step"><div class="axiom-step-number">03</div><h3>Meet your portfolio</h3><p>See the allocation built around you.</p></div>
        <div class="axiom-step"><div class="axiom-step-number">04</div><h3>Understand the risk</h3><p>Explore the evidence behind every decision.</p></div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

