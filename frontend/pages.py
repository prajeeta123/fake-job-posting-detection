"""Functional analysis, history, analytics, and model information pages."""

import html
import json
import hashlib
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from frontend.i18n import t

from app_services import (
    ApplicationArtifactError,
    build_model_input,
    predict_probability,
    validate_job_posting,
    warning_indicators,
)
from frontend.components import empty_state, metric_card, result_card, safety_card, warning_card
from frontend.ui import ROLE_THEMES, render_header
from utils import auth_service
from utils.branding import render_logo


PROJECT_DIR = Path(__file__).resolve().parents[1]
FINAL_METRICS_PATH = PROJECT_DIR / "report" / "final_test_metrics.json"
METADATA_PATH = PROJECT_DIR / "models" / "final_candidate" / "model_metadata.json"
THRESHOLD_PATH = PROJECT_DIR / "models" / "final_candidate" / "threshold_config.json"

MODE_KEYS = {"Precision focused": "precision_focused", "Balanced": "balanced", "High recall": "high_recall"}
FLAG_LABELS = [
    ("flag_payment", "Requires payment or application fee"), ("flag_training", "Requires training fee"),
    ("flag_equipment", "Requires equipment fee"), ("flag_no_interview", "No interview process"),
    ("flag_salary", "Unrealistic salary"), ("flag_urgent", "Urgent hiring pressure"),
    ("flag_too_good", "Too-good-to-be-true offer"), ("flag_missing_company", "Missing company information"),
    ("flag_suspicious_contact", "Suspicious communication method"), ("flag_other", "Other red flags"),
]

FORM_DEFAULTS = {
    "job_title": "", "company_name": "", "industry": "", "job_location": "",
    "work_arrangement": "", "employment_type": "", "experience_level": "",
    "job_description": "", "responsibilities": "", "job_requirements": "",
    "required_skills": "", "company_profile": "", "company_website": "",
    "recruiter_email": "", "company_size": "", "minimum_salary": 0,
    "maximum_salary": 0, "salary_currency": "USD", "salary_period": "Annual",
    "job_benefits": "", "flag_payment": False, "flag_training": False,
    "flag_equipment": False, "flag_no_interview": False, "flag_salary": False,
    "flag_urgent": False, "flag_too_good": False, "flag_missing_company": False,
    "flag_suspicious_contact": False, "flag_other": False,
}


def initialize_form_state():
    for key, value in FORM_DEFAULTS.items():
        st.session_state.setdefault(key, value)


def clear_job_form():
    for key, value in FORM_DEFAULTS.items():
        st.session_state[key] = value
    st.session_state.pop("latest_analysis", None)
    st.session_state.pop("analysis_submission_hash", None)


def load_job_example():
    example = {
        "job_title": "Remote Data Entry Assistant", "company_name": "Northstar Online Services",
        "industry": "Administrative services", "job_location": "Remote",
        "work_arrangement": "Remote", "employment_type": "Part-time",
        "experience_level": "Entry level", "job_description": "Urgent hiring now. Work from home and earn guaranteed income immediately. Send a registration fee through cryptocurrency before equipment is shipped.",
        "responsibilities": "Submit simple entries and process daily transactions.",
        "job_requirements": "No experience required. Contact the recruiter on Telegram.",
        "required_skills": "Basic typing", "company_profile": "We are an online hiring agency recruiting remote assistants.",
        "company_website": "", "recruiter_email": "northstar.hiring@example.com",
        "company_size": "Not provided", "minimum_salary": 500, "maximum_salary": 900,
        "salary_currency": "USD", "salary_period": "Weekly",
        "job_benefits": "Earn guaranteed income immediately.",
        "flag_payment": True, "flag_training": False, "flag_equipment": True,
        "flag_no_interview": True, "flag_salary": True, "flag_urgent": True,
        "flag_too_good": True, "flag_missing_company": True,
        "flag_suspicious_contact": True, "flag_other": False,
    }
    st.session_state.update(example)
    st.session_state.pop("analysis_submission_hash", None)


def _salary_text():
    low, high = st.session_state.minimum_salary, st.session_state.maximum_salary
    if not low and not high:
        return "Salary not listed"
    return f"{st.session_state.salary_currency} {low:,}–{high:,} / {st.session_state.salary_period.lower()}"


