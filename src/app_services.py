"""Frozen-model loading and text-only inference helpers for Streamlit."""

import hashlib
import json
import re
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from preprocessing import (
    EMAIL_PATTERN,
    PHONE_PATTERN,
    URL_PATTERN,
    combined_posting_text,
)


EXPECTED_CHECKSUM = "27c1673eabb09bebab9be45bf999e6c2ac8a89b80776a0c9ee2398aadcef5212"
EXPECTED_THRESHOLDS = {
    "precision_focused": 0.558,
    "balanced": 0.500,
    "high_recall": 0.157,
}
TEXT_FIELDS = ["title", "company_profile", "description", "requirements", "benefits"]


class ApplicationArtifactError(RuntimeError):
    pass


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_threshold_config(threshold_path: Path) -> dict:
    if not threshold_path.is_file():
        raise ApplicationArtifactError(f"Threshold configuration is missing: {threshold_path}")
    try:
        config = json.loads(threshold_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ApplicationArtifactError("Threshold configuration contains invalid JSON.") from error
    if not isinstance(config, dict):
        raise ApplicationArtifactError("Threshold configuration must be a JSON object.")

    modes = config.get("modes")
    if not isinstance(modes, dict):
        raise ApplicationArtifactError("Threshold configuration is missing the modes object.")
    for mode_key in ("precision_focused", "balanced", "high_recall"):
        mode = modes.get(mode_key)
        if not isinstance(mode, dict):
            raise ApplicationArtifactError(f"Missing threshold mode: {mode_key}")
        threshold = mode.get("threshold")
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
            raise ApplicationArtifactError(f"Threshold for {mode_key} must be numeric.")
        if not 0.0 <= float(threshold) <= 1.0:
            raise ApplicationArtifactError(f"Threshold for {mode_key} must be between 0 and 1.")
        if abs(float(threshold) - EXPECTED_THRESHOLDS[mode_key]) > 1e-12:
            raise ApplicationArtifactError(
                f"Frozen threshold mismatch for {mode_key}: expected "
                f"{EXPECTED_THRESHOLDS[mode_key]:.3f}."
            )
    if config.get("model_identifier") != "text_only_linear_svm_sigmoid_calibrated":
        raise ApplicationArtifactError("Threshold configuration belongs to an unexpected model.")
    if config.get("test_used_for_threshold_selection") is not False:
        raise ApplicationArtifactError("Threshold configuration does not confirm validation-only selection.")
    return config


def load_frozen_model(
    model_path: Path,
    threshold_path: Path,
    metadata_path: Path,
    expected_checksum: str = EXPECTED_CHECKSUM,
):
    for path in (model_path, threshold_path, metadata_path):
        if not path.is_file():
            raise ApplicationArtifactError(f"Required frozen-model file is missing: {path}")

    try:
        actual_checksum = file_sha256(model_path)
    except OSError as error:
        raise ApplicationArtifactError("The frozen model cannot be read.") from error
    if actual_checksum.lower() != expected_checksum.lower():
        raise ApplicationArtifactError(
            "Frozen model checksum mismatch. Loading stopped; the artifact was not modified."
        )

    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ApplicationArtifactError("Frozen model metadata contains invalid JSON.") from error
    if metadata.get("checksum_sha256", "").lower() != expected_checksum.lower():
        raise ApplicationArtifactError("Frozen model metadata checksum mismatch.")
    if metadata.get("model_type") != "sklearn.calibration.CalibratedClassifierCV":
        raise ApplicationArtifactError("Frozen model metadata has an unexpected model type.")
    if metadata.get("calibration") != "sigmoid":
        raise ApplicationArtifactError("Frozen model is not sigmoid calibrated.")

    try:
        model = joblib.load(model_path)
    except Exception as error:
        raise ApplicationArtifactError("The frozen model could not be loaded.") from error

    if type(model).__name__ != "CalibratedClassifierCV":
        raise ApplicationArtifactError("Loaded artifact is not a calibrated classifier.")
    if not hasattr(model, "calibrated_classifiers_") or not model.calibrated_classifiers_:
        raise ApplicationArtifactError("Loaded artifact has no fitted calibration components.")
    classes = np.asarray(getattr(model, "classes_", []))
    if not np.array_equal(classes, np.asarray([0, 1])):
        raise ApplicationArtifactError("Loaded artifact must expose fraud classes [0, 1].")

    component = model.calibrated_classifiers_[0]
    pipeline = getattr(component, "estimator", None)
    if pipeline is None or not hasattr(pipeline, "named_steps"):
        raise ApplicationArtifactError("Loaded artifact lacks a complete preprocessing pipeline.")
    preprocessor = pipeline.named_steps.get("preprocessor")
    classifier = pipeline.named_steps.get("classifier")
    if preprocessor is None or classifier is None:
        raise ApplicationArtifactError("Loaded pipeline is missing preprocessor or classifier.")
    transformers = getattr(preprocessor, "transformers", [])
    if len(transformers) != 1 or transformers[0][0] != "text":
        raise ApplicationArtifactError("Loaded model is not a text-only pipeline.")
    tfidf = transformers[0][1]
    if getattr(tfidf, "analyzer", None) != "word":
        raise ApplicationArtifactError("Loaded model TF-IDF analyzer is not word-based.")
    if tuple(getattr(tfidf, "ngram_range", ()) ) != (1, 2):
        raise ApplicationArtifactError("Loaded model TF-IDF is not configured for word 1-2 grams.")
    if getattr(tfidf, "max_features", None) != 10000:
        raise ApplicationArtifactError("Loaded model TF-IDF vocabulary limit is not 10000.")
    if getattr(tfidf, "min_df", None) != 2:
        raise ApplicationArtifactError("Loaded model TF-IDF minimum document frequency is not 2.")
    if getattr(tfidf, "sublinear_tf", None) is not True:
        raise ApplicationArtifactError("Loaded model TF-IDF sublinear scaling is not enabled.")

    threshold_config = load_threshold_config(threshold_path)
    return model, threshold_config, metadata


def build_model_input(
    title: str,
    company_name: str,
    company_profile: str,
    description: str,
    requirements: str,
    benefits: str,
) -> pd.DataFrame:
    fields = {
        "title": title,
        "company_name": company_name,
        "company_profile": company_profile,
        "description": description,
        "requirements": requirements,
        "benefits": benefits,
    }
    for name, value in fields.items():
        if not isinstance(value, str):
            raise ValueError(f"{name} must be text.")
    profile = company_profile.strip()
    if company_name.strip():
        profile = " ".join(
            part for part in (company_name.strip(), profile) if part
        )
    row = {
        "title": title,
        "company_profile": profile,
        "description": description,
        "requirements": requirements,
        "benefits": benefits,
    }
    combined_text = combined_posting_text(pd.Series(row))
    return pd.DataFrame([{"combined_text": combined_text}])


def validate_job_posting(
    title: str,
    company_name: str,
    company_profile: str,
    description: str,
    requirements: str,
    benefits: str,
) -> str:
    fields = (
        title,
        company_name,
        company_profile,
        description,
        requirements,
        benefits,
    )
    if any(not isinstance(value, str) for value in fields):
        raise ValueError("Job-posting fields must contain text.")
    values = (title, company_name, company_profile, description, requirements, benefits)
    if not any(value.strip() for value in values):
        raise ValueError("Enter at least one job-posting detail.")
    model_input = build_model_input(
        title, company_name, company_profile, description, requirements, benefits
    )
    if not model_input.at[0, "combined_text"].strip():
        raise ValueError("The posting text is empty after preprocessing.")
    return model_input.at[0, "combined_text"]


def predict_probability(model, model_input: pd.DataFrame) -> float:
    try:
        probabilities = np.asarray(model.predict_proba(model_input), dtype=float)
    except Exception as error:
        raise ApplicationArtifactError("Prediction failed for the supplied posting.") from error
    classes = np.asarray(getattr(model, "classes_", []))
    fraud_indices = np.flatnonzero(classes == 1)
    if probabilities.ndim != 2 or probabilities.shape != (1, len(classes)):
        raise ApplicationArtifactError(
            f"Unexpected probability output shape: {getattr(probabilities, 'shape', None)}"
        )
    if len(fraud_indices) != 1:
        raise ApplicationArtifactError("Could not identify the fraud probability column.")
    probability = float(probabilities[0, fraud_indices[0]])
    if not np.isfinite(probability) or not 0.0 <= probability <= 1.0:
        raise ApplicationArtifactError("The model returned an invalid fraud probability.")
    return probability


def warning_indicators(
    title: str,
    company_name: str,
    company_profile: str,
    description: str,
    requirements: str,
    benefits: str,
) -> list[str]:
    fields = (
        title,
        company_name,
        company_profile,
        description,
        requirements,
        benefits,
    )
    if any(not isinstance(value, str) for value in fields):
        raise ValueError("Job-posting fields must contain text.")
    raw_text = " ".join(
        value or "" for value in (
            title, company_name, company_profile, description, requirements, benefits
        )
    )
    lower = raw_text.lower()
    indicators = []
    if re.search(r"\b(registration|application|processing|training|equipment|security)\s+(fee|deposit|payment)\b|\bpay\s+(?:a|an|the)?\s*(fee|deposit)\b", lower):
        indicators.append("A registration, application, processing, training, equipment, or security fee/payment is requested.")
    if re.search(r"\b(deposit|advance payment|wire transfer)\b", lower):
        indicators.append("A deposit, advance payment, or wire-transfer request was mentioned.")
    if re.search(r"\bbitcoin|crypto(?:currency)?\b", lower):
        indicators.append("Cryptocurrency or digital-asset payment wording was mentioned.")
    if re.search(r"\bwhatsapp|telegram|signal\b", lower):
        indicators.append("WhatsApp, Telegram, Signal, or another messaging application was named as a contact channel.")
    if re.search(r"\burgent(?:ly)?|immediately|hiring now|act now|limited time\b", lower):
        indicators.append("Urgent or pressure-oriented language was found.")
    if re.search(r"\bearn (?:money )?quick|easy money|guaranteed income|get rich quick\b", lower):
        indicators.append("Easy-money or guaranteed-income wording was found.")
    if re.search(r"\bno (?:previous )?experience (?:required|needed|necessary)\b|entry level", lower):
        indicators.append("No prior experience or entry-level wording was mentioned.")
    if re.search(r"\bremote|work from home|work-at-home\b", lower):
        indicators.append("Remote or work-from-home wording was mentioned.")
    if not company_profile.strip() and not company_name.strip():
        indicators.append("Company name and company profile are missing.")
    if re.search(r"\b(ssn|social security|bank account|passport|password|otp)\b", lower):
        indicators.append("Sensitive personal or financial information was requested.")
    if re.search(r"\b[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}\b", lower):
        indicators.append("An email address was included as a contact detail.")
    if re.search(r"(?:https?://|www\.)", lower):
        indicators.append("A website or external link was included.")
    if re.findall(PHONE_PATTERN, raw_text):
        indicators.append("A phone-like number was included.")
    return indicators
