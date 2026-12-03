"""Candidate-owned analysis history, saved reports, and historical PDF export."""

from datetime import date

import streamlit as st

from frontend.components import empty_state, result_card, safety_card, status_badge, warning_card
from frontend.i18n import t
from frontend.ui import render_header
from utils import auth_service
from utils.report_pdf import build_analysis_pdf


PAGE_SIZE = 20
PREDICTIONS = ("Potentially fraudulent", "Likely legitimate")
REPORT_FIELD_LABELS = {
    "industry": "Industry",
    "job_location": "Location",
    "work_arrangement": "Work arrangement",
    "employment_type": "Employment type",
    "experience_level": "Experience level",
    "responsibilities": "Responsibilities",
    "job_requirements": "Requirements",
    "required_skills": "Required skills",
    "company_profile": "Company profile",
    "company_website": "Company website",
    "recruiter_email": "Recruiter email",
    "company_size": "Company size",
    "minimum_salary": "Minimum salary",
    "maximum_salary": "Maximum salary",
    "salary_currency": "Salary currency",
    "salary_period": "Salary period",
    "job_benefits": "Benefits",
}


def _result_label(prediction):
    return (
        "Suspicious / Potential Scam"
        if prediction == "Potentially fraudulent"
        else "Legitimate Job"
    )


def _date_range_values(value):
    if isinstance(value, (tuple, list)):
        if not value:
            return None, None
        if len(value) == 1:
            return value[0], None
        return value[0], value[1]
    if isinstance(value, date):
        return value, value
    return None, None


def _flash_notice():
    notice = st.session_state.pop("candidate_reports_notice", None)
    if notice == "saved":
        st.success(t("Report saved."))
    elif notice == "removed":
        st.success(t("Bookmark removed."))
    elif notice == "cleared":
        st.success(t("Analysis history cleared."))


def _set_selected_report(analysis_id):
    st.session_state["candidate_reports_selected_id"] = int(analysis_id)


def _render_filters(saved_only):
    prefix = "candidate_reports_saved" if saved_only else "candidate_reports_history"
    with st.form(f"{prefix}_filters"):
        first_row = st.columns((2, 1, 1))
        with first_row[0]:
            search = st.text_input(
                t("Search by job title or company"),
                key=f"{prefix}_search",
                max_chars=300,
            )
        with first_row[1]:
            prediction = st.selectbox(
                t("Prediction type"),
                ("All", *PREDICTIONS),
                key=f"{prefix}_prediction",
                format_func=t,
            )
        with first_row[2]:
            sort_label = st.selectbox(
                t("Sort by"),
                ("Newest first", "Oldest first"),
                key=f"{prefix}_sort",
                format_func=t,
            )
        date_range = st.date_input(
            t("Date range"),
            value=(),
            key=f"{prefix}_date_range",
        )
        submitted = st.form_submit_button(t("Apply filters"), width="stretch")
    if submitted:
        st.session_state[f"{prefix}_page"] = 1
    start_date, end_date = _date_range_values(date_range)
    return {
        "search": search,
        "prediction": None if prediction == "All" else prediction,
        "start_date": start_date,
        "end_date": end_date,
        "sort": "newest" if sort_label == "Newest first" else "oldest",
    }


def _render_record_card(record, saved_only, user_id, db_path):
    with st.container(border=True):
        title_column, result_column = st.columns((3, 1))
        with title_column:
            st.subheader(record["title"] or t("Untitled posting"))
            st.caption(f"{record['company'] or t('Company not provided')} · {record['timestamp']}")
        with result_column:
            tone = "red" if record["prediction"] == "Potentially fraudulent" else "green"
            status_badge(_result_label(record["prediction"]), tone)
        if record["description_preview"]:
            st.text(record["description_preview"])
        else:
            st.caption(t("No job description was stored for this analysis."))
        detail_columns = st.columns((1, 1))
        with detail_columns[0]:
            st.metric(t("Scam probability"), f"{record['probability']:.1%}")
        with detail_columns[1]:
            st.caption(t("Analysis ID"))
            st.text(str(record["id"]))
        action_columns = st.columns((1, 1))
        with action_columns[0]:
            if st.button(
                t("Open report"),
                key=f"candidate_reports_open_{record['id']}",
                icon=":material/description:",
                width="stretch",
            ):
                _set_selected_report(record["id"])
                st.rerun()
        with action_columns[1]:
            if record["is_saved"]:
                if st.button(
                    t("Remove bookmark"),
                    key=f"candidate_reports_remove_{record['id']}",
                    icon=":material/bookmark_remove:",
                    width="stretch",
                ):
                    if auth_service.remove_candidate_analysis_bookmark(
                        user_id,
                        record["id"],
                        db_path,
                    ):
                        st.session_state["candidate_reports_notice"] = "removed"
                        st.rerun()
                    st.warning(t("This report could not be updated. Refresh and try again."))
            elif not saved_only and st.button(
                t("Save report"),
                key=f"candidate_reports_save_{record['id']}",
                icon=":material/bookmark_add:",
                width="stretch",
            ):
                if auth_service.add_candidate_analysis_bookmark(
                    user_id,
                    record["id"],
                    db_path,
                ):
                    st.session_state["candidate_reports_notice"] = "saved"
                    st.rerun()
                st.warning(t("This report could not be updated. Refresh and try again."))


