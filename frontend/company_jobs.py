"""Company-owned profile, job listings, and job analytics."""

from datetime import date
from uuid import uuid4

import pandas as pd
import streamlit as st

from frontend.components import empty_state, metric_card
from frontend.i18n import t
from frontend.ui import render_header
from utils import auth_service


STATUSES = ("draft", "active", "inactive", "closed")


def company_overview_page(user, db_path):
    render_header("ScamLens_AI / Company", "Company Overview", "Live metrics for your authenticated company account")
    data = auth_service.get_company_job_dashboard(user["id"], db_path)
    columns = st.columns(5)
    for column, title, value in zip(columns, (
        "Total jobs", "Active jobs", "Inactive jobs", "Closed jobs", "Draft jobs",
    ), (
        data["total_jobs"], data["active_jobs"], data["inactive_jobs"],
        data["closed_jobs"], data["draft_jobs"],
    ), strict=False):
        with column:
            metric_card(title, str(value), "", "analytics", "green")
    st.divider()
    if data["recent_jobs"]:
        st.subheader(t("Recent job activity"))
        frame = pd.DataFrame([
            {
                "Title": job["title"],
                "Status": t(job["status"].title()),
                "Category": job["category"] or t("Not provided"),
                "Location": job["location"] or t("Not provided"),
                "Updated": job["updated_at"],
            }
            for job in data["recent_jobs"]
        ])
        st.dataframe(frame, hide_index=True, width="stretch")
    else:
        empty_state("No jobs posted", "Post your first job to begin tracking company activity.", ":material/work:")


def company_profile_page(user, db_path):
    render_header("ScamLens_AI / Company", "Company Profile", "Manage the public business details associated with this account")
    profile = auth_service.get_company_profile(user["id"], db_path)
    if profile is None:
        st.error(t("Company access is required."))
        return
    left, right = st.columns((1, 1))
    with left:
        with st.form("company_profile_edit"):
            company_name = st.text_input(t("Company name"), value=profile["company_name"], max_chars=180)
            description = st.text_area(t("Company description"), value=profile["company_description"], height=160)
            website = st.text_input(t("Company website"), value=profile["company_website"], max_chars=300)
            industry = st.text_input(t("Industry"), value=profile["company_industry"], max_chars=120)
            location = st.text_input(t("Company location"), value=profile["company_location"], max_chars=180)
            contact_email = st.text_input(t("Contact email"), value=profile["company_contact_email"], max_chars=254)
            phone = st.text_input(t("Contact phone"), value=profile["company_phone"], max_chars=40)
            logo = st.text_input(t("Company logo URL"), value=profile["company_logo"], max_chars=300)
            submitted = st.form_submit_button(t("Save profile"), type="primary", width="stretch")
        if submitted:
            try:
                auth_service.update_company_profile(
                    user["id"], company_name=company_name, description=description,
                    website=website, industry=industry, location=location,
                    contact_email=contact_email, phone=phone, logo=logo, db_path=db_path,
                )
                st.success(t("Company profile updated."))
                st.rerun()
            except (ValueError, auth_service.DatabaseError) as error:
                st.error(str(error))
    with right:
        with st.container(border=True):
            st.subheader(profile["company_name"] or t("Company"))
            if profile["company_logo"]:
                st.image(profile["company_logo"], width=120)
            if profile["company_description"]:
                st.write(profile["company_description"])
            if profile["company_industry"]:
                st.caption(f"{t('Industry')}: {profile['company_industry']}")
            if profile["company_location"]:
                st.caption(f"{t('Location')}: {profile['company_location']}")
            if profile["company_website"]:
                st.link_button(t("Visit website"), profile["company_website"], width="stretch")
            if profile["company_contact_email"]:
                st.caption(f"{t('Contact email')}: {profile['company_contact_email']}")
            if profile["company_phone"]:
                st.caption(f"{t('Contact phone')}: {profile['company_phone']}")


