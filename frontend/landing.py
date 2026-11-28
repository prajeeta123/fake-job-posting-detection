"""Public ScamLens_AI landing page and sign-in entry actions."""

import streamlit as st

from utils.branding import render_logo


def _open_auth(view="Sign in", role="candidate"):
    st.session_state["public_view"] = "auth"
    st.session_state["auth_view"] = view
    if view == "Create account":
        st.session_state["auth_register_role"] = role.title() if role != "admin" else "Candidate"
    st.session_state["auth_login_role"] = role.title()


def render_landing_page():
    """Render the public product page; all actions lead to existing auth."""
    with st.container(key="landing_nav"):
        brand, links, actions = st.columns([1.15, 2.1, 1.15], vertical_alignment="center", gap="small")
        with brand:
            render_logo(width=150)
        with links:
            st.html(
                '<nav class="sl-landing-links" aria-label="Main navigation">'
                '<a href="#home">Home</a><a href="#how-it-works">How it works</a>'
                '<a href="#features">Features</a><a href="#safety">Safety</a></nav>'
            )
        with actions:
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.button("Sign in", key="landing_signin", on_click=_open_auth, args=("Sign in", "candidate"))
                st.button("Get started", key="landing_get_started", type="primary", on_click=_open_auth, args=("Create account", "candidate"))
                with st.popover("Menu", key="landing_mobile_menu"):
                    st.html(
                        '<nav class="sl-landing-mobile-links" aria-label="Mobile navigation">'
                        '<a href="#home">Home</a><a href="#how-it-works">How it works</a>'
                        '<a href="#features">Features</a><a href="#safety">Safety</a></nav>'
                    )

    with st.container(key="landing_hero"):
        left, right = st.columns([1.08, 0.92], gap="large", vertical_alignment="center")
        with left:
            st.html('<div id="home" class="sl-landing-badge"><span></span> AI-powered job safety</div>')
            st.markdown('<h1 class="sl-landing-headline">Your next job opportunity should be a safe one.</h1>', unsafe_allow_html=True)
            st.markdown(
                '<p class="sl-landing-copy">Analyze suspicious job postings using machine learning and risk indicators to help identify potentially fraudulent recruitment offers before you apply.</p>',
                unsafe_allow_html=True,
            )
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.button("Analyze a job", type="primary", key="landing_analyze", on_click=_open_auth, args=("Sign in", "candidate"))
                st.markdown('<a class="sl-landing-secondary" href="#how-it-works">Explore how it works <span>→</span></a>', unsafe_allow_html=True)
            st.html(
                '<div class="sl-landing-privacy"><span>⌁</span> Local inference <i></i>'
                '<span>◈</span> Job text stays on this machine</div>'
            )
        with right:
            st.html(
                '<div class="sl-hero-visual" role="img" aria-label="Example job screening card with a review warning">'
                '<div class="sl-visual-top"><span class="sl-visual-mark">S</span><div><small>SCAMLENS_AI REVIEW</small><strong>Posting assessment</strong></div><span class="sl-visual-dot"></span></div>'
                '<div class="sl-visual-job"><span class="sl-visual-tag">REMOTE · FULL-TIME</span><h2>Operations Assistant</h2><p>Northstar Services · Remote</p><div class="sl-visual-salary">$58,000–$72,000 <small>per year</small></div></div>'
                '<div class="sl-visual-risk"><div><small>Estimated fraud risk</small><strong>Review recommended</strong></div><span class="sl-visual-risk-mark">!</span></div>'
                '<div class="sl-visual-indicator"><span>!</span><div><strong>Upfront payment language</strong><small>A warning indicator was found in the posting</small></div></div>'
                '<div class="sl-visual-note">Example interface preview · not a live prediction</div></div>'
            )

    st.html('<div class="sl-landing-proofline"><span>SCREEN WITH CONTEXT</span><i></i><span>REVIEW THE SIGNALS</span><i></i><span>MAKE YOUR OWN DECISION</span></div>')

    st.html('<div id="features" class="sl-section-anchor"></div>')
    st.markdown("## A clearer first look at a job posting")
    st.markdown("Use model estimates and separate warning indicators as review signals before you respond.")
    st.html(
        '<div class="sl-feature-grid">'
        '<article class="sl-feature-card"><span class="sl-feature-icon purple">⌕</span><h3>AI job analysis</h3><p>A frozen machine-learning model reviews the posting text locally.</p></article>'
        '<article class="sl-feature-card"><span class="sl-feature-icon amber">!</span><h3>Risk indicators</h3><p>Configured checks call attention to suspicious wording and patterns.</p></article>'
        '<article class="sl-feature-card"><span class="sl-feature-icon blue">◌</span><h3>Risk probability</h3><p>See the model’s estimated probability alongside the selected threshold.</p></article>'
        '<article class="sl-feature-card"><span class="sl-feature-icon teal">◷</span><h3>Detection modes</h3><p>Choose precision-focused, balanced, or high-recall thresholds.</p></article>'
        '<article class="sl-feature-card"><span class="sl-feature-icon green">⌂</span><h3>Local processing</h3><p>Submitted job text is processed by this app and is not sent to an external AI API.</p></article>'
        '<article class="sl-feature-card"><span class="sl-feature-icon purple">✓</span><h3>Safety guidance</h3><p>Review practical checks before sharing information or accepting an offer.</p></article>'
        '</div>'
    )

    st.html('<div id="how-it-works" class="sl-section-anchor"></div>')
    with st.container(key="landing-process"):
        st.markdown("## How it works")
        st.markdown("A simple review flow keeps the model result in context.")
        st.html(
            '<div class="sl-steps-grid">'
            '<article><span>01</span><h3>Enter the job details</h3><p>Paste or enter the posting information you want to review.</p></article>'
            '<article><span>02</span><h3>Analyze the posting</h3><p>The frozen model estimates risk; separate indicators flag configured patterns.</p></article>'
            '<article><span>03</span><h3>Review the signals</h3><p>Consider the estimate, indicators, and safety guidance before deciding.</p></article>'
            '</div>'
        )

    with st.container(key="landing-roles"):
        st.markdown("## One workspace, three roles")
        st.markdown("Role access is verified against the account record at sign-in.")
        st.html(
            '<div class="sl-role-grid">'
            '<article class="sl-role-card candidate"><span>01 · PERSONAL SAFETY</span><h3>Candidate</h3><p>Protect yourself from suspicious recruitment offers.</p></article>'
            '<article class="sl-role-card company"><span>02 · POSTING REVIEW</span><h3>Company</h3><p>Screen job postings before publishing to improve trust and transparency.</p></article>'
            '<article class="sl-role-card admin"><span>03 · PLATFORM OVERSIGHT</span><h3>Admin</h3><p>Review platform usage, user accounts, and model status.</p></article>'
            '</div>'
        )
        role_buttons = st.columns(3, gap="small")
        with role_buttons[0]:
            st.button("Continue as candidate", key="landing_role_candidate", width="stretch", on_click=_open_auth, args=("Sign in", "candidate"))
        with role_buttons[1]:
            st.button("Continue as company", key="landing_role_company", width="stretch", on_click=_open_auth, args=("Sign in", "company"))
        with role_buttons[2]:
            st.button("Admin portal", key="landing_role_admin", width="stretch", on_click=_open_auth, args=("Sign in", "admin"))

    st.html('<div id="safety" class="sl-section-anchor"></div>')
    with st.container(key="landing-safety"):
        safety, note = st.columns([1.15, 0.85], gap="large", vertical_alignment="center")
        with safety:
            st.markdown("## Keep the basics in view")
            st.markdown("- Never pay registration or application fees for a job.\n- Verify the company through its official website.\n- Be cautious of unrealistic salary promises or urgent payment pressure.\n- Never share an OTP or password with a recruiter.\n- Check the recruiter’s email domain before replying.")
        with note:
            st.html(
                '<aside class="sl-safety-note"><span>SCAMLENS_AI · SAFETY NOTE</span>'
                '<h3>Signals are a starting point.</h3><p>A low estimate does not guarantee a posting is legitimate, and an indicator is not proof of fraud. Verify the employer independently.</p></aside>'
            )

    st.html('<footer class="sl-landing-footer"><div class="sl-footer-brand"><strong>ScamLens_AI</strong><span>Detect. Analyze. Stay Safe.</span></div><div class="sl-footer-links"><a href="#home">Home</a><a href="#how-it-works">How it works</a><a href="#features">Features</a><a href="#safety">Safety</a></div><div class="sl-footer-disclaimer">Local inference · Job text is not sent to external AI APIs · Model output is an estimate.</div></footer>')
    with st.container(horizontal=True):
        st.button("Sign in", key="landing_footer_signin", on_click=_open_auth, args=("Sign in", "candidate"))
        st.caption("© ScamLens_AI · Academic safety tool")
