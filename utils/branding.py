"""Reusable official ScamLens AI logo rendering."""

from pathlib import Path

import streamlit as st
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGO_PATH = PROJECT_ROOT / "assets" / "logo" / "scamlens_logo.png"
ICON_PATH = PROJECT_ROOT / "assets" / "logo" / "scamlens_icon.png"


def render_logo(width=260, use_icon=False):
    path = ICON_PATH if use_icon else LOGO_PATH
    if not path.is_file():
        st.warning("ScamLens_AI logo asset is unavailable.")
        st.markdown("**ScamLens_AI**")
        st.caption("Detect · Analyze · Stay Safe")
        return
    try:
        with Image.open(path) as image:
            image.verify()
        st.image(str(path), width=width, alt="Official ScamLens_AI logo")
    except Exception:
        st.warning("The ScamLens_AI logo could not be opened.")
        st.markdown("**ScamLens_AI**")
        st.caption("Detect · Analyze · Stay Safe")


def render_sidebar_branding():
    with st.sidebar:
        render_logo(width=220)
        st.caption("Detect · Analyze · Stay Safe")


def render_dashboard_hero():
    with st.container(border=True):
        left, right = st.columns([1.35, 2], vertical_alignment="center")
        with left:
            render_logo(width=260)
        with right:
            st.markdown("#### AI-Powered Fake Job Detection")
            st.markdown("### ScamLens_AI")
            st.caption("Detect · Analyze · Stay Safe")


def render_footer_branding():
    st.html(
        '<div class="sl-footer">ScamLens_AI <span>·</span> Local inference '
        '<span>·</span> Frozen model active <span>·</span> © 2026</div>'
    )
