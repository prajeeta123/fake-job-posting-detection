"""Role-aware candidate and company dashboard overview."""

from collections import Counter

import pandas as pd
import streamlit as st

from frontend.components import empty_state, metric_card, render_donut, safety_card
from frontend.ui import ROLE_THEMES, render_header


def _history_frame(history):
    if not history:
        return pd.DataFrame()
    frame = pd.DataFrame(history)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce", utc=True)
    return frame.dropna(subset=["timestamp"])


def render_dashboard(user, role, history):
    candidate = role == "candidate"
    title = "Candidate dashboard" if candidate else "Company dashboard"
    subtitle = "Your recent job checks and safety signals" if candidate else "Screen postings and review account activity"
    fraud = sum(row.get("prediction") == "Potentially fraudulent" for row in history)
    legitimate = sum(row.get("prediction") == "Likely legitimate" for row in history)
    total = len(history)
    role_theme = ROLE_THEMES[role]

    render_header(f"ScamLens_AI / {role.title()}", title, subtitle)
    with st.grid(4, min_column_width=168, gap="small"):
        metric_card("Total analyses", total, "Your account", "query_stats", "blue")
        metric_card("Potentially fraudulent", fraud, "Threshold-based predictions", "warning", "red")
        metric_card("Likely legitimate", legitimate, "Threshold-based predictions", "verified_user", "green")
        metric_card("Account", "Active", "Role from account record", "memory", "teal")

    left, right = st.columns([1, 1.28], gap="small")
    with left:
        with st.container(border=True):
            st.markdown("**Detection overview**")
            st.caption(f"{total} analyses associated with this account")
            render_donut({"Potentially fraudulent": fraud, "Likely legitimate": legitimate}, role)
    with right:
        with st.container(border=True):
            st.markdown("**Analysis activity**")
            st.caption("Completed analyses over time · account history")
            frame = _history_frame(history)
            if frame.empty:
                empty_state("No activity yet", "Complete an analysis to populate your timeline.", ":material/timeline:")
            else:
                daily = frame.assign(day=frame.timestamp.dt.strftime("%b %d")).groupby("day").size().rename("Analyses").to_frame()
                st.line_chart(daily, height=215, color=role_theme["primary"], alt="Account analyses by day")

    left, right = st.columns([1, 1.28], gap="small")
    with left:
        with st.container(border=True):
            st.markdown("**Prediction distribution**")
            st.caption("Binary outcomes using the selected detection threshold")
            if history:
                st.bar_chart(pd.DataFrame({"Predictions": [fraud, legitimate]}, index=["Potentially fraudulent", "Likely legitimate"]), horizontal=True, height=210, color=["#F43F5E"], alt="Account prediction counts")
            else:
                empty_state("Nothing to compare", "Prediction counts appear after your first analysis.")
    with right:
        with st.container(border=True):
            st.markdown("**Posting review signals**" if not candidate else "**Safety signals**")
            st.caption("Detection mode usage and returned text indicators")
            if history:
                modes = Counter(row.get("mode", "Unknown") for row in history)
                st.bar_chart(pd.DataFrame({"Analyses": modes}), height=125, color=role_theme["secondary"], alt="Detection mode usage")
                warnings = Counter(indicator for row in history for indicator in row.get("indicators", []))
                if warnings:
                    st.caption("Most frequently returned indicators")
                    st.bar_chart(pd.DataFrame({"Occurrences": dict(warnings.most_common(4))}), horizontal=True, height=155, color="#F59E0B", alt="Frequently returned warning indicators")
                else:
                    st.caption("No configured text indicators have been returned yet.")
            else:
                empty_state("Your activity appears here", "Run a posting through the analysis workspace.")

    with st.container(border=True):
        st.markdown("**Recent analyses**" if candidate else "**Recently screened postings**")
        if history:
            recent = pd.DataFrame(history[:5])
            st.dataframe(
                recent[["timestamp", "title", "company", "prediction", "probability", "mode"]],
                hide_index=True,
                width="stretch",
                column_config={"probability": st.column_config.ProgressColumn("Fraud probability", min_value=0, max_value=1, format="percent")},
                alt="Recent account analysis summaries",
            )
        else:
            empty_state("No recent checks", "Your completed posting analyses will be listed here.", ":material/history:")
        if not candidate:
            st.caption("Risk and warning indicators are review signals. Screening does not verify a company or job posting.")

    if candidate:
        safety_card()
    st.markdown('<div class="sl-disclaimer">Model output is an estimate. ScamLens_AI does not verify employers or companies.</div>', unsafe_allow_html=True)
