"""Database-backed analytics dashboard for administrator accounts."""

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from frontend.i18n import t
from frontend.ui import render_header
from utils import auth_service


def _selected_date_range(value):
    if isinstance(value, (tuple, list)):
        if not value:
            return None, None
        if len(value) == 1:
            return value[0], value[0]
        return value[0], value[1]
    return value, value


def _show_table(rows, columns, labels, alt):
    if not rows:
        st.info(t("No records match the selected filters."))
        return
    frame = pd.DataFrame(rows)
    frame = frame[columns].rename(columns=labels)
    st.dataframe(frame, hide_index=True, width="stretch", alt=t(alt))


def admin_analytics_page(user, db_path, page="dashboard"):
    if user.get("role") != "admin":
        st.error(t("Administrator access is required to view this page."))
        return

    title = "Admin dashboard" if page == "dashboard" else "Application analytics"
    subtitle = (
        "Application metrics and activity from the existing local database"
        if page == "dashboard"
        else "Filter analysis and registration trends stored in the local database"
    )
    render_header("ScamLens_AI / Administration", title, subtitle)

    date_bounds = auth_service.get_admin_date_bounds(db_path)
    today = date.today()
    default_start = date_bounds["first_date"] or today - timedelta(days=30)
    default_end = date_bounds["last_date"] or today
    if default_start > default_end:
        default_start = default_end

    with st.popover(t("Filters"), icon=":material/filter_alt:"):
        with st.form("admin_analytics_filters"):
            selected_dates = st.date_input(
                t("Activity date range"),
                value=(default_start, default_end),
                key="admin_analytics_date_range",
            )
            prediction = st.selectbox(
                t("Prediction type"),
                ["all", "Potentially fraudulent", "Likely legitimate"],
                format_func=lambda value: t("All prediction types") if value == "all" else t(value),
                key="admin_analytics_prediction",
            )
            role = st.selectbox(
                t("User role"),
                ["all", "candidate", "company", "admin"],
                format_func=lambda value: t("All roles") if value == "all" else t(value.title()),
                key="admin_analytics_role",
            )
            search = st.text_input(
                t("Search by user"),
                placeholder=t("Search name or email"),
                key="admin_analytics_search",
            )
            interval = st.selectbox(
                t("Trend interval"),
                ["day", "week", "month"],
                format_func=lambda value: t({"day": "Daily", "week": "Weekly", "month": "Monthly"}[value]),
                key="admin_analytics_interval",
            )
            st.form_submit_button(t("Apply filters"), type="primary")

    start_date, end_date = _selected_date_range(selected_dates)
    prediction_filter = None if prediction == "all" else prediction
    role_filter = None if role == "all" else role
    try:
        data = auth_service.get_admin_dashboard_data(
            db_path,
            start_date=start_date,
            end_date=end_date,
            prediction=prediction_filter,
            role=role_filter,
            search=search,
            interval=interval,
        )
    except ValueError as error:
        st.error(t(str(error)))
        return

    if st.button(t("Refresh analytics"), icon=":material/refresh:", key="admin_analytics_refresh"):
        st.rerun()

    st.caption(
        t("Activity from {start} through {end} · updates on refresh or filter changes", start=start_date, end=end_date)
    )
    metrics = data["summary"]
    with st.grid(3, min_column_width=240, gap="small"):
        st.metric(t("Total registered users"), metrics["total_users"], icon=":material/groups:", border=True)
        st.metric(t("Total candidates"), metrics["candidates"], icon=":material/person:", border=True)
        st.metric(t("Total companies"), metrics["companies"], icon=":material/business:", border=True)
        st.metric(t("Total job analyses"), metrics["total_analyses"], icon=":material/analytics:", border=True)
        st.metric(t("Suspicious jobs detected"), metrics["suspicious"], icon=":material/gpp_bad:", border=True)
        st.metric(t("Legitimate jobs detected"), metrics["legitimate"], icon=":material/verified_user:", border=True)
        st.metric(t("Analyses today"), metrics["today"], icon=":material/today:", border=True)
        st.metric(t("Suspicious detection rate"), f"{metrics['suspicious_rate']:.1%}", icon=":material/percent:", border=True)

    st.subheader(t("Job detection analytics"))
    distribution, trend = st.columns(2)
    with distribution:
        with st.container(border=True):
            st.markdown(t("**Scam vs legitimate detections**"))
            prediction_frame = pd.DataFrame(
                [
                    {"prediction": t("Potentially fraudulent"), "analyses": data["prediction_distribution"].get("Potentially fraudulent", 0)},
                    {"prediction": t("Likely legitimate"), "analyses": data["prediction_distribution"].get("Likely legitimate", 0)},
                ]
            )
            st.bar_chart(
                prediction_frame,
                x="prediction",
                y="analyses",
                horizontal=True,
                alt=t("Scam and legitimate job detection counts"),
            )
    with trend:
        with st.container(border=True):
            st.markdown(t("**Analysis trends**"))
            trend_frame = pd.DataFrame(data["analysis_trend"])
            if trend_frame.empty:
                st.info(t("No records match the selected filters."))
            else:
                st.line_chart(
                    trend_frame,
                    x="period",
                    y="analyses",
                    alt=t("Job analyses over time"),
                )

    categories, confidence = st.columns(2)
    with categories:
        with st.container(border=True):
            st.markdown(t("**Most detected suspicious categories**"))
            category_frame = pd.DataFrame(data["fraud_categories"])
            if category_frame.empty:
                st.info(t("No category data is available for suspicious analyses in this range."))
            else:
                category_frame = category_frame.rename(
                    columns={"industry": t("Industry"), "detections": t("Detections")}
                )
                st.bar_chart(
                    category_frame,
                    x=t("Industry"),
                    y=t("Detections"),
                    horizontal=True,
                    alt=t("Suspicious detections by industry"),
                )
    with confidence:
        with st.container(border=True):
            st.markdown(t("**Prediction confidence distribution**"))
            confidence_frame = pd.DataFrame(data["confidence_distribution"])
            if confidence_frame.empty:
                st.info(t("No records match the selected filters."))
            else:
                confidence_frame = confidence_frame.rename(
                    columns={"range": t("Confidence range"), "count": t("Analyses")}
                )
                st.bar_chart(
                    confidence_frame,
                    x=t("Confidence range"),
                    y=t("Analyses"),
                    alt=t("Prediction confidence bands"),
                )

    st.subheader(t("User analytics"))
    role_chart, growth_chart = st.columns(2)
    with role_chart:
        with st.container(border=True):
            st.markdown(t("**Users by role**"))
            role_frame = pd.DataFrame(
                [
                    {"role": t(role_name.title()), "users": count}
                    for role_name, count in data["role_distribution"].items()
                ]
            )
            if role_frame.empty:
                st.info(t("No records match the selected filters."))
            else:
                st.bar_chart(role_frame, x="role", y="users", alt=t("User distribution by role"))
    with growth_chart:
        with st.container(border=True):
            st.markdown(t("**User registrations over time**"))
            growth_frame = pd.DataFrame(data["user_growth"])
            if growth_frame.empty:
                st.info(t("No records match the selected filters."))
            else:
                growth_frame["role"] = growth_frame["role"].map(lambda value: t(value.title()))
                growth_frame = growth_frame.pivot(
                    index="period", columns="role", values="registrations"
                ).fillna(0)
                st.line_chart(growth_frame, alt=t("User registrations by role over time"))

    st.subheader(t("Recent activity"))
    analysis_tab, suspicious_tab, users_tab = st.tabs(
        [t("Recent analyses"), t("Recent suspicious detections"), t("Recent registrations")]
    )
    with analysis_tab:
        _show_table(
            data["recent_analyses"],
            ["timestamp", "title", "company", "prediction", "probability", "user", "role"],
            {
                "timestamp": t("Analyzed"),
                "title": t("Job title"),
                "company": t("Company"),
                "prediction": t("Prediction"),
                "probability": t("Fraud probability"),
                "user": t("User"),
                "role": t("Role"),
            },
            "Recent job analyses",
        )
    with suspicious_tab:
        _show_table(
            data["recent_suspicious"],
            ["timestamp", "title", "company", "probability", "user", "role"],
            {
                "timestamp": t("Analyzed"),
                "title": t("Job title"),
                "company": t("Company"),
                "probability": t("Fraud probability"),
                "user": t("User"),
                "role": t("Role"),
            },
            "Recent suspicious job detections",
        )
    with users_tab:
        _show_table(
            data["recent_users"],
            ["registered_at", "name", "role", "status"],
            {
                "registered_at": t("Registered"),
                "name": t("Full name"),
                "role": t("Role"),
                "status": t("Account status"),
            },
            "Recent user registrations",
        )
