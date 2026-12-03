"""Streamlit sign-in and registration views."""

import streamlit as st

from utils import auth_service
from utils.branding import render_logo
from frontend.i18n import language_selector, localize_html, t
from frontend.layout import reset_scroll_for_view_change


AUTH_PANEL_CONTENT = {
    "candidate": (
        "Find your next step with confidence",
        "Check job postings privately and review warning signs before you respond.",
    ),
    "company": (
        "Review postings with confidence",
        "Check posting details and warning indicators before a role goes live.",
    ),
    "admin": (
        "Oversee platform activity",
        "Review account activity and platform status in one controlled workspace.",
    ),
}


def _signin_callback(db_path):
    email = st.session_state.get("auth_login_email", "")
    password = st.session_state.get("auth_login_password", "")
    selected_role = st.session_state.get("auth_login_role", "Candidate").lower()
    try:
        token = auth_service.authenticate_user(email, password, selected_role, db_path)
    except auth_service.DatabaseError:
        st.session_state.pop("auth_login_password", None)
        st.session_state.pop("auth_register_password", None)
        st.session_state.pop("auth_register_confirm", None)
        st.session_state["auth_feedback"] = ("error", "The local account database is unavailable. Please try again.")
        return
    st.session_state.pop("auth_login_password", None)
    st.session_state.pop("auth_register_password", None)
    st.session_state.pop("auth_register_confirm", None)
    if token:
        st.session_state["auth_token"] = token
        st.session_state.pop("auth_feedback", None)
        st.session_state.pop("auth_login_email", None)
        st.session_state.pop("auth_login_role", None)
    else:
        st.session_state["auth_feedback"] = ("error", "Email, password, role, or account status is invalid.")


def _register_callback(db_path):
    name = st.session_state.get("auth_register_name", "")
    email = st.session_state.get("auth_register_email", "")
    password = st.session_state.get("auth_register_password", "")
    confirm = st.session_state.get("auth_register_confirm", "")
    role = st.session_state.get("auth_register_role", "Candidate").lower()
    company_name = st.session_state.get("auth_register_company", "")
    if role == "candidate":
        company_name = ""
    if password != confirm:
        st.session_state["auth_feedback"] = ("error", "The passwords do not match.")
    else:
        try:
            auth_service.register_user(name, email, password, role, company_name, db_path)
            st.session_state["auth_feedback"] = ("success", "Account created. Sign in with your new account.")
            st.session_state["auth_view"] = "Sign in"
        except ValueError as error:
            st.session_state["auth_feedback"] = ("error", str(error))
        except auth_service.DatabaseError:
            st.session_state["auth_feedback"] = (
                "error",
                "The local account database is unavailable. Your account was not created.",
            )
    st.session_state.pop("auth_register_password", None)
    st.session_state.pop("auth_register_confirm", None)


def _fill_demo_credentials(role, email, password):
    """Prefill the normal sign-in widgets; authentication still uses the usual callback."""
    st.session_state["auth_login_email"] = email
    st.session_state["auth_login_password"] = password
    st.session_state["auth_login_role"] = role.title()
    st.session_state["auth_demo_prefilled"] = True
    st.session_state["auth_demo_feedback"] = f"{role.title()} demo credentials filled successfully."


def _return_to_landing():
    st.session_state["public_view"] = "landing"


def _show_feedback():
    feedback = st.session_state.pop("auth_feedback", None)
    if feedback:
        tone, message = feedback
        if tone == "success":
            st.success(message)
        else:
            st.error(message)


