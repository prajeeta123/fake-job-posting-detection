"""Candidate verification and company posting guidance with an offline domain check."""

import streamlit as st

from company_guidance import compare_domains
from frontend.i18n import t
from frontend.ui import render_header

CHECK_MESSAGES = {
    "invalid_email": ("warning", "Enter a complete email address, such as name@company.com."),
    "free_email": ("warning", "This address uses a free email service. Verify the recruiter through the company's official contact details."),
    "invalid_website": ("warning", "Enter the company's website, such as company.com."),
    "match": ("info", "The email domain matches the website you entered. This is not verification: sender addresses can be spoofed and the website itself may be fake."),
    "mismatch": ("warning", "The email domain does not match the website you entered. Some employers use agencies or separate domains, so confirm through an official contact."),
}

CANDIDATE_SECTIONS = (
    ("Check the company", (
        "Find the official website yourself instead of following the recruiter's link.",
        "Confirm the opening on the official careers page or through a published phone number.",
        "For an Indian company, look up its registration on the Ministry of Corporate Affairs website (mca.gov.in).",
        "A registered company can still be impersonated, so registration alone does not prove an offer is genuine.",
    )),
    ("Check the offer", (
        "Never pay application, registration, training, equipment or security fees.",
        "Be cautious of an offer made without a real interview.",
        "Ask for the role, pay, location and employer's legal name in writing.",
        "Do not share OTPs, passwords or bank details.",
    )),
)

COMPANY_SECTIONS = (
    ("Write a clear posting", (
        "State the legal company name, job duties, requirements, location and work arrangement.",
        "Give a realistic salary range with currency and pay period.",
        "Describe the interview and hiring steps.",
        "Avoid false urgency and guaranteed-income claims.",
    )),
    ("Help candidates verify you", (
        "List the opening on your official careers page.",
        "Contact candidates from your company email domain.",
        "State clearly that you never charge candidates any fee.",
        "Publish a way for candidates to report people impersonating your company.",
    )),
)


def company_guidance_page(user):
    is_company = user["role"] == "company"
    title = "Posting guidance" if is_company else "Employer verification guidance"
    subtitle = "Publish postings that candidates can verify" if is_company else "How to check an employer before you respond"
    render_header("ScamLens_AI / Guidance", t(title), t(subtitle))
    for section_title, items in (COMPANY_SECTIONS if is_company else CANDIDATE_SECTIONS):
        with st.container(border=True):
            st.markdown(f"**{t(section_title)}**")
            st.markdown("\n".join(f"- {t(item)}" for item in items))
    with st.container(border=True):
        st.markdown(f"**{t('Email and website domain check')}**")
        st.caption(t("Compares only the text you enter. Nothing is looked up online or saved."))
        st.text_input(t("Official company website"), key="company_check_website", max_chars=300)
        st.text_input(t("Recruiter or hiring email"), key="company_check_email", max_chars=254)
        if st.button(t("Compare domains"), key="company_check_button"):
            tone, message = CHECK_MESSAGES[compare_domains(
                st.session_state.get("company_check_website", ""),
                st.session_state.get("company_check_email", ""),
            )]
            getattr(st, tone)(t(message))
    st.warning(t("ScamLens_AI does not verify or endorse any company."))