def _render_report_details(user, db_path):
    analysis_id = st.session_state.get("candidate_reports_selected_id")
    if analysis_id is None:
        return
    st.divider()
    st.subheader(t("Detailed analysis report"))
    if (
        not isinstance(analysis_id, int) or isinstance(analysis_id, bool)
        or not 1 <= analysis_id <= 9223372036854775807
    ):
        st.session_state.pop("candidate_reports_selected_id", None)
        st.info(t("This report is unavailable."))
        return
    report = auth_service.get_candidate_analysis_report(user["id"], analysis_id, db_path)
    if report is None:
        st.session_state.pop("candidate_reports_selected_id", None)
        st.info(t("This report is unavailable."))
        return

    with st.container(border=True):
        st.subheader(report["title"] or t("Untitled posting"))
        result_card(
            report["probability"],
            report["prediction"] == "Potentially fraudulent",
            report["mode"],
            report["threshold"],
            report["timestamp"],
        )
        st.markdown(f"#### {t('Job information')}")
        st.write(f"**{t('Company')}:** {report['company'] or t('Company not provided')}")
        inputs = report["inputs"]
        for key, label in REPORT_FIELD_LABELS.items():
            if key in {"salary_currency", "salary_period"} and not (
                inputs.get("minimum_salary") or inputs.get("maximum_salary")
            ):
                continue
            value = inputs.get(key)
            if value is not None and value != "" and value is not False and value != 0:
                st.write(f"**{t(label)}**")
                st.text(str(value))
        description = inputs.get("job_description")
        if isinstance(description, str) and description.strip():
            st.write(f"**{t('Job description')}**")
            st.text_area(
                t("Historical job description"),
                value=description,
                height=220,
                disabled=True,
                key=f"candidate_reports_description_{report['id']}",
            )
        else:
            st.caption(t("Detailed inputs are not available for this older record."))

        flagged = [
            label for key, label in (
                ("flag_payment", "Payment requested"),
                ("flag_training", "Training fee"),
                ("flag_equipment", "Equipment fee"),
                ("flag_no_interview", "No interview process"),
                ("flag_salary", "Unrealistic salary"),
                ("flag_urgent", "Urgent hiring pressure"),
                ("flag_too_good", "Too-good-to-be-true offer"),
                ("flag_missing_company", "Missing company information"),
                ("flag_suspicious_contact", "Suspicious communication method"),
                ("flag_other", "Other red flags"),
            )
            if inputs.get(key) is True
        ]
        if flagged:
            st.markdown(f"#### {t('Your review observations')}")
            for label in flagged:
                st.write(f"• {t(label)}")

        if report["indicators"]:
            st.markdown(f"#### {t('Stored warning indicators')}")
            for indicator in report["indicators"]:
                warning_card(indicator)
        else:
            st.caption(t("No warning indicators were stored for this analysis."))

        st.markdown(f"#### {t('Analysis details')}")
        st.write(f"**{t('Analysis date')}:** {report['timestamp']}")
        st.write(f"**{t('Detection mode')}:** {t(report['mode'])}")
        st.write(f"**{t('Model identifier')}:** {report['model_identifier'] or t('Unavailable')}")

        st.markdown(f"#### {t('Safety recommendations')}")
        safety_card()

        action_columns = st.columns(2)
        with action_columns[0]:
            if report["is_saved"]:
                if st.button(
                    t("Remove bookmark"),
                    key=f"candidate_reports_detail_remove_{report['id']}",
                    icon=":material/bookmark_remove:",
                    width="stretch",
                ):
                    if auth_service.remove_candidate_analysis_bookmark(user["id"], report["id"], db_path):
                        st.session_state["candidate_reports_notice"] = "removed"
                        st.rerun()
                    st.warning(t("This report could not be updated. Refresh and try again."))
            elif st.button(
                t("Save report"),
                key=f"candidate_reports_detail_save_{report['id']}",
                icon=":material/bookmark_add:",
                width="stretch",
            ):
                if auth_service.add_candidate_analysis_bookmark(user["id"], report["id"], db_path):
                    st.session_state["candidate_reports_notice"] = "saved"
                    st.rerun()
                st.warning(t("This report could not be updated. Refresh and try again."))
        with action_columns[1]:
            pdf_data = build_analysis_pdf(report)
            st.download_button(
                t("Download PDF report"),
                data=pdf_data,
                file_name=f"scamlens-analysis-{report['id']}.pdf",
                mime="application/pdf",
                key=f"candidate_reports_pdf_{report['id']}",
                icon=":material/download:",
                width="stretch",
            )