def render_auth_page(db_path, admin_setup_status="not configured", demo_mode=False):
    if not demo_mode and st.session_state.pop("auth_demo_prefilled", False):
        st.session_state.pop("auth_login_email", None)
        st.session_state.pop("auth_login_password", None)
        st.session_state.pop("auth_login_role", None)
        st.session_state.pop("auth_demo_feedback", None)
    st.html(localize_html('<style>[data-testid="stSidebar"]{display:none}</style>'))
    with st.container(key="auth_layout"):
        left, right = st.columns([1.05, 1], gap="large")
        with left:
            with st.container(key="auth_brand_panel"):
                role_key = "auth_register_role" if st.session_state.get("auth_view") == "Create account" else "auth_login_role"
                selected_role = str(st.session_state.get(role_key, "Candidate")).lower()
                panel_heading, panel_copy = AUTH_PANEL_CONTENT.get(selected_role, AUTH_PANEL_CONTENT["candidate"])
                st.markdown(localize_html(t('<div class="sl-auth-topline">LOCAL, PRIVATE JOB POSTING REVIEW</div>')), unsafe_allow_html=True)
                render_logo(width=320)
                st.markdown(localize_html(t(f'<div class="sl-auth-title">{panel_heading}</div>')), unsafe_allow_html=True)
                st.markdown(
                    localize_html(t(f'<div class="sl-auth-copy">{panel_copy}</div>')),
                    unsafe_allow_html=True,
                )
                st.markdown(
                    localize_html(t('<div class="sl-auth-points"><span>Private local inference</span><span>Frozen model pipeline</span><span>Separate warning indicators</span></div>')),
                    unsafe_allow_html=True,
                )
                st.caption(t("Predictions are estimates. Always verify employers independently."))
        with right:
            with st.container(key="auth_form_panel"):
                language_selector("language_auth")
                mode = st.radio(
                    t("Account access"),
                    ["Sign in", "Create account"],
                    horizontal=True,
                    key="auth_view",
                    label_visibility="collapsed",
                    format_func=t,
                )
                reset_scroll_for_view_change(f"auth:{mode}")
                role_key = "auth_register_role" if mode == "Create account" else "auth_login_role"
                role_label = "Account type" if mode == "Create account" else "Role"
                role_options = ["Candidate", "Company"] if mode == "Create account" else ["Candidate", "Company", "Admin"]
                st.selectbox(t(role_label), role_options, key=role_key, format_func=t)
                selected_role = st.session_state.get(role_key, "Candidate")
                from frontend.ui import render_role_theme

                render_role_theme(str(selected_role).lower())
                st.button(t("← ScamLens_AI home"), key="auth_home", on_click=_return_to_landing)
                _show_feedback()
                demo_feedback = st.session_state.pop("auth_demo_feedback", None)
                if demo_feedback:
                    st.success(demo_feedback)
                if mode == "Sign in":
                    st.markdown(t("### Welcome back"))
                    st.caption(t("Sign in to your ScamLens_AI workspace."))
                    if demo_mode:
                        st.markdown(localize_html(t('<div class="sl-demo-divider">────────── OR TRY DEMO ACCOUNTS ──────────</div>')), unsafe_allow_html=True)
                        st.markdown(localize_html(t("<div class='sl-demo-title'>Quick Demo Access</div>")), unsafe_allow_html=True)
                        demo_roles = ("candidate", "company")
                        demo_columns = st.columns(len(demo_roles), gap="small")
                        demo_labels = {
                            "candidate": "👤 Candidate Demo",
                            "company": "🏢 Company Demo",
                        }
                        for column, role in zip(demo_columns, demo_roles):
                            account = auth_service.DEMO_ACCOUNTS[role]
                            with column:
                                st.button(
                                    demo_labels[role],
                                    key=f"auth_demo_{role}",
                                    width="stretch",
                                    on_click=_fill_demo_credentials,
                                    args=(role, account["email"], account["password"]),
                                )
                    with st.form("auth_signin_form"):
                        st.text_input(t("Email"), key="auth_login_email", max_chars=254, autocomplete="email")
                        st.text_input(t("Password"), type="password", key="auth_login_password", max_chars=256, autocomplete="current-password")
                        st.form_submit_button(t("Sign in"), type="primary", width="stretch", on_click=_signin_callback, args=(db_path,))
                    if selected_role == "Admin":
                        if admin_setup_status == "not configured":
                            st.caption(t("Admin access requires an account provisioned from SCAMLENS_ADMIN_EMAIL and SCAMLENS_ADMIN_PASSWORD before app startup."))
                        elif admin_setup_status not in {"admin exists", "Admin account initialized"}:
                            st.warning(admin_setup_status)
                    st.caption(t("Candidate and Company accounts can be created from the Create account tab. Admin registration is disabled."))
                else:
                    st.markdown(t("### Create your workspace"))
                    st.caption(t("Register as a Candidate or Company. Admin accounts are provisioned separately."))
                    with st.form("auth_register_form"):
                        st.text_input(t("Full name"), key="auth_register_name", max_chars=120, autocomplete="name")
                        st.text_input(t("Email"), key="auth_register_email", max_chars=254, autocomplete="email")
                        st.text_input(t("Company name (for Company accounts)"), key="auth_register_company", max_chars=180)
                        st.text_input(t("Password"), type="password", key="auth_register_password", max_chars=256, autocomplete="new-password", help=t("Use at least 12 characters."))
                        st.text_input(t("Confirm password"), type="password", key="auth_register_confirm", max_chars=256, autocomplete="new-password")
                        st.form_submit_button(t("Create account"), type="primary", width="stretch", on_click=_register_callback, args=(db_path,))


def clear_auth_state(db_path):
    token = st.session_state.get("auth_token")
    logout_failed = False
    try:
        auth_service.logout(token, db_path)
    except auth_service.DatabaseError:
        logout_failed = True
    for key in list(st.session_state.keys()):
        if key.startswith(("auth_", "chat_", "job_", "company_", "industry", "work_", "employment_", "experience_", "salary_", "minimum_salary", "maximum_salary", "recruiter_", "responsibilities", "required_skills", "flag_", "latest_analysis", "analysis_history", "warning_counts", "analyze_detection_mode", "active_page", "candidate_reports_")):
            st.session_state.pop(key, None)
    st.session_state.pop("public_view", None)
    if logout_failed:
        st.session_state["logout_error"] = (
            "This browser session was cleared, but the database could not revoke its server-side token."
        )


def signout_callback(db_path):
    clear_auth_state(db_path)