def _render_preview():
    def val(key, fallback):
        value = st.session_state.get(key, "")
        return html.escape(str(value).strip() or fallback)

    st.html(
        f"""
        <article class="sl-job-preview">
          <div class="sl-preview-label">LIVE JOB PREVIEW</div>
          <div class="sl-preview-title">{val('job_title', 'Job title will appear here')}</div>
          <div class="sl-preview-company">{val('company_name', 'Company not provided')}</div>
          <div class="sl-preview-chips"><span>{val('job_location', 'Location not specified')}</span>
            <span>{val('employment_type', 'Employment type')}</span><span>{val('work_arrangement', 'Work arrangement')}</span></div>
          <div class="sl-preview-salary">{html.escape(_salary_text())}</div>
          <div class="sl-preview-industry">{val('industry', 'Industry not specified')}</div>
          <div class="sl-preview-description">{val('job_description', 'Enter a job description to see a preview.')}</div>
          <div class="sl-preview-footer">ScamLens_AI screening preview · Verify details independently</div>
        </article>
        """
    )


def _risk_guidance(probability, predicted_fraud, indicators):
    if predicted_fraud:
        classification = "Higher review risk"
        explanation = "The calibrated model probability met or exceeded the selected threshold."
    else:
        classification = "Lower review risk"
        explanation = "The calibrated model probability remained below the selected threshold."
    if indicators:
        supporting = "Supporting rule-based warning indicators were detected in the submitted text."
    else:
        supporting = "No configured rule-based warning indicators were returned."
    st.markdown(t("**Risk interpretation**"))
    st.write(f"**{t(classification)}:** {t(explanation)}")
    st.caption(t(supporting))
    st.caption(
        t(
            "This is an estimate, not proof of fraud or legitimacy. "
            "Verify the employer through trusted channels before sharing information or money."
        )
    )


