"""Shared Streamlit layout and official brand assets."""

from pathlib import Path

import streamlit as st

from frontend.auth import signout_callback
from frontend.i18n import language_selector, t
from frontend.layout import reset_scroll_for_view_change


PROJECT_DIR = Path(__file__).resolve().parents[1]
CSS_PATH = PROJECT_DIR / "frontend" / "styles.css"
FULL_LOGO_PATH = PROJECT_DIR / "assets" / "logo" / "scamlens_logo.png"

ROLE_THEMES = {
    "candidate": {"primary": "#7137C8", "secondary": "#9670E8", "accent": "#7137C8"},
    "company": {"primary": "#249B69", "secondary": "#9670E8", "accent": "#249B69"},
    "admin": {"primary": "#D94B55", "secondary": "#7137C8", "accent": "#D94B55"},
}

THEME_COLOR_OPTIONS = {
    "--sl-bg": "backgroundColor",
    "--sl-shell": "backgroundColor",
    "--sl-side": "sidebar.backgroundColor",
    "--sl-card": "secondaryBackgroundColor",
    "--sl-input": "secondaryBackgroundColor",
    "--sl-line": "borderColor",
    "--sl-text": "textColor",
    "--sl-red": "redColor",
    "--sl-green": "greenColor",
    "--sl-purple": "violetColor",
    "--sl-blue": "blueColor",
}

ROLE_PAGES = {
    "candidate": [
        ("Dashboard", ":material/dashboard:"), ("Analyze Job", ":material/search:"),
        ("Analytics", ":material/query_stats:"), ("My Analysis History", ":material/history:"),
        ("Saved Reports", ":material/bookmark:"),
        ("Safety Center", ":material/shield:"), ("Assistant", ":material/support_agent:"),
        ("Company Guidance", ":material/fact_check:"), ("Profile", ":material/person:"),
        ("About", ":material/info:"),
    ],
    "company": [
        ("Dashboard", ":material/dashboard:"), ("Company Profile", ":material/business:"),
        ("Post a Job", ":material/post_add:"), ("Manage Jobs", ":material/work:"),
        ("Job Analytics", ":material/query_stats:"), ("Applications", ":material/person_search:"),
        ("Analyze Job Posting", ":material/search:"), ("Posting Analytics", ":material/query_stats:"),
        ("Analysis History", ":material/history:"),
        ("Company Guidance", ":material/fact_check:"),
        ("About", ":material/info:"),
    ],
    "admin": [
        ("Admin Dashboard", ":material/dashboard:"), ("User Management", ":material/group:"),
        ("Analytics", ":material/query_stats:"), ("Model Insights", ":material/insights:"),
        ("System Status", ":material/settings:"), ("About", ":material/info:"),
    ],
}


def load_css():
    theme_variables = {}
    for variable, option in THEME_COLOR_OPTIONS.items():
        theme_values = {}
        for theme_type in ("light", "dark"):
            theme_option = f"theme.{theme_type}.{option}"
            value = st.get_option(theme_option)
            if value is None:
                raise RuntimeError(f"Missing Streamlit theme setting: {theme_option}")
            theme_values[theme_type] = value
        theme_variables[variable] = (
            f"light-dark({theme_values['light']},{theme_values['dark']})"
        )
    theme_css = ".stApp{" + "".join(
        f"{variable}:{value};" for variable, value in theme_variables.items()
    ) + "}"
    st.html(f"<style>{CSS_PATH.read_text(encoding='utf-8')}{theme_css}</style>")


def render_role_theme(role):
    """Apply visual accents only for the role resolved from the auth database."""
    theme = ROLE_THEMES.get(role, ROLE_THEMES["candidate"])
    st.html(
        "<style>:root{"
        f"--role-primary:{theme['primary']};"
        f"--role-secondary:{theme['secondary']};"
        f"--role-accent:{theme['accent']};"
        "}</style>"
    )


def render_branding():
    if FULL_LOGO_PATH.is_file():
        st.logo(str(FULL_LOGO_PATH), size="large", link=None)
    with st.sidebar:
        st.markdown(t("Detect. Analyze. Stay Safe."))


def render_navigation(user, db_path):
    role = user["role"]
    pages = ROLE_PAGES[role]
    labels = [page[0] for page in pages]
    current = st.session_state.get("active_page", labels[0])
    if current not in labels:
        current = "Dashboard"
    with st.sidebar:
        language_selector("language_sidebar")
        st.markdown(
            f'<div class="sl-sidebar-profile"><span>{t(role.title())}</span>'
            f'<strong>{user["name"]}</strong><small>{user["email"]}</small></div>',
            unsafe_allow_html=True,
        )
    selected = st.sidebar.radio(
        t("Navigation"),
        labels,
        index=labels.index(current),
        key="active_page",
        format_func=lambda label: f"{dict(pages)[label]}  {t(label)}",
    )
    reset_scroll_for_view_change(f"workspace:{role}:{selected}")
    with st.sidebar:
        st.markdown('<div class="sl-sidebar-spacer"></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="sl-role-pill">{t(role.title())} {t("workspace")}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="sl-model-pill"><span></span> {t("Frozen model active")}</div>', unsafe_allow_html=True)
        st.caption(t("Local inference · Private account history"))
        st.button(t("Sign out"), icon=":material/logout:", width="stretch", on_click=signout_callback, args=(db_path,), key="signout_button")
    return selected


def render_header(eyebrow, title, subtitle=None, badge="MODEL ACTIVE"):
    eyebrow, title, subtitle, badge = t(eyebrow), t(title), t(subtitle) if subtitle else None, t(badge)
    st.html(
        f'<div class="sl-page-header"><div><div class="sl-eyebrow">{eyebrow}</div>'
        f'<div class="sl-page-title">{title}</div>'
        f'{f"<div class=\"sl-page-subtitle\">{subtitle}</div>" if subtitle else ""}'
        f'</div><div class="sl-header-status"><span></span>{badge}</div></div>'
    )

