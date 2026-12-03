"""Offline text comparison of a recruiter email with a company website.

No network lookups are performed. A match is not verification.
"""

import re
from urllib.parse import urlsplit

FREE_EMAIL_DOMAINS = frozenset({
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.in", "outlook.com",
    "hotmail.com", "live.com", "rediffmail.com", "icloud.com", "aol.com",
    "proton.me", "protonmail.com", "yandex.com", "mail.com",
})


def website_host(website: str) -> str:
    value = (website or "").strip().lower()
    if not value or any(character.isspace() for character in value):
        return ""
    if "://" not in value:
        value = "https://" + value
    try:
        host = urlsplit(value).hostname or ""
    except ValueError:
        return ""
    host = host.rstrip(".").removeprefix("www.")
    return host if "." in host else ""


def email_domain(email: str) -> str:
    match = re.fullmatch(r"[^@\s]+@([^@\s]+\.[^@\s.]+)", (email or "").strip().lower())
    return match.group(1) if match else ""


def compare_domains(website: str, email: str) -> str:
    """Return invalid_email, free_email, invalid_website, match, or mismatch.

    ``match`` means the email domain equals the website host or is a subdomain
    of it. Other relationships are reported as a mismatch for manual review.
    """
    domain = email_domain(email)
    if not domain:
        return "invalid_email"
    if domain in FREE_EMAIL_DOMAINS:
        return "free_email"
    host = website_host(website)
    if not host:
        return "invalid_website"
    if domain == host or domain.endswith("." + host):
        return "match"
    return "mismatch"