def _render_candidate_reports_page(user, db_path, saved_only):
    if user.get("role") != "candidate":
        st.error(t("Candidate access is required to view these reports."))
        return
    _flash_notice()

    title = "Saved Reports" if saved_only else "My Analysis History"
    subtitle = (
        "Your bookmarked job analysis reports"
        if saved_only
        else "Private historical job analyses and their stored prediction details"
    )
    render_header("ScamLens_AI / Candidate", title, subtitle)
    filters = _render_filters(saved_only)
    page_key = "candidate_reports_saved_page" if saved_only else "candidate_reports_history_page"
    page = max(1, int(st.session_state.get(page_key, 1)))

    result = auth_service.list_candidate_analysis_history(
        user["id"],
        db_path,
        search=filters["search"],
        prediction=filters["prediction"],
        start_date=filters["start_date"],
        end_date=filters["end_date"],
        sort=filters["sort"],
        limit=PAGE_SIZE,
        offset=(page - 1) * PAGE_SIZE,
        saved_only=saved_only,
    )
    total = result["total"]
    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    if page > total_pages:
        page = total_pages
        st.session_state[page_key] = page
        result = auth_service.list_candidate_analysis_history(
            user["id"],
            db_path,
            search=filters["search"],
            prediction=filters["prediction"],
            start_date=filters["start_date"],
            end_date=filters["end_date"],
            sort=filters["sort"],
            limit=PAGE_SIZE,
            offset=(page - 1) * PAGE_SIZE,
            saved_only=saved_only,
        )
        total = result["total"]
        total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)

    if total == 0:
        if saved_only:
            empty_state("No saved reports", "Bookmark an analysis from your history to keep it here.", ":material/bookmark:")
        elif filters["search"] or filters["prediction"] or filters["start_date"] or filters["end_date"]:
            empty_state("No matching analyses", "Try changing the search text or filters.", ":material/search_off:")
        else:
            empty_state("No analyses recorded", "Completed job analyses will appear here.", ":material/history:")
    else:
        st.caption(
            t(
                "Showing {shown} of {total} {noun}",
                shown=len(result["records"]),
                total=total,
                noun=t("saved reports" if saved_only else "analyses"),
            )
        )
        if not saved_only:
            def export_filtered_history():
                return auth_service.export_candidate_analysis_history_csv(
                    user["id"],
                    db_path,
                    search=filters["search"],
                    prediction=filters["prediction"],
                    start_date=filters["start_date"],
                    end_date=filters["end_date"],
                    sort=filters["sort"],
                )

            st.download_button(
                t("Export filtered CSV"),
                data=export_filtered_history,
                file_name="scamlens_analysis_history.csv",
                mime="text/csv",
                key="candidate_reports_export_csv",
                icon=":material/download:",
                width="stretch",
            )
        for record in result["records"]:
            _render_record_card(record, saved_only, user["id"], db_path)

        if total_pages > 1:
            previous, page_label, following = st.columns((1, 2, 1))
            with previous:
                if st.button(
                    t("Previous"),
                    disabled=page <= 1,
                    key=f"{page_key}_previous",
                    width="stretch",
                ):
                    st.session_state[page_key] = page - 1
                    st.rerun()
            with page_label:
                st.caption(t("Page {page} of {total_pages}", page=page, total_pages=total_pages))
            with following:
                if st.button(
                    t("Next"),
                    disabled=page >= total_pages,
                    key=f"{page_key}_next",
                    width="stretch",
                ):
                    st.session_state[page_key] = page + 1
                    st.rerun()

    _render_report_details(user, db_path)

    if not saved_only and total:
        st.divider()
        if st.button(t("Clear history"), icon=":material/delete:", key="candidate_reports_clear_history"):
            st.session_state["candidate_reports_confirm_clear"] = True
        if st.session_state.get("candidate_reports_confirm_clear"):
            st.warning(t("This permanently removes all of your analysis history and saved bookmarks."))
            confirm, cancel = st.columns(2)
            with confirm:
                if st.button(t("Confirm clear history"), key="candidate_reports_confirm_clear_button"):
                    auth_service.clear_candidate_analysis_history(user["id"], db_path)
                    for key in ("candidate_reports_selected_id", "candidate_reports_confirm_clear"):
                        st.session_state.pop(key, None)
                    st.session_state.pop("latest_analysis", None)
                    st.session_state["candidate_reports_notice"] = "cleared"
                    st.rerun()
            with cancel:
                if st.button(t("Cancel"), key="candidate_reports_cancel_clear_button"):
                    st.session_state.pop("candidate_reports_confirm_clear", None)
                    st.rerun()


def candidate_analysis_history_page(user, db_path):
    _render_candidate_reports_page(user, db_path, saved_only=False)


def saved_reports_page(user, db_path):
    _render_candidate_reports_page(user, db_path, saved_only=True)
