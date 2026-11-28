"""Canonical text and feature preprocessing for the fake job detector."""

import html
import re
from collections.abc import Iterable

import pandas as pd


TEXT_FIELDS = [
    "title",
    "company_profile",
    "description",
    "requirements",
    "benefits",
]

CATEGORICAL_FIELDS = [
    "location",
    "department",
    "salary_range",
    "employment_type",
    "required_experience",
    "required_education",
    "industry",
    "function",
    "telecommuting",
    "has_company_logo",
    "has_questions",
]

URL_PATTERN = r"\b(?:https?://|www\.)\S+"
EMAIL_PATTERN = r"\b[\w.+%-]+@[\w.-]+\.[a-z]{2,}\b"
PHONE_PATTERN = r"(?<!\w)(?:\+?\d[\d().\s-]{5,}\d)(?!\w)"

SCAM_PATTERNS = {
    "contains_urgent_language": r"\b(?:urgent(?:ly)?|asap|immediately|hiring now|start immediately)\b",
    "contains_fee_request": r"\b(?:application|processing|registration|upfront|training)\s+fees?\b|\bpay\s+(?:an?\s+)?(?:application\s+)?fee\b|\bdeposit required\b",
    "contains_easy_money": r"\b(?:easy money|quick cash|earn money fast|get rich(?: quick)?|guaranteed income)\b",
    "contains_no_experience": r"\bno (?:previous )?experience (?:required|needed|necessary)\b",
    "contains_work_from_home": r"\bwork[- ]from[- ]home\b|\bremote work\b|\bwork remotely\b",
    "contains_cryptocurrency_payment": r"\b(?:bitcoin|crypto(?:currency)?)\b.{0,40}\b(?:pay(?:ment)?|paid|salary|wage|compensation)\b|\b(?:pay(?:ment)?|paid|salary|wage|compensation)\b.{0,40}\b(?:bitcoin|crypto(?:currency)?)\b",
    "contains_whatsapp_or_telegram": r"\bwhats\s?app\b|\btelegram\b",
}


def normalize_missing(value: object) -> str:
    if pd.isna(value):
        return ""
    text = str(value).strip()
    return "" if text == "" else text


def normalize_text(value: object) -> str:
    text = normalize_missing(value)
    text = html.unescape(text).lower()
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(URL_PATTERN, " URL ", text, flags=re.IGNORECASE)
    text = re.sub(EMAIL_PATTERN, " EMAIL ", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def combined_posting_text(row: pd.Series, text_fields: Iterable[str] = TEXT_FIELDS) -> str:
    fields = [normalize_missing(row.get(field, "")) for field in text_fields]
    normalized_parts = [normalize_text(field) for field in fields]
    return re.sub(r"\s+", " ", " ".join(normalized_parts)).strip()


def normalized_duplicate_text(combined_text: str) -> str:
    normalized = normalize_text(combined_text)
    return re.sub(r"[^a-z0-9]+", " ", normalized).strip()


def engineer_features(raw_text: str, description: str, requirements: str, company_profile: str) -> dict[str, int]:
    combined = normalize_text(raw_text)
    engineered = {
        "raw__description_length": len(normalize_missing(description)),
        "raw__requirements_length": len(normalize_missing(requirements)),
        "raw__word_count": len(re.findall(r"\b\w+\b", combined)),
        "raw__character_count": len(combined),
        "raw__url_count": len(re.findall(URL_PATTERN, raw_text, flags=re.IGNORECASE)),
        "raw__email_count": len(re.findall(EMAIL_PATTERN, raw_text, flags=re.IGNORECASE)),
        "raw__phone_count": len(re.findall(PHONE_PATTERN, raw_text)),
        "raw__exclamation_count": raw_text.count("!"),
        "raw__missing_company_profile": int(normalize_missing(company_profile) == ""),
    }
    for feature_name, pattern in SCAM_PATTERNS.items():
        engineered[f"raw__{feature_name}"] = int(
            bool(re.search(pattern, combined, flags=re.IGNORECASE))
        )
    return engineered

