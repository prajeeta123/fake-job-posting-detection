"""Public ScamLens_AI landing page and sign-in entry actions."""

import streamlit as st

from utils.branding import render_logo
from frontend.i18n import language_selector, localize_html, t


def _open_auth(view="Sign in", role="candidate"):
    st.session_state["public_view"] = "auth"
    st.session_state["auth_view"] = view
    if view == "Create account":
        st.session_state["auth_register_role"] = role.title() if role != "admin" else "Candidate"
    st.session_state["auth_login_role"] = role.title()


def render_landing_page():
    """Render the public product page; all actions lead to existing auth."""
    with st.container(key="landing_nav"):
        brand, links, actions = st.columns([1.05, 1.8, 2.0], vertical_alignment="center", gap="small")
        with brand:
            render_logo(width=150)
        with links:
            st.html(
                localize_html('<nav class="sl-landing-links" aria-label="Main navigation">'
                '<a href="#home">Home</a><a href="#features">Features</a>'
                '<a href="#how-it-works">How It Works</a><a href="#why-scamlens">Why ScamLens</a>'
                '<a href="#about">About</a></nav>')
            )
        with actions:
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                language_selector("language_landing")
                st.button(t("Sign in"), key="landing_signin", on_click=_open_auth, args=("Sign in", "candidate"))
                st.button(t("Get started"), key="landing_get_started", type="primary", on_click=_open_auth, args=("Create account", "candidate"))
                with st.popover("Menu", key="landing_mobile_menu"):
                    st.html(
                        localize_html('<nav class="sl-landing-mobile-links" aria-label="Mobile navigation">'
                        '<a href="#home">Home</a><a href="#features">Features</a>'
                        '<a href="#how-it-works">How It Works</a><a href="#why-scamlens">Why ScamLens</a>'
                        '<a href="#about">About</a></nav>')
                    )

    with st.container(key="landing_hero"):
        left, right = st.columns([1.08, 0.92], gap="large", vertical_alignment="center")
        with left:
            st.html(localize_html('<div id="home" class="sl-landing-badge"><span></span> AI-Powered Job Safety Intelligence</div>'))
            st.markdown(localize_html(t('<h1 class="sl-landing-headline">Your Next Career Move Deserves to <span>Be Safe.</span></h1>')), unsafe_allow_html=True)
            st.markdown(
                localize_html(t('<p class="sl-landing-copy">Discover safer career opportunities with ScamLens_AI. Our AI-powered platform analyzes suspicious job postings, identifies potential warning signs and helps you make informed employment decisions.</p>')),
                unsafe_allow_html=True,
            )
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.button(t("Check a Job Now"), type="primary", key="landing_analyze", on_click=_open_auth, args=("Sign in", "candidate"))
                st.markdown(localize_html(t('<a class="sl-landing-secondary" href="#how-it-works">Explore How It Works <span>→</span></a>')), unsafe_allow_html=True)
            st.html(
                localize_html('<div class="sl-landing-privacy"><span>⌁</span> Local inference <i></i>'
                '<span>◈</span> Job text stays on this machine</div>')
            )
        with right:
            st.html(
                localize_html('<div class="sl-hero-visual" role="img" aria-label="Example job screening card with a review warning">'
                '<div class="sl-floating-card sl-floating-one"><span>!</span><div><strong>Suspicious Job Detection</strong><small>Example review signal</small></div></div>'
                '<div class="sl-floating-card sl-floating-two"><span>◌</span><div><strong>AI Risk Assessment</strong><small>Illustrative card</small></div></div>'
                '<div class="sl-visual-top"><span class="sl-visual-mark">S</span><div><small>SCAMLENS_AI REVIEW</small><strong>Posting assessment</strong></div><span class="sl-visual-dot"></span></div>'
                '<div class="sl-visual-job"><span class="sl-visual-tag">REMOTE · FULL-TIME</span><h2>Operations Assistant</h2><p>Northstar Services · Remote</p><div class="sl-visual-salary">$58,000–$72,000 <small>per year</small></div></div>'
                '<div class="sl-visual-risk"><div><small>Estimated fraud risk</small><strong>Review recommended</strong></div><span class="sl-visual-risk-mark">!</span></div>'
                '<div class="sl-visual-indicator"><span>!</span><div><strong>Upfront payment language</strong><small>A warning indicator was found in the posting</small></div></div>'
                '<div class="sl-visual-note">Example interface preview · not a live prediction</div>'
                '<div class="sl-floating-card sl-floating-three"><span>⌕</span><div><strong>Job Analysis</strong><small>Review the full posting</small></div></div>'
                '<div class="sl-floating-card sl-floating-four"><span>✓</span><div><strong>Job Safety Insights</strong><small>Independent verification</small></div></div>'
                '</div>')
            )

    st.html(localize_html('<div class="sl-landing-proofline"><span>SCREEN WITH CONTEXT</span><i></i><span>REVIEW THE SIGNALS</span><i></i><span>MAKE YOUR OWN DECISION</span></div>'))

    st.html(localize_html('<div id="features" class="sl-section-anchor"></div>'))
    st.markdown(t("## A clearer first look at a job posting"))
    st.markdown(t("Use model estimates and separate warning indicators as review signals before you respond."))
    st.html(
        localize_html('<div class="sl-feature-grid">'
        '<article class="sl-feature-card"><span class="sl-feature-icon purple">⌕</span><h3>AI job analysis</h3><p>A frozen machine-learning model reviews the posting text locally.</p></article>'
        '<article class="sl-feature-card"><span class="sl-feature-icon amber">!</span><h3>Risk indicators</h3><p>Configured checks call attention to suspicious wording and patterns.</p></article>'
        '<article class="sl-feature-card"><span class="sl-feature-icon blue">◌</span><h3>Risk probability</h3><p>See the model’s estimated probability alongside the selected threshold.</p></article>'
        '<article class="sl-feature-card"><span class="sl-feature-icon teal">◷</span><h3>Detection modes</h3><p>Choose precision-focused, balanced, or high-recall thresholds.</p></article>'
        '<article class="sl-feature-card"><span class="sl-feature-icon green">⌂</span><h3>Local processing</h3><p>Submitted job text is processed by this app and is not sent to an external AI API.</p></article>'
        '<article class="sl-feature-card"><span class="sl-feature-icon purple">✓</span><h3>Safety guidance</h3><p>Review practical checks before sharing information or accepting an offer.</p></article>'
        '</div>')
    )

    st.html(localize_html('<div id="how-it-works" class="sl-section-anchor"></div>'))
    with st.container(key="landing-process"):
        st.markdown(t("## How it works"))
        st.markdown(t("A simple review flow keeps the model result in context."))
        st.html(
            localize_html('<div class="sl-steps-grid">'
            '<article><span>01</span><h3>Enter the job details</h3><p>Paste or enter the posting information you want to review.</p></article>'
            '<article><span>02</span><h3>Analyze the posting</h3><p>The frozen model estimates risk; separate indicators flag configured patterns.</p></article>'
            '<article><span>03</span><h3>Review the signals</h3><p>Consider the estimate, indicators, and safety guidance before deciding.</p></article>'
            '</div>')
        )

    with st.container(key="landing-roles"):
        st.markdown(t("## One workspace, three roles"))
        st.markdown(t("Role access is verified against the account record at sign-in."))
        st.html(
            localize_html('<div class="sl-role-grid">'
            '<article class="sl-role-card candidate"><span>01 · PERSONAL SAFETY</span><h3>Candidate</h3><p>Protect yourself from suspicious recruitment offers.</p></article>'
            '<article class="sl-role-card company"><span>02 · POSTING REVIEW</span><h3>Company</h3><p>Screen job postings before publishing to improve trust and transparency.</p></article>'
            '<article class="sl-role-card admin"><span>03 · PLATFORM OVERSIGHT</span><h3>Admin</h3><p>Review platform usage, user accounts, and model status.</p></article>'
            '</div>')
        )
        role_buttons = st.columns(3, gap="small")
        with role_buttons[0]:
            st.button(t("Continue as candidate"), key="landing_role_candidate", width="stretch", on_click=_open_auth, args=("Sign in", "candidate"))
        with role_buttons[1]:
            st.button(t("Continue as company"), key="landing_role_company", width="stretch", on_click=_open_auth, args=("Sign in", "company"))
        with role_buttons[2]:
            st.button(t("Admin portal"), key="landing_role_admin", width="stretch", on_click=_open_auth, args=("Sign in", "admin"))

    st.html(localize_html('<div id="why-scamlens" class="sl-section-anchor"></div>'))
    with st.container(key="landing-why"):
        why, points = st.columns([1.1, 0.9], gap="large", vertical_alignment="center")
        with why:
            st.markdown(t("## Why ScamLens_AI"))
            st.markdown(t("Recruitment scams often look polished. ScamLens_AI gives candidates and hiring teams a calm, structured way to review suspicious language and independent verification signals before a decision."))
        with points:
            st.html(localize_html('<div class="sl-why-grid">'
            '<article><strong>Context</strong><span>Risk estimates are shown alongside the posting.</span></article>'
            '<article><strong>Transparency</strong><span>Detection thresholds and indicators stay separate.</span></article>'
            '<article><strong>Privacy</strong><span>Posting text is processed locally by the app.</span></article>'
            '</div>'))

    st.html(localize_html('<div id="about" class="sl-section-anchor"></div>'))
    with st.container(key="landing-about"):
        st.markdown(t("## About ScamLens_AI"))
        st.markdown(t("ScamLens_AI is an academic, AI-assisted job safety platform for reviewing recruitment postings. Its model output is an estimate, not a verification decision or guarantee."))

    st.html(localize_html('<div id="safety" class="sl-section-anchor"></div>'))
    with st.container(key="landing-safety"):
        safety, note = st.columns([1.15, 0.85], gap="large", vertical_alignment="center")
        with safety:
            st.markdown(t("## Keep the basics in view"))
            st.markdown(t("- Never pay registration or application fees for a job.\n- Verify the company through its official website.\n- Be cautious of unrealistic salary promises or urgent payment pressure.\n- Never share an OTP or password with a recruiter.\n- Check the recruiter’s email domain before replying."))
        with note:
            st.html(
                localize_html('<aside class="sl-safety-note"><span>SCAMLENS_AI · SAFETY NOTE</span>'
                '<h3>Signals are a starting point.</h3><p>A low estimate does not guarantee a posting is legitimate, and an indicator is not proof of fraud. Verify the employer independently.</p></aside>')
            )

    with st.container(key="landing-final-cta"):
        st.markdown(t("## Your Dream Career Deserves a Safer Start."))
        st.button(t("Analyze a Job Now"), type="primary", key="landing_final_analyze", width="content", on_click=_open_auth, args=("Sign in", "candidate"))

    st.html(localize_html('<footer class="sl-landing-footer"><div class="sl-footer-brand"><strong>ScamLens_AI</strong><span>Detect. Analyze. Stay Safe.</span></div><div class="sl-footer-links"><a href="#home">Home</a><a href="#features">Features</a><a href="#how-it-works">How It Works</a><a href="#why-scamlens">Why ScamLens</a><a href="#about">About</a><a href="#about">Login</a><a href="#about">Signup</a></div><div class="sl-footer-disclaimer">Local inference · Job text is not sent to external AI APIs · Model output is an estimate.</div></footer>'))
    with st.container(horizontal=True):
        st.button(t("Sign in"), key="landing_footer_signin", on_click=_open_auth, args=("Sign in", "candidate"))
        st.caption(t("© ScamLens_AI · Academic safety tool"))
