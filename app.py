"""ScamLens_AI Streamlit entry point with role-verified routing."""

import sys
from pathlib import Path

import streamlit as st


PROJECT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_DIR / "src"))
sys.path.insert(0, str(PROJECT_DIR))

from app_services import ApplicationArtifactError, load_frozen_model
from frontend.admin_analytics import admin_analytics_page
from frontend.auth import clear_auth_state, render_auth_page
from frontend.assistant_page import assistant_page
from frontend.candidate_reports import candidate_analysis_history_page, saved_reports_page
from frontend.company_jobs import (
    applications_page,
    company_overview_page,
    company_profile_page,
    job_analytics_page,
    manage_jobs_page,
    post_job_page,
)
from frontend.dashboard import render_dashboard
from frontend.landing import render_landing_page
from frontend.layout import reset_scroll_for_view_change
from frontend.guidance_page import company_guidance_page
from frontend.pages import (
    admin_system_status_page,
    analyze_job_page,
    analytics_page,
    about_page,
    history_page,
    insights_page,
    profile_page,
    safety_center_page,
    user_management_page,
)
from frontend.ui import ROLE_PAGES, load_css, render_branding, render_navigation, render_role_theme
from utils import auth_service
from utils.logging_config import configure_application_logging
from utils.branding import render_footer_branding


app_logger = configure_application_logging()
app_logger.info("ScamLens_AI startup beginning")


MODEL_PATH = PROJECT_DIR / "models" / "final_candidate" / "text_only_linear_svm_sigmoid_calibrated.joblib"
THRESHOLD_PATH = PROJECT_DIR / "models" / "final_candidate" / "threshold_config.json"
METADATA_PATH = PROJECT_DIR / "models" / "final_candidate" / "model_metadata.json"
ICON_PATH = PROJECT_DIR / "assets" / "logo" / "scamlens_icon.png"

st.set_page_config(page_title="ScamLens_AI", page_icon=str(ICON_PATH), layout="wide")


@st.cache_resource
def get_frozen_artifacts():
    return load_frozen_model(MODEL_PATH, THRESHOLD_PATH, METADATA_PATH)


load_css()
AUTH_DB_PATH = auth_service.DEFAULT_DB_PATH
try:
    auth_service.initialize_database(AUTH_DB_PATH)
    admin_setup_status = auth_service.provision_admin_from_env(AUTH_DB_PATH)
    demo_mode = auth_service.demo_mode_enabled()
    if demo_mode:
        auth_service.initialize_demo_accounts(AUTH_DB_PATH)
except (auth_service.DatabaseError, OSError) as error:
    app_logger.error("Database initialization failed")
    st.error(f"ScamLens_AI could not initialize its local database: {error}")
    st.stop()
auth_token = st.session_state.get("auth_token")
try:
    user = auth_service.get_authenticated_user(auth_token, AUTH_DB_PATH)
except auth_service.DatabaseError as error:
    st.error(f"ScamLens_AI could not read the local account database: {error}")
    st.stop()

if user is None:
    if auth_token:
        clear_auth_state(AUTH_DB_PATH)
    logout_error = st.session_state.pop("logout_error", None)
    if logout_error:
        st.error(logout_error)
    st.session_state.setdefault("public_view", "landing")
    if st.session_state.get("public_view") == "auth":
        render_auth_page(AUTH_DB_PATH, admin_setup_status, demo_mode=demo_mode)
    else:
        reset_scroll_for_view_change("public:landing")
        render_landing_page()
    st.stop()

render_role_theme(user["role"])
allowed_pages = [page[0] for page in ROLE_PAGES[user["role"]]]
if st.session_state.get("active_page") not in allowed_pages:
    st.session_state["active_page"] = allowed_pages[0]

try:
    model, threshold_config, metadata = get_frozen_artifacts()
except ApplicationArtifactError as error:
    st.error(str(error))
    st.caption("The app stopped rather than using a fallback model or threshold.")
    st.stop()

try:
    render_branding()
    selected_page = render_navigation(user, AUTH_DB_PATH)
    if selected_page not in allowed_pages:
        selected_page = allowed_pages[0]

    if user["role"] == "candidate" and selected_page == "Dashboard":
        render_dashboard(user, "candidate", auth_service.get_user_analyses(user["id"], AUTH_DB_PATH))
    elif user["role"] == "company" and selected_page == "Dashboard":
        company_overview_page(user, AUTH_DB_PATH)
    elif user["role"] == "company" and selected_page == "Company Profile":
        company_profile_page(user, AUTH_DB_PATH)
    elif user["role"] == "company" and selected_page == "Post a Job":
        post_job_page(user, AUTH_DB_PATH)
    elif user["role"] == "company" and selected_page == "Manage Jobs":
        manage_jobs_page(user, AUTH_DB_PATH)
    elif user["role"] == "company" and selected_page == "Job Analytics":
        job_analytics_page(user, AUTH_DB_PATH)
    elif user["role"] == "company" and selected_page == "Applications":
        applications_page(user, AUTH_DB_PATH)
    elif user["role"] in {"candidate", "company"} and selected_page in {"Analyze Job", "Analyze Job Posting"}:
        analyze_job_page(model, threshold_config, user, AUTH_DB_PATH, metadata)
    elif selected_page in {"Analytics", "Posting Analytics"}:
        analytics_page(user, AUTH_DB_PATH)
    elif user["role"] == "candidate" and selected_page == "My Analysis History":
        candidate_analysis_history_page(user, AUTH_DB_PATH)
    elif user["role"] == "candidate" and selected_page == "Saved Reports":
        saved_reports_page(user, AUTH_DB_PATH)
    elif user["role"] == "company" and selected_page == "Analysis History":
        history_page(user, AUTH_DB_PATH)
    elif user["role"] == "admin" and selected_page == "Admin Dashboard":
        admin_analytics_page(user, AUTH_DB_PATH)
    elif user["role"] == "admin" and selected_page == "User Management":
        user_management_page(user, AUTH_DB_PATH)
    elif user["role"] == "admin" and selected_page == "Model Insights":
        insights_page()
    elif user["role"] == "admin" and selected_page == "System Status":
        admin_system_status_page(metadata, AUTH_DB_PATH, admin_setup_status)
    elif user["role"] == "candidate" and selected_page == "Safety Center":
        safety_center_page()
    elif user["role"] == "candidate" and selected_page == "Assistant":
        assistant_page(user, AUTH_DB_PATH)
    elif user["role"] in {"candidate", "company"} and selected_page == "Company Guidance":
        company_guidance_page(user)
    elif user["role"] in {"candidate", "company"} and selected_page in {"Profile", "Company Profile"}:
        profile_page(user, AUTH_DB_PATH)
    elif selected_page == "About":
        about_page()

    render_footer_branding()
except auth_service.DatabaseError as error:
    st.error(f"ScamLens_AI could not access the local database: {error}")
