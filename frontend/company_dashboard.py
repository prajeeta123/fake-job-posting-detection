"""Compatibility entry point for the Company Dashboard modules."""

from frontend.company_jobs import (
    applications_page,
    company_overview_page,
    company_profile_page,
    job_analytics_page,
    manage_jobs_page,
    post_job_page,
)

__all__ = [
    "applications_page",
    "company_overview_page",
    "company_profile_page",
    "job_analytics_page",
    "manage_jobs_page",
    "post_job_page",
]
