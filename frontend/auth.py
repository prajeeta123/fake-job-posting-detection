"""Streamlit sign-in and registration views."""

import streamlit as st

from utils import auth_service
from utils.branding import render_logo


def _signin_callback(db_path):
    email = st.session_state.get("auth_login_email", "")
    password = st.session_state.get("auth_login_password", "")
    selected_role = st.session_state.get("auth_login_role", "Candidate").lower()
    token = auth_service.authenticate_user(email, password, selected_role, db_path)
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
    st.html('<style>[data-testid="stSidebar"]{display:none}</style>')
    st.html('<div class="sl-auth-topline">LOCAL, PRIVATE JOB POSTING REVIEW</div>')
    left, right = st.columns([1.05, 1], gap="large", vertical_alignment="center")
    with left:
        with st.container(border=True):
            render_logo(width=240)
            st.markdown('<div class="sl-auth-title">Detect. Analyze.<br>Stay Safe.</div>', unsafe_allow_html=True)
            st.markdown(
                '<div class="sl-auth-copy">A local first-pass review tool that helps job seekers and hiring teams spot warning signs before acting.</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="sl-auth-points"><span>Private local inference</span><span>Frozen model pipeline</span><span>Separate warning indicators</span></div>',
                unsafe_allow_html=True,
            )
            st.caption("Predictions are estimates. Always verify employers independently.")
    with right:
        with st.container(border=True):
            from frontend.ui import render_role_theme

            mode = st.radio("Account access", ["Sign in", "Create account"], horizontal=True, key="auth_view", label_visibility="collapsed")
            selected_role = st.session_state.get("auth_register_role" if mode == "Create account" else "auth_login_role", "Candidate")
            render_role_theme(str(selected_role).lower())
            st.button("← ScamLens_AI home", key="auth_home", on_click=_return_to_landing)
            _show_feedback()
            demo_feedback = st.session_state.pop("auth_demo_feedback", None)
            if demo_feedback:
                st.success(demo_feedback)
            if mode == "Sign in":
                st.markdown("### Welcome back")
                st.caption("Sign in to your ScamLens_AI workspace.")
                if demo_mode:
                    st.markdown('<div class="sl-demo-divider">────────── OR TRY DEMO ACCOUNTS ──────────</div>', unsafe_allow_html=True)
                    st.markdown("<div class='sl-demo-title'>Quick Demo Access</div>", unsafe_allow_html=True)
                    demo_columns = st.columns(3, gap="small")
                    demo_labels = {
                        "candidate": "👤 Candidate Demo",
                        "company": "🏢 Company Demo",
                        "admin": "🛡️ Admin Demo",
                    }
                    for column, (role, account) in zip(demo_columns, auth_service.DEMO_ACCOUNTS.items()):
                        with column:
                            st.button(
                                demo_labels[role],
                                key=f"auth_demo_{role}",
                                width="stretch",
                                on_click=_fill_demo_credentials,
                                args=(role, account["email"], account["password"]),
                            )
                with st.form("auth_signin_form"):
                    st.selectbox("Role", ["Candidate", "Company", "Admin"], key="auth_login_role")
                    st.text_input("Email", key="auth_login_email", max_chars=254, autocomplete="email")
                    st.text_input("Password", type="password", key="auth_login_password", max_chars=256, autocomplete="current-password")
                    st.form_submit_button("Sign in", type="primary", width="stretch", on_click=_signin_callback, args=(db_path,))
                if st.session_state.get("auth_login_role") == "Admin":
                    if admin_setup_status == "not configured":
                        st.caption("Admin access requires an account provisioned from SCAMLENS_ADMIN_EMAIL and SCAMLENS_ADMIN_PASSWORD before app startup.")
                    elif admin_setup_status not in {"admin exists", "Admin account initialized"}:
                        st.warning(admin_setup_status)
                st.caption("Candidate and Company accounts can be created from the Create account tab. Admin registration is disabled.")
            else:
                st.markdown("### Create your workspace")
                st.caption("Register as a Candidate or Company. Admin accounts are provisioned separately.")
                with st.form("auth_register_form"):
                    st.selectbox("Account type", ["Candidate", "Company"], key="auth_register_role")
                    st.text_input("Full name", key="auth_register_name", max_chars=120, autocomplete="name")
                    st.text_input("Email", key="auth_register_email", max_chars=254, autocomplete="email")
                    st.text_input("Company name (for Company accounts)", key="auth_register_company", max_chars=180)
                    st.text_input("Password", type="password", key="auth_register_password", max_chars=256, autocomplete="new-password", help="Use at least 12 characters.")
                    st.text_input("Confirm password", type="password", key="auth_register_confirm", max_chars=256, autocomplete="new-password")
                    st.form_submit_button("Create account", type="primary", width="stretch", on_click=_register_callback, args=(db_path,))


def clear_auth_state(db_path):
    token = st.session_state.get("auth_token")
    auth_service.logout(token, db_path)
    for key in list(st.session_state.keys()):
        if key.startswith(("auth_", "job_", "company_", "industry", "work_", "employment_", "experience_", "salary_", "minimum_salary", "maximum_salary", "recruiter_", "responsibilities", "required_skills", "flag_", "latest_analysis", "analysis_history", "warning_counts", "analyze_detection_mode", "active_page")):
            st.session_state.pop(key, None)
    st.session_state.pop("public_view", None)


def signout_callback(db_path):
    clear_auth_state(db_path)