def post_job_page(user, db_path):
    render_header("ScamLens_AI / Company", "Post a Job", "Create and publish a company-owned job listing")
    profile = auth_service.get_company_profile(user["id"], db_path)
    if profile is None:
        st.error(t("Company access is required."))
        return
    with st.form("company_post_job", clear_on_submit=False):
        a, b = st.columns(2)
        with a:
            title = st.text_input(t("Job title *"), max_chars=300)
            category = st.text_input(t("Job category"), max_chars=120)
            location = st.text_input(t("Job location"), max_chars=180)
            employment_type = st.selectbox(t("Employment type"), ("Full-time", "Part-time", "Contract", "Internship", "Temporary"))
            work_mode = st.selectbox(t("Work mode"), ("On-site", "Remote", "Hybrid"))
        with b:
            experience_level = st.text_input(t("Experience level"), max_chars=120)
            education_requirements = st.text_input(t("Education requirements"), max_chars=1000)
            required_skills = st.text_area(t("Required skills"), height=100)
            application_url = st.text_input(t("Application URL"), max_chars=500)
            application_instructions = st.text_area(t("Application instructions"), height=100)
        description = st.text_area(t("Job description *"), height=220)
        c, d, e, f = st.columns(4)
        with c:
            minimum_salary = st.number_input(t("Minimum salary"), min_value=0.0, step=1000.0)
        with d:
            maximum_salary = st.number_input(t("Maximum salary"), min_value=0.0, step=1000.0)
        with e:
            currency = st.selectbox(t("Currency"), ("USD", "EUR", "GBP", "INR", "CAD", "AUD"))
        with f:
            salary_period = st.selectbox(t("Salary period"), ("Annual", "Monthly", "Weekly", "Hourly"))
        deadline = st.date_input(t("Application deadline"), value=None)
        status = st.selectbox(t("Listing status"), ("draft", "active"), format_func=lambda value: t(value.title()))
        submitted = st.form_submit_button(t("Save job"), type="primary", width="stretch")
    if submitted:
        if not st.session_state.get("company_post_idempotency"):
            st.session_state["company_post_idempotency"] = str(uuid4())
        try:
            created = auth_service.create_job_listing(
                user["id"],
                {
                    "title": title,
                    "description": description,
                    "category": category,
                    "location": location,
                    "employment_type": employment_type,
                    "work_mode": work_mode,
                    "minimum_salary": minimum_salary,
                    "maximum_salary": maximum_salary,
                    "currency": currency,
                    "salary_period": salary_period,
                    "required_skills": required_skills,
                    "experience_level": experience_level,
                    "education_requirements": education_requirements,
                    "application_deadline": deadline.isoformat() if isinstance(deadline, date) else "",
                    "application_url": application_url,
                    "application_instructions": application_instructions,
                    "status": status,
                    "idempotency_key": st.session_state["company_post_idempotency"],
                },
                db_path,
            )
            st.success(t("Job saved successfully."))
            st.session_state["company_post_idempotency"] = str(uuid4())
            st.session_state["company_manage_selected_id"] = created["id"]
            st.rerun()
        except (ValueError, auth_service.DatabaseError) as error:
            st.error(str(error))