def _analyze(model, threshold_config, mode, user_id, db_path, model_identifier=""):
    title = st.session_state.job_title.strip()
    company = st.session_state.company_name.strip()
    profile = st.session_state.company_profile
    description = st.session_state.job_description
    requirements = "\n".join(filter(None, [st.session_state.job_requirements, st.session_state.required_skills]))
    benefits = st.session_state.job_benefits
    submission_payload = json.dumps(
        {
            "title": title,
            "company": company,
            "profile": profile,
            "description": description,
            "requirements": requirements,
            "benefits": benefits,
            "mode": mode,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    submission_hash = hashlib.sha256(submission_payload.encode("utf-8")).hexdigest()
    if st.session_state.get("analysis_submission_hash") == submission_hash:
        st.info(t("This identical analysis is already shown. Use Clear form to submit a new posting."))
        return
    st.session_state["analysis_submission_hash"] = submission_hash
    if not title:
        st.error(t("Enter a job title before analyzing the posting."))
        return
    if not (description.strip() or requirements.strip() or profile.strip() or benefits.strip()):
        st.error(t("Add a company profile, job description, requirements, or benefits to analyze."))
        return
    if st.session_state.maximum_salary and st.session_state.minimum_salary > st.session_state.maximum_salary:
        st.error(t("Minimum salary must not exceed maximum salary."))
        return
    try:
        with st.spinner(t("Analyzing the posting with the frozen model...")):
            validated_text = validate_job_posting(title, company, profile, description, requirements, benefits)
            model_input = build_model_input(title, company, profile, description, requirements, benefits)
            if model_input.at[0, "combined_text"] != validated_text:
                raise ApplicationArtifactError("Preprocessing produced inconsistent model input.")
            probability = predict_probability(model, model_input)
            indicators = warning_indicators(title, company, profile, description, requirements, benefits)
    except (ValueError, ApplicationArtifactError) as error:
        st.session_state.pop("analysis_submission_hash", None)
        st.error(str(error))
        return

    mode_key = MODE_KEYS[mode]
    threshold = float(threshold_config["modes"][mode_key]["threshold"])
    prediction = "Potentially fraudulent" if probability >= threshold else "Likely legitimate"
    timestamp = datetime.now().astimezone().isoformat(timespec="minutes")
    observations = [label for key, label in FLAG_LABELS if st.session_state.get(key)]
    result = {"timestamp": timestamp, "title": title or "Untitled posting", "company": company or "Not provided",
              "prediction": prediction, "probability": probability, "mode": mode, "threshold": threshold,
              "indicators": indicators, "observations": observations}
    st.session_state.latest_analysis = result
    analysis_inputs = {key: st.session_state.get(key, default) for key, default in FORM_DEFAULTS.items()}
    try:
        auth_service.record_analysis(
            user_id,
            result,
            indicators,
            db_path,
            inputs=analysis_inputs,
            model_identifier=model_identifier,
        )
        st.session_state.pop("analysis_storage_error", None)
    except auth_service.DatabaseError:
        st.session_state["analysis_storage_error"] = (
            "The prediction completed, but its history could not be saved. Please try again."
        )


def analyze_job_page(model, threshold_config, user, db_path, model_metadata=None):
    initialize_form_state()
    page_title = "Screen a job posting" if user["role"] == "company" else "Analyze a job posting"
    render_header(f"ScamLens_AI / {user['role'].title()}", page_title, "Local text analysis with separate rule-based indicators")
    st.info(t("The model is trained on English job postings, so predictions on Hindi or Hinglish text are not reliable."))
    st.caption(t("Submitted posting fields and prediction details are saved to your private account history. You can clear them from Analysis History."))

    mode = st.segmented_control(t("Detection mode"), list(MODE_KEYS), default="High recall", key="analyze_detection_mode", label_visibility="visible", format_func=t)
    threshold = threshold_config["modes"][MODE_KEYS[mode]]["threshold"]
    st.caption(f"{mode} · Classification threshold {threshold:.3f}. The frontend warning checkboxes do not alter this model score.")
    with st.container(horizontal=True):
        st.button(t("Load example"), icon=":material/science:", on_click=load_job_example, key="load_example")
        st.button(t("Clear form"), icon=":material/delete:", on_click=clear_job_form, key="clear_form")

    left, right = st.columns([1.35, 0.85], gap="medium")
    with left:
        with st.container(border=True):
            st.markdown(t("**Job information**"))
            c1, c2 = st.columns(2)
            with c1:
                st.text_input(t("Job title *"), key="job_title", max_chars=300, placeholder=t("e.g. Product Designer"))
                st.text_input(t("Company name"), key="company_name", max_chars=300)
                st.text_input(t("Industry"), key="industry", max_chars=120)
            with c2:
                st.text_input(t("Job location"), key="job_location", max_chars=160)
                st.selectbox(t("Work arrangement"), ["", "On-site", "Hybrid", "Remote"], key="work_arrangement", format_func=t)
                st.selectbox(t("Employment type"), ["", "Full-time", "Part-time", "Contract", "Internship", "Temporary"], key="employment_type", format_func=t)
                st.selectbox(t("Experience level"), ["", "Entry level", "Associate", "Mid-Senior", "Director", "Executive"], key="experience_level", format_func=t)
            st.text_area(t("Job description"), key="job_description", max_chars=8000, height=120)
            c1, c2 = st.columns(2)
            with c1:
                st.text_area(t("Responsibilities"), key="responsibilities", max_chars=4000, height=85)
                st.text_area(t("Requirements"), key="job_requirements", max_chars=4000, height=85)
            with c2:
                st.text_area(t("Required skills"), key="required_skills", max_chars=2000, height=85)
                st.text_area(t("Benefits"), key="job_benefits", max_chars=3000, height=85)

        with st.expander("Company and compensation details", expanded=False):
            a, b = st.columns(2)
            with a:
                st.text_area(t("Company profile"), key="company_profile", max_chars=3000, height=95)
                st.text_input(t("Company website"), key="company_website", max_chars=300)
                st.text_input(t("Company contact email"), key="recruiter_email", max_chars=250)
                st.text_input(t("Company size"), key="company_size", max_chars=100)
            with b:
                st.selectbox(t("Currency"), ["USD", "INR", "GBP", "EUR", "CAD", "AUD", "Other"], key="salary_currency", format_func=t)
                st.selectbox(t("Salary period"), ["Hourly", "Monthly", "Annual", "Weekly"], key="salary_period", format_func=t)
                st.number_input("Minimum salary", min_value=0, max_value=100_000_000, step=100, key="minimum_salary")
                st.number_input("Maximum salary", min_value=0, max_value=100_000_000, step=100, key="maximum_salary")

        with st.expander("Additional warning observations", expanded=False):
            st.caption(t("These are your observations only. They never change the model probability."))
            columns = st.columns(2)
            for i, (key, label) in enumerate(FLAG_LABELS):
                with columns[i % 2]: st.checkbox(label, key=key)

        st.button(t("Analyze posting"), icon=":material/manage_search:", type="primary", width="stretch", on_click=_analyze,
                  args=(
                      model,
                      threshold_config,
                      mode,
                      user["id"],
                      db_path,
                      (model_metadata or {}).get("model_identifier") or (model_metadata or {}).get("model_name", ""),
                  ),
                  key="analyze_posting")

    with right:
        storage_error = st.session_state.pop("analysis_storage_error", None)
        if storage_error:
            st.error(t(storage_error))
        with st.container(border=True):
            st.markdown(t("**Job preview**"))
            _render_preview()
        result = st.session_state.get("latest_analysis")
        if result:
            with st.container(border=True):
                st.markdown(t("**Latest analysis**"))
                result_card(result["probability"], result["prediction"] == "Potentially fraudulent", result["mode"], result["threshold"], result["timestamp"])
                _risk_guidance(
                    result["probability"],
                    result["prediction"] == "Potentially fraudulent",
                    result["indicators"],
                )
                st.markdown(t("**Warning indicators**"))
                if result["indicators"]:
                    for indicator in result["indicators"]: warning_card(indicator)
                else:
                    st.success(t("No configured text indicators were returned."))
                if result["observations"]:
                    st.markdown(t("**Your observations**"))
                    for observation in result["observations"]: warning_card(observation)
                    st.caption(t("These observations are user supplied and do not alter model probability."))
            safety_card()
        else:
            with st.container(border=True):
                st.markdown(t("**Analysis result**"))
                empty_state("Ready when you are", "Fill in the posting and run the local frozen model.", ":material/security:")
                st.caption(t("Required fields are marked *. At least one model text field is needed."))
                st.caption(t("Frontend fields and warning observations are kept out of the trained model input."))


def _records_frame(history):
    frame = pd.DataFrame(history)
    if not frame.empty:
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce", utc=True)
    return frame


def analytics_page(user, db_path):
    if user["role"] == "admin":
        from frontend.admin_analytics import admin_analytics_page

        admin_analytics_page(user, db_path, page="analytics")
        return

    role_theme = ROLE_THEMES[user["role"]]
    history = auth_service.get_user_analyses(user["id"], db_path)
    title = "Posting analytics" if user["role"] == "company" else "Your analytics"
    render_header("ScamLens_AI / Analytics", title, "Aggregated analysis data · saved posting details remain private to each account")
    total = len(history)
    fraud = sum(row["prediction"] == "Potentially fraudulent" for row in history)
    legitimate = sum(row["prediction"] == "Likely legitimate" for row in history)
    if not total:
        empty_state("No analytics yet", "Analyze a job posting to build your account dashboard.", ":material/monitoring:")
        if st.button(t("Go to Analyze Job"), icon=":material/search:"):
            st.session_state.active_page = "Analyze Job Posting" if user["role"] == "company" else "Analyze Job"
            st.rerun()
        return
    frame = _records_frame(history)
    with st.grid(4, min_column_width=168, gap="small"):
        for label, value, tone in zip(["Total analyses", "Fraud predictions", "Likely legitimate", "Fraud prediction share"],
                                      [total, fraud, legitimate, f"{fraud / total:.1%}"], ["blue", "red", "green", "orange"]):
            metric_card(label, value, "Your account", "query_stats", tone)
    a, b = st.columns(2)
    with a:
        with st.container(border=True):
            st.markdown(t("**Prediction distribution**"))
            prediction_frame = pd.DataFrame(
                {"Predictions": [fraud, legitimate]},
                index=["Potentially fraudulent", "Likely legitimate"],
            )
            st.bar_chart(prediction_frame, horizontal=True, color=["#F43F5E"], alt="Prediction counts")
    with b:
        with st.container(border=True):
            st.markdown(t("**Analysis activity**"))
            activity = frame.dropna(subset=["timestamp"]).assign(day=lambda x: x.timestamp.dt.strftime("%b %d")).groupby("day").size().rename("Analyses").to_frame()
            if activity.empty: empty_state("No timestamp data", "Activity timeline is unavailable.")
            else: st.area_chart(activity, color=role_theme["primary"], height=280, alt="Analysis activity by day")
    a, b = st.columns(2)
    with a:
        with st.container(border=True):
            st.markdown(t("**Detection mode usage**"))
            mode_counts = frame["mode"].value_counts().to_dict()
            st.bar_chart(pd.DataFrame({"Analyses": mode_counts}), color=role_theme["secondary"], alt="Analysis count by detection mode")
    with b:
        with st.container(border=True):
            st.markdown(t("**Warning indicator frequency**"))
            warnings = Counter(
                (indicator for row in history for indicator in row.get("indicators", []))
            )
            if warnings: st.bar_chart(pd.DataFrame({"Occurrences": dict(warnings.most_common(8))}), horizontal=True, color="#F59E0B", alt="Warning indicators observed in this session")
            else: empty_state("No indicators returned", "No configured text warning indicators have been observed.")


def history_page(user, db_path):
    render_header("ScamLens_AI / History", "Analysis history", "Private account records, including submitted posting details")
    history = auth_service.get_user_analyses(user["id"], db_path)
    if not history:
        empty_state("No analyses recorded", "Completed job checks will appear here.", ":material/history:")
        return
    frame = _records_frame(history)
    controls = st.columns([1, 2, 1])
    with controls[0]: prediction_filter = st.selectbox(t("Prediction"), ["All", "Potentially fraudulent", "Likely legitimate"], format_func=t)
    with controls[1]: search = st.text_input(t("Search title or company"), placeholder=t("Type to filter history"))
    filtered = frame.copy()
    if prediction_filter != "All": filtered = filtered[filtered.prediction == prediction_filter]
    if search.strip():
        needle = search.strip().casefold()
        filtered = filtered[filtered.apply(lambda row: needle in str(row.title).casefold() or needle in str(row.company).casefold(), axis=1)]
    display = filtered.sort_values("timestamp", ascending=False).copy()
    display["probability"] = display["probability"].astype(float)
    st.dataframe(display[["timestamp", "title", "company", "prediction", "probability", "mode"]], hide_index=True, width="stretch",
                 column_config={"probability": st.column_config.ProgressColumn("Fraud probability", min_value=0, max_value=1, format="percent"),
                                "timestamp": st.column_config.DatetimeColumn("Analyzed", format="YYYY-MM-DD HH:mm")}, alt="Filtered session analysis history")
    csv = filtered[["timestamp", "title", "company", "prediction", "probability", "mode"]].to_csv(index=False).encode("utf-8")
    a, b = st.columns(2)
    with a: st.download_button(t("Export filtered CSV"), csv, "scamlens_analysis_history.csv", "text/csv", icon=":material/download:", width="stretch")
    with b:
        if st.button(t("Clear history"), icon=":material/delete:", width="stretch"):
            auth_service.clear_user_analyses(user["id"], db_path)
            st.session_state.pop("latest_analysis", None)
            st.rerun()
    if not display.empty:
        options = {
            f"{row.title} · {row.company} · {row.timestamp.strftime('%Y-%m-%d %H:%M')} · #{int(row.id)}": int(row.id)
            for row in display.itertuples()
        }
        selected_label = st.selectbox(t("Inspect saved analysis"), list(options))
        details = auth_service.get_analysis_details(user["id"], options[selected_label], db_path)
        if details:
            with st.expander(t("Saved posting details"), expanded=True):
                st.write(f"**{t('Prediction')}:** {t(details['prediction'])}")
                st.write(f"**{t('Fraud probability')}:** {details['probability']:.1%}")
                st.write(f"**{t('Detection mode')}:** {t(details['mode'])}")
                st.write(f"**{t('Model identifier')}:** {details['model_identifier'] or t('Unavailable')}")
                if details["inputs"]:
                    st.json(details["inputs"])
                else:
                    st.caption(t("Detailed inputs are not available for this older record."))


def safety_center_page():
    render_header("ScamLens_AI / Safety", "Safety center", "Practical checks to take before responding to a job offer")
    safety_card()
    with st.container(border=True):
        st.markdown(t("**Before sharing personal information**"))
        st.markdown(t("- Confirm the opening on the employer's official careers page.\n- Check the exact sender domain and contact the company using a trusted number.\n- Never share a one-time code, account password, or banking login.\n- Pause if a recruiter asks you to pay before employment begins."))
    with st.container(border=True):
        st.markdown(t("**About ScamLens_AI results**"))
        st.write(t("The frozen text-only model estimates similarity to patterns in its training data. Rule-based indicators are separate review prompts. Neither verifies a company or proves that a posting is fraudulent."))


def profile_page(user, db_path):
    render_header("ScamLens_AI / Profile", "Your profile", "Update basic account and company information")
    st.caption(f"{user['role'].title()} account · {user['email']}")
    with st.form("account_profile_form"):
        name = st.text_input(t("Name"), value=user["name"], max_chars=120)
        company_name = company_website = company_industry = ""
        if user["role"] == "company":
            company_name = st.text_input(t("Company name"), value=user.get("company_name", ""), max_chars=180)
            company_website = st.text_input(t("Company website"), value=user.get("company_website", ""), max_chars=300)
            company_industry = st.text_input(t("Industry"), value=user.get("company_industry", ""), max_chars=120)
        if st.form_submit_button(t("Save profile"), type="primary", width="stretch"):
            try:
                auth_service.update_profile(user["id"], name, company_name, company_website, company_industry, db_path)
                st.success(t("Profile updated."))
                st.rerun()
            except (ValueError, auth_service.DatabaseError) as error:
                st.error(str(error))


def company_profile_page(user, db_path):
    profile_page(user, db_path)


def user_management_page(user, db_path):
    if user.get("role") != "admin":
        st.error(t("Administrator access is required to view this page."))
        return

    render_header("ScamLens_AI / Admin", "User management", "Review registered accounts and account status")
    notice = st.session_state.pop("admin_user_status_notice", None)
    if notice:
        st.success(t(notice))

    pending = st.session_state.get("admin_pending_status_change")
    if pending:
        st.warning(
            t(
                "Confirm changing {name}'s account status to {status}.",
                name=pending["name"],
                status=t(pending["status"].title()),
            )
        )
        confirm, cancel = st.columns(2)
        with confirm:
            if st.button(t("Confirm status change"), type="primary", key="admin_confirm_status_change"):
                try:
                    auth_service.set_user_status(
                        pending["user_id"], pending["status"], user["id"], db_path
                    )
                    st.session_state.pop("admin_pending_status_change", None)
                    st.session_state["admin_user_status_notice"] = "Account status updated."
                    st.rerun()
                except (ValueError, auth_service.DatabaseError) as error:
                    st.error(str(error))
        with cancel:
            if st.button(t("Cancel"), key="admin_cancel_status_change"):
                st.session_state.pop("admin_pending_status_change", None)
                st.rerun()

    filters = st.columns(3)
    with filters[0]:
        search = st.text_input(t("Search name or email"), key="admin_user_search")
    with filters[1]:
        role_filter = st.selectbox(
            t("User role"),
            ["all", "candidate", "company", "admin"],
            format_func=lambda value: t("All roles") if value == "all" else t(value.title()),
            key="admin_user_role_filter",
        )
    with filters[2]:
        status_filter = st.selectbox(
            t("Account status"),
            ["all", "active", "inactive"],
            format_func=lambda value: t("All statuses") if value == "all" else t(value.title()),
            key="admin_user_status_filter",
        )

    result = auth_service.search_admin_users(
        search=search,
        role=None if role_filter == "all" else role_filter,
        status=None if status_filter == "all" else status_filter,
        limit=50,
        db_path=db_path,
    )
    if not result["users"]:
        empty_state("No matching accounts", "Try changing the search text or filters.")
        return

    page_count = max(1, (result["total"] + 49) // 50)
    if st.session_state.get("admin_users_page", 1) > page_count:
        st.session_state["admin_users_page"] = page_count
    page_number = st.number_input(
        t("Page"),
        min_value=1,
        max_value=page_count,
        step=1,
        key="admin_users_page",
    )
    if page_number > 1:
        result = auth_service.search_admin_users(
            search=search,
            role=None if role_filter == "all" else role_filter,
            status=None if status_filter == "all" else status_filter,
            limit=50,
            offset=(page_number - 1) * 50,
            db_path=db_path,
        )
    st.caption(
        t(
            "Showing {start}-{end} of {total} accounts",
            start=(page_number - 1) * 50 + 1,
            end=(page_number - 1) * 50 + len(result["users"]),
            total=result["total"],
        )
    )
    users = result["users"]
    table = pd.DataFrame(users).drop(columns=["id"]).rename(
        columns={
            "name": t("Full name"),
            "email": t("Email"),
            "role": t("Role"),
            "status": t("Account status"),
            "company_name": t("Company name"),
            "created_at": t("Registered"),
            "last_login_at": t("Last sign-in"),
        }
    )
    table[t("Role")] = table[t("Role")].map(lambda value: t(value.title()))
    table[t("Account status")] = table[t("Account status")].map(lambda value: t(value.title()))
    st.dataframe(table, hide_index=True, width="stretch", alt=t("Registered account list"))
    choices = {item["id"]: item for item in users}
    selected_id = st.selectbox(
        t("Select an account"),
        list(choices),
        format_func=lambda user_id: (
            f"{choices[user_id]['name']} · {choices[user_id]['email']} · "
            f"{t(choices[user_id]['role'].title())} · {t(choices[user_id]['status'].title())}"
        ),
        key="admin_selected_user",
    )
    selected = choices[selected_id]
    action_status = "inactive" if selected["status"] == "active" else "active"
    action_label = "Deactivate account" if action_status == "inactive" else "Reactivate account"
    if st.button(
        t(action_label),
        icon=":material/block:" if action_status == "inactive" else ":material/check_circle:",
        disabled=selected["id"] == user["id"] and action_status == "inactive",
        key="admin_request_status_change",
    ):
        st.session_state["admin_pending_status_change"] = {
            "user_id": selected["id"],
            "name": selected["name"],
            "status": action_status,
        }
        st.rerun()
    st.caption(t("Deactivating an account revokes its active sessions. The last active administrator cannot be deactivated."))


def admin_system_status_page(metadata, db_path, admin_setup_status):
    render_header("ScamLens_AI / Admin", "System status", "Local app, authentication database, and model runtime")
    st.success(t("Frozen model loaded and verified for this process."))
    st.metric(t("Model"), metadata.get("model_name", "Unavailable"), border=True)
    db_path = Path(db_path)
    with st.container(border=True):
        st.markdown(t("**Authentication store**"))
        st.write(f"SQLite initialized: **{'Yes' if db_path.is_file() else 'No'}**")
        st.write(t("Password storage: **salted scrypt hashes**"))
        st.write(f"Database location: `{db_path.name}`")
        st.write(t("Session lifetime: **12 hours**"))
    with st.container(border=True):
        st.markdown(t("**Administrator provisioning**"))
        if admin_setup_status.startswith("Admin account initialized") or admin_setup_status == "admin exists":
            st.success(t("An administrator account is present."))
        elif admin_setup_status == "not configured":
            st.info(t("No admin provisioning environment variables were supplied on this startup. Existing administrators remain available."))
        else:
            st.warning(admin_setup_status)


def insights_page():
    render_header("ScamLens_AI / Model", "Model insights", "Frozen artifact metadata and documented evaluation metrics")
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8")) if METADATA_PATH.is_file() else {}
    thresholds = json.loads(THRESHOLD_PATH.read_text(encoding="utf-8")) if THRESHOLD_PATH.is_file() else {}
    metrics = json.loads(FINAL_METRICS_PATH.read_text(encoding="utf-8")) if FINAL_METRICS_PATH.is_file() else {}
    model_name = metadata.get("model_name", "Metric unavailable in current model metadata")
    st.caption(model_name)
    details = [
        ("Model type", metadata.get("model_type")), ("Model version", metadata.get("model_identifier", metrics.get("model_identifier"))),
        ("Dataset", "Employment Scam Aegean Dataset (EMSCAD)"), ("Calibration", metadata.get("calibration")),
        ("Text feature", metadata.get("text_feature")), ("Training rows", metadata.get("training_rows")),
        ("Validation rows", metadata.get("validation_rows")), ("Test rows", metadata.get("test_rows_reserved")),
    ]
    cols = st.columns(4)
    for i, (label, value) in enumerate(details[:4]): cols[i].metric(label, value if value is not None else "Metric unavailable in current model metadata", border=True)
    with st.container(border=True):
        st.markdown(t("**Frozen model metadata**"))
        st.dataframe(pd.DataFrame([(k, str(v) if v is not None else "Metric unavailable in current model metadata") for k, v in details], columns=["Property", "Value"]), hide_index=True, width="stretch", alt="Model metadata properties")
    test_metrics = metrics.get("test_metrics", {})
    if test_metrics:
        metric_rows = []
        for mode_key, values in test_metrics.items():
            metric_rows.append({"Mode": thresholds.get("modes", {}).get(mode_key, {}).get("mode_name", mode_key),
                                "Precision": values.get("fraud_precision"), "Recall": values.get("fraud_recall"),
                                "F1": values.get("fraud_f1_score"), "ROC-AUC": values.get("roc_auc"),
                                "PR-AUC": values.get("pr_auc")})
        with st.container(border=True):
            st.markdown(t("**Documented held-out test metrics**"))
            st.dataframe(pd.DataFrame(metric_rows).style.format({c: "{:.2%}" for c in ["Precision", "Recall", "F1", "ROC-AUC", "PR-AUC"]}), hide_index=True, width="stretch", alt="Documented test metrics by detection mode")
        mode = st.selectbox(t("Confusion matrix mode"), list(MODE_KEYS), index=2, format_func=t)
        values = test_metrics.get(MODE_KEYS[mode], {})
        matrix = values.get("confusion_matrix")
        if matrix:
            st.caption(f"Confusion matrix for {mode} · rows = actual class [legitimate, fraudulent], columns = predicted class [legitimate, fraudulent]")
            st.dataframe(pd.DataFrame(matrix, index=["Actual legitimate", "Actual fraudulent"], columns=["Predicted legitimate", "Predicted fraudulent"]), alt="Held-out test confusion matrix")
    else:
        st.info(t("Metric unavailable in current model metadata."))
    with st.container(border=True):
        st.markdown(t("**Classification thresholds**"))
        rows = []
        for key, item in thresholds.get("modes", {}).items():
            rows.append({"Mode": item.get("mode_name", key), "Threshold": item.get("threshold"),
                         "Validation precision": item.get("validation_precision"), "Validation recall": item.get("validation_recall"),
                         "Validation F1": item.get("validation_f1")})
        if rows:
            st.dataframe(pd.DataFrame(rows).style.format({c: "{:.2%}" for c in ["Validation precision", "Validation recall", "Validation F1"]} | {"Threshold": "{:.3f}"}), hide_index=True, width="stretch", alt="Configured thresholds and validation metrics")
        else: st.info(t("Metric unavailable in current model metadata."))
    with st.container(border=True):
        st.markdown(t("**How to read this model**"))
        st.markdown(t("- The model is frozen and text-only; it processes combined posting text locally.\n- Warning indicators are separate pattern-based heuristics and do not change model probability.\n- The selected operating mode supplies a validation-configured classification threshold.\n- Probability and classification are estimates; false positives and false negatives are possible."))


def about_page():
    render_header("ScamLens_AI / About", "Detect. Analyze. Stay Safe.", "A local first-pass review tool for job postings")
    a, b = st.columns([1, 2.5], vertical_alignment="center")
    with a: render_logo(width=240)
    with b:
        st.markdown(t("### ScamLens_AI"))
        st.write(t("An academic fake-job-posting screening interface that combines a calibrated text-only machine-learning model with separate rule-based indicators."))
    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown(t("**Privacy**"))
            st.write(t("Inference runs locally in the Streamlit process. Submitted posting details are stored in private account-scoped history, never sent to an external service, and can be deleted from Analysis History. Admin views use aggregates without exposing posting text."))
    with right:
        with st.container(border=True):
            st.markdown(t("**Model boundaries**"))
            st.write(t("The model is frozen and text-only. Frontend fields and user-selected warning observations are excluded from its input. Rule-based indicators are separate and do not change the score."))
    with st.container(border=True):
        st.markdown(t("**Safety note**"))
        st.warning(t("Machine-learning predictions are estimates and are not proof of fraud or legitimacy. Verify employers independently, never pay to apply, and protect sensitive information."))

