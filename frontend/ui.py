"""Shared Streamlit layout and official brand assets."""

from pathlib import Path

import streamlit as st

from frontend.auth import signout_callback


PROJECT_DIR = Path(__file__).resolve().parents[1]
CSS_PATH = PROJECT_DIR / "frontend" / "styles.css"
FULL_LOGO_PATH = PROJECT_DIR / "assets" / "logo" / "scamlens_logo.png"

ROLE_THEMES = {
    "candidate": {"primary": "#8B5CF6", "secondary": "#3B82F6", "accent": "#A78BFA"},
    "company": {"primary": "#14B8A6", "secondary": "#10B981", "accent": "#22D3EE"},
    "admin": {"primary": "#F43F5E", "secondary": "#F97316", "accent": "#F59E0B"},
}

ROLE_PAGES = {
    "candidate": [
        ("Dashboard", ":material/dashboard:"), ("Analyze Job", ":material/search:"),
        ("Analytics", ":material/query_stats:"), ("Analysis History", ":material/history:"),
        ("Safety Center", ":material/shield:"), ("Profile", ":material/person:"),
        ("About", ":material/info:"),
    ],
    "company": [
        ("Dashboard", ":material/dashboard:"), ("Analyze Job Posting", ":material/search:"),
        ("Posting Analytics", ":material/query_stats:"), ("Analysis History", ":material/history:"),
        ("Company Profile", ":material/business:"), ("About", ":material/info:"),
    ],
    "admin": [
        ("Admin Dashboard", ":material/dashboard:"), ("User Management", ":material/group:"),
        ("Analytics", ":material/query_stats:"), ("Model Insights", ":material/insights:"),
        ("System Status", ":material/settings:"), ("About", ":material/info:"),
    ],
}


def load_css():
    st.html(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>")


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
        st.markdown('<div class="sl-brand-tagline">Detect. Analyze. Stay Safe.</div>', unsafe_allow_html=True)


def render_navigation(role, db_path):
    pages = ROLE_PAGES[role]
    labels = [page[0] for page in pages]
    current = st.session_state.get("active_page", labels[0])
    if current not in labels:
        current = "Dashboard"
    selected = st.sidebar.radio(
        "Workspace",
        labels,
        index=labels.index(current),
        key="active_page",
        format_func=lambda label: f"{dict(pages)[label]}  {label}",
    )
    with st.sidebar:
        st.markdown('<div class="sl-sidebar-spacer"></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="sl-role-pill">{role.title()} workspace</div>', unsafe_allow_html=True)
        st.markdown('<div class="sl-model-pill"><span></span> Frozen model active</div>', unsafe_allow_html=True)
        st.caption("Local inference · Private account history")
        st.button("Sign out", icon=":material/logout:", width="stretch", on_click=signout_callback, args=(db_path,), key="signout_button")
    return selected


def render_header(eyebrow, title, subtitle=None, badge="MODEL ACTIVE"):
    st.html(
        f'<div class="sl-page-header"><div><div class="sl-eyebrow">{eyebrow}</div>'
        f'<div class="sl-page-title">{title}</div>'
        f'{f"<div class=\"sl-page-subtitle\">{subtitle}</div>" if subtitle else ""}'
        f'</div><div class="sl-header-status"><span></span>{badge}</div></div>'
    )