def manage_jobs_page(user, db_path):
    render_header("ScamLens_AI / Company", "Manage Jobs", "Search, edit, publish, deactivate, and close your listings")
    search = st.text_input(t("Search by job title"), key="company_jobs_search")
    a, b, c, d = st.columns(4)
    with a:
        status = st.selectbox(t("Status"), ("All", *STATUSES), format_func=lambda value: t(value.title()))
    with b:
        category = st.text_input(t("Category"))
    with c:
        employment_type = st.text_input(t("Employment type"))
    with d:
        sort = st.selectbox(t("Sort by"), ("Newest first", "Oldest first"))
    result = auth_service.list_company_jobs(
        user["id"], db_path,
        search=search,
        status=None if status == "All" else status,
        category=category.strip() or None,
        employment_type=employment_type.strip() or None,
        sort="newest" if sort == "Newest first" else "oldest",
        limit=100,
    )
    if not result["jobs"]:
        empty_state("No matching jobs", "Create a job or adjust your filters.", ":material/work:")
        return
    for job in result["jobs"]:
        with st.container(border=True):
            title_column, status_column = st.columns((3, 1))
            with title_column:
                st.subheader(job["title"])
                st.caption(
                    f"{job['category'] or t('Category not provided')} · "
                    f"{job['location'] or t('Location not provided')} · "
                    f"{job['employment_type'] or t('Employment type not provided')}"
                )
                st.caption(f"{t('Posted')}: {job['created_at']}")
                if job["application_deadline"]:
                    st.caption(f"{t('Application deadline')}: {job['application_deadline']}")
            with status_column:
                tone = "green" if job["status"] == "active" else "amber" if job["status"] == "draft" else "red"
                st.badge(t(job["status"].title()), icon=":material/circle:", color=tone)
            action_columns = st.columns((1, 1, 1, 1))
            with action_columns[0]:
                if job["status"] == "closed":
                    st.button(t("Closed"), disabled=True, key=f"company_job_closed_{job['id']}", width="stretch")
                elif st.button(t("Activate"), key=f"company_job_activate_{job['id']}", width="stretch"):
                    try:
                        auth_service.set_job_listing_status(user["id"], job["id"], "active", db_path)
                        st.rerun()
                    except (ValueError, auth_service.DatabaseError) as error:
                        st.error(str(error))
            with action_columns[1]:
                if job["status"] != "closed" and st.button(t("Deactivate"), key=f"company_job_deactivate_{job['id']}", width="stretch"):
                    try:
                        auth_service.set_job_listing_status(user["id"], job["id"], "inactive", db_path)
                        st.rerun()
                    except (ValueError, auth_service.DatabaseError) as error:
                        st.error(str(error))
            with action_columns[2]:
                if job["status"] != "closed" and st.button(t("Close job"), key=f"company_job_close_{job['id']}", width="stretch"):
                    st.session_state[f"company_job_confirm_close_{job['id']}"] = True
            with action_columns[3]:
                if st.button(t("Delete"), key=f"company_job_delete_{job['id']}", width="stretch"):
                    st.session_state[f"company_job_confirm_delete_{job['id']}"] = True
            if st.session_state.pop(f"company_job_confirm_close_{job['id']}", False):
                st.warning(t("Close this job permanently? It will not be reopened."))
                confirm, cancel = st.columns(2)
                if confirm.button(t("Confirm close"), key=f"company_job_confirm_close_button_{job['id']}"):
                    auth_service.set_job_listing_status(user["id"], job["id"], "closed", db_path)
                    st.rerun()
                if cancel.button(t("Cancel"), key=f"company_job_cancel_close_{job['id']}"):
                    st.rerun()
            if st.session_state.pop(f"company_job_confirm_delete_{job['id']}", False):
                st.warning(t("Delete this job permanently?"))
                confirm, cancel = st.columns(2)
                if confirm.button(t("Confirm delete"), key=f"company_job_confirm_delete_button_{job['id']}"):
                    if auth_service.delete_job_listing(user["id"], job["id"], db_path):
                        st.rerun()
                if cancel.button(t("Cancel"), key=f"company_job_cancel_delete_{job['id']}"):
                    st.rerun()
            with st.expander(t("View job details")):
                st.write(f"**{t('Job description')}**")
                st.text(job["description"])
                st.write(f"**{t('Work mode')}:** {job['work_mode'] or t('Not provided')}")
                st.write(f"**{t('Experience level')}:** {job['experience_level'] or t('Not provided')}")
                st.write(f"**{t('Required skills')}:** {job['required_skills'] or t('Not provided')}")
                st.write(f"**{t('Application URL')}:** {job['application_url'] or t('Not provided')}")
                if job["status"] != "closed":
                    with st.form(f"company_job_edit_{job['id']}"):
                        edit_title = st.text_input(t("Job title"), value=job["title"], max_chars=300)
                        edit_description = st.text_area(
                            t("Job description"),
                            value=job["description"],
                            height=180,
                        )
                        edit_category = st.text_input(t("Job category"), value=job["category"], max_chars=120)
                        edit_location = st.text_input(t("Job location"), value=job["location"], max_chars=180)
                        edit_type = st.text_input(
                            t("Employment type"),
                            value=job["employment_type"],
                            max_chars=80,
                        )
                        edit_work_mode = st.selectbox(
                            t("Work mode"),
                            ("On-site", "Remote", "Hybrid"),
                            index=("On-site", "Remote", "Hybrid").index(job["work_mode"])
                            if job["work_mode"] in ("On-site", "Remote", "Hybrid")
                            else 0,
                        )
                        if st.form_submit_button(t("Save changes"), type="primary", width="stretch"):
                            try:
                                auth_service.update_job_listing(
                                    user["id"],
                                    job["id"],
                                    {
                                        "title": edit_title,
                                        "description": edit_description,
                                        "category": edit_category,
                                        "location": edit_location,
                                        "employment_type": edit_type,
                                        "work_mode": edit_work_mode,
                                    },
                                    db_path=db_path,
                                )
                                st.success(t("Job updated successfully."))
                                st.rerun()
                            except (ValueError, auth_service.DatabaseError) as error:
                                st.error(str(error))


def job_analytics_page(user, db_path):
    render_header("ScamLens_AI / Company", "Job Analytics", "Actual listing statistics for this company")
    data = auth_service.get_company_job_dashboard(user["id"], db_path)
    columns = st.columns(4)
    for column, label, value in zip(columns, (
        "Total jobs", "Active jobs", "Closed jobs", "Draft jobs",
    ), (
        data["total_jobs"], data["active_jobs"], data["closed_jobs"], data["draft_jobs"],
    ), strict=False):
        with column:
            metric_card(label, str(value), "", "analytics", "green")
    st.divider()
    left, right = st.columns(2)
    with left:
        if data["category_distribution"]:
            st.subheader(t("Jobs by category"))
            st.bar_chart(pd.DataFrame({"Jobs": data["category_distribution"]}), horizontal=True)
        else:
            empty_state("No category data", "Add categories to job listings to see this chart.", ":material/category:")
    with right:
        jobs = auth_service.list_company_jobs(user["id"], db_path, limit=100)["jobs"]
        status_counts = pd.Series([job["status"] for job in jobs]).value_counts().to_dict() if jobs else {}
        if status_counts:
            st.subheader(t("Listing status"))
            st.bar_chart(pd.DataFrame({"Listings": status_counts}), horizontal=True)
        else:
            empty_state("No listing data", "Job status trends will appear after posting.", ":material/pie_chart:")
    st.caption(t("Application metrics are unavailable because this application does not track applications or job views."))


def applications_page(user, db_path):
    render_header("ScamLens_AI / Company", "Applications", "Candidate interest management")
    empty_state(
        "Applications not available",
        "This application does not currently track candidate applications or job views.",
        ":material/person_search:",
    )
