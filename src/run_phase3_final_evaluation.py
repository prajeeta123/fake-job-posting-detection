"""Freeze the verified Phase 2 winning artifact and evaluate it once on the test partition."""

import hashlib
import json
import platform
import shutil
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import scipy
import sklearn
import xgboost
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC


PROJECT_DIR = Path(__file__).resolve().parents[1]
WINNING_SOURCE = PROJECT_DIR / "experiments" / "phase2" / "text_only_linear_svm_sigmoid_calibrated.joblib"
FINAL_DIR = PROJECT_DIR / "models" / "final_candidate"
FINAL_MODEL = FINAL_DIR / "text_only_linear_svm_sigmoid_calibrated.joblib"
PHASE2_RESULTS = PROJECT_DIR / "experiments" / "phase2" / "experiment_results.json"
PROCESSED_PATH = PROJECT_DIR / "data" / "processed" / "processed_job_postings.csv"
RAW_PATH = PROJECT_DIR / "data" / "raw" / "DataSet.csv"
REPORT_DIR = PROJECT_DIR / "report"

PRECISION_THRESHOLD = 0.558
BALANCED_THRESHOLD = 0.500
HIGH_RECALL_THRESHOLD = 0.157


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def metrics(y_true, probabilities, threshold):
    predictions = (probabilities >= threshold).astype("int8")
    tn, fp, fn, tp = confusion_matrix(y_true, predictions, labels=[0, 1]).ravel()
    return {
        "threshold": float(threshold),
        "accuracy": float(accuracy_score(y_true, predictions)),
        "fraud_precision": float(precision_score(y_true, predictions, pos_label=1, zero_division=0)),
        "fraud_recall": float(recall_score(y_true, predictions, pos_label=1, zero_division=0)),
        "fraud_f1_score": float(f1_score(y_true, predictions, pos_label=1, zero_division=0)),
        "pr_auc": float(average_precision_score(y_true, probabilities)),
        "roc_auc": float(roc_auc_score(y_true, probabilities)),
        "brier_score": float(brier_score_loss(y_true, probabilities)),
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "true_negatives": int(tn),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_positives": int(tp),
    }


def threshold_row(y_true, probabilities, threshold):
    predictions = (probabilities >= threshold).astype("int8")
    tn, fp, fn, tp = confusion_matrix(y_true, predictions, labels=[0, 1]).ravel()
    return {
        "threshold": float(threshold),
        "validation_precision": float(precision_score(y_true, predictions, pos_label=1, zero_division=0)),
        "validation_recall": float(recall_score(y_true, predictions, pos_label=1, zero_division=0)),
        "validation_f1": float(f1_score(y_true, predictions, pos_label=1, zero_division=0)),
        "validation_false_positives": int(fp),
        "validation_false_negatives": int(fn),
    }


def verify_winning_artifact(model):
    if type(model).__name__ != "CalibratedClassifierCV":
        raise ValueError("Winning artifact is not a CalibratedClassifierCV.")
    if not hasattr(model, "calibrated_classifiers_") or not model.calibrated_classifiers_:
        raise ValueError("Winning artifact has no fitted calibration components.")
    if not np.array_equal(np.asarray(model.classes_), np.asarray([0, 1])):
        raise ValueError("Winning artifact does not expose fraud classes [0, 1].")
    component = model.calibrated_classifiers_[0]
    pipeline = component.estimator
    if not hasattr(pipeline, "named_steps"):
        raise ValueError("Winning artifact does not contain a complete pipeline.")
    preprocessor = pipeline.named_steps.get("preprocessor")
    classifier = pipeline.named_steps.get("classifier")
    if preprocessor is None or classifier is None:
        raise ValueError("Winning pipeline is missing preprocessor or classifier.")
    transformers = preprocessor.transformers
    if len(transformers) != 1 or transformers[0][0] != "text":
        raise ValueError(f"Winning pipeline is not text-only: {transformers}")
    tfidf = transformers[0][1]
    if not isinstance(tfidf, TfidfVectorizer):
        raise ValueError("Winning text transformer is not TF-IDF.")
    if tfidf.analyzer != "word" or tfidf.ngram_range != (1, 2):
        raise ValueError("Winning TF-IDF configuration does not match Phase 2.")
    if not isinstance(classifier, LinearSVC):
        raise ValueError("Winning classifier is not LinearSVC.")


def main():
    if not WINNING_SOURCE.is_file():
        raise FileNotFoundError(WINNING_SOURCE)
    model = joblib.load(WINNING_SOURCE)
    verify_winning_artifact(model)

    phase2 = json.loads(PHASE2_RESULTS.read_text(encoding="utf-8"))
    calibration = phase2["calibration_results"]["sigmoid"]
    if abs(calibration["precision_threshold"] - PRECISION_THRESHOLD) > 1e-12:
        raise ValueError("Precision threshold differs from Phase 2 provenance.")
    if abs(calibration["balanced_threshold"] - BALANCED_THRESHOLD) > 1e-12:
        raise ValueError("Balanced threshold differs from Phase 2 provenance.")
    if abs(calibration["high_recall_threshold"] - HIGH_RECALL_THRESHOLD) > 1e-12:
        raise ValueError("High-recall threshold differs from Phase 2 provenance.")

    # Validation-only reproduction happens before the frozen model copy or test evaluation.
    validation_frame = pd.read_csv(
        PROCESSED_PATH,
        usecols=["row_id", "combined_text", "fraudulent", "split"],
        low_memory=False,
    )
    validation_frame = validation_frame[validation_frame["split"].eq("validation")].copy()
    y_validation = validation_frame["fraudulent"].map({"f": 0, "t": 1}).astype("int8")
    validation_probabilities = model.predict_proba(
        validation_frame[["combined_text"]]
    )[:, 1]
    if not np.isfinite(validation_probabilities).all():
        raise ValueError("Winning model produced non-finite validation probabilities.")
    if np.any((validation_probabilities < 0) | (validation_probabilities > 1)):
        raise ValueError("Winning model produced probabilities outside [0,1].")

    validation_reproduction = {
        "precision": threshold_row(y_validation, validation_probabilities, PRECISION_THRESHOLD),
        "balanced": threshold_row(y_validation, validation_probabilities, BALANCED_THRESHOLD),
        "high_recall": threshold_row(y_validation, validation_probabilities, HIGH_RECALL_THRESHOLD),
        "pr_auc": float(average_precision_score(y_validation, validation_probabilities)),
        "roc_auc": float(roc_auc_score(y_validation, validation_probabilities)),
        "brier_score": float(brier_score_loss(y_validation, validation_probabilities)),
    }

    precision_validation = validation_reproduction["precision"]
    if abs(precision_validation["validation_precision"] - 0.963302752293578) > 0.005:
        raise ValueError("Saved artifact does not reproduce Phase 2 precision.")
    if abs(precision_validation["validation_recall"] - 0.813953488372093) > 0.005:
        raise ValueError("Saved artifact does not reproduce Phase 2 recall.")

    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(WINNING_SOURCE, FINAL_MODEL)
    checksum = sha256(FINAL_MODEL)

    threshold_config = {
        "model_identifier": "text_only_linear_svm_sigmoid_calibrated",
        "model_checksum_sha256": checksum,
        "threshold_selection_data": "validation",
        "test_used_for_threshold_selection": False,
        "minimum_recall_constraint": 0.80,
        "high_recall_target": 0.90,
        "modes": {
            "precision_focused": {
                "mode_name": "Precision focused",
                "threshold": PRECISION_THRESHOLD,
                "selection_methodology": "Maximize validation fraud precision subject to validation fraud recall >= 0.80.",
                **{
                    "validation_precision": precision_validation["validation_precision"],
                    "validation_recall": precision_validation["validation_recall"],
                    "validation_f1": precision_validation["validation_f1"],
                    "validation_false_positives": precision_validation["validation_false_positives"],
                    "validation_false_negatives": precision_validation["validation_false_negatives"],
                },
            },
            "balanced": {
                "mode_name": "Balanced",
                "threshold": BALANCED_THRESHOLD,
                "selection_methodology": "Maximize validation fraud F1-score.",
                **{
                    key.replace("validation_", "validation_"): value
                    for key, value in validation_reproduction["balanced"].items()
                    if key != "threshold"
                },
            },
            "high_recall": {
                "mode_name": "High recall",
                "threshold": HIGH_RECALL_THRESHOLD,
                "selection_methodology": "Highest validation threshold achieving validation fraud recall >= 0.90.",
                **{
                    key.replace("validation_", "validation_"): value
                    for key, value in validation_reproduction["high_recall"].items()
                    if key != "threshold"
                },
            },
        },
    }
    (FINAL_DIR / "threshold_config.json").write_text(
        json.dumps(threshold_config, indent=2) + "\n",
        encoding="utf-8",
    )

    metadata = {
        "model_name": "Text-only TF-IDF Linear SVM with sigmoid calibration",
        "model_type": "sklearn.calibration.CalibratedClassifierCV",
        "base_estimator": "sklearn.svm.LinearSVC",
        "calibration": "sigmoid",
        "calibration_cv": "3-fold StratifiedGroupKFold on training partition",
        "text_feature": "combined_text",
        "tfidf": {
            "analyzer": "word",
            "ngram_range": [1, 2],
            "max_features": 10000,
            "min_df": 2,
            "sublinear_tf": True,
        },
        "training_rows": 12351,
        "validation_rows": 2647,
        "test_rows_reserved": 2647,
        "random_seed": 42,
        "split_method": "Phase 1 70/15/15 duplicate-group split",
        "preprocessing_version": "src/preprocessing.py",
        "winner_source": str(WINNING_SOURCE.relative_to(PROJECT_DIR)),
        "checksum_sha256": checksum,
        "dependency_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__,
            "scipy": scipy.__version__,
            "xgboost": xgboost.__version__,
        },
        "test_evaluated": False,
    }
    (FINAL_DIR / "model_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )

    # Frozen model and thresholds now exist. This is the only test partition load/evaluation.
    test_frame = pd.read_csv(
        PROCESSED_PATH,
        usecols=["row_id", "combined_text", "fraudulent", "split", "duplicate_normalized_text", "duplicate_group"],
        low_memory=False,
    )
    test_frame = test_frame[test_frame["split"].eq("test")].copy()
    y_test = test_frame["fraudulent"].map({"f": 0, "t": 1}).astype("int8")
    test_probabilities = model.predict_proba(
        test_frame[["combined_text"]]
    )[:, 1]
    if not np.isfinite(test_probabilities).all():
        raise ValueError("Winning model produced non-finite test probabilities.")

    test_metrics = {
        "precision_focused": metrics(y_test, test_probabilities, PRECISION_THRESHOLD),
        "balanced": metrics(y_test, test_probabilities, BALANCED_THRESHOLD),
        "high_recall": metrics(y_test, test_probabilities, HIGH_RECALL_THRESHOLD),
    }
    metadata["test_evaluated"] = True
    (FINAL_DIR / "model_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )

    predictions = pd.DataFrame({
        "row_id": test_frame["row_id"].to_numpy(),
        "duplicate_group": test_frame["duplicate_group"].to_numpy(),
        "true_label": y_test.to_numpy(),
        "predicted_probability": test_probabilities,
        "precision_focused_label": (test_probabilities >= PRECISION_THRESHOLD).astype("int8"),
        "balanced_label": (test_probabilities >= BALANCED_THRESHOLD).astype("int8"),
        "high_recall_label": (test_probabilities >= HIGH_RECALL_THRESHOLD).astype("int8"),
    })
    predictions["precision_focused_error"] = predictions.apply(
        lambda row: "true_positive" if row.true_label == 1 and row.precision_focused_label == 1
        else "true_negative" if row.true_label == 0 and row.precision_focused_label == 0
        else "false_positive" if row.true_label == 0 else "false_negative",
        axis=1,
    )
    predictions["balanced_error"] = predictions.apply(
        lambda row: "true_positive" if row.true_label == 1 and row.balanced_label == 1
        else "true_negative" if row.true_label == 0 and row.balanced_label == 0
        else "false_positive" if row.true_label == 0 else "false_negative",
        axis=1,
    )
    predictions.to_csv(REPORT_DIR / "final_test_predictions.csv", index=False)

    raw = pd.read_csv(RAW_PATH, low_memory=False).loc[
        ~pd.read_csv(RAW_PATH, low_memory=False).duplicated()
    ].reset_index(drop=True)
    raw_subset = raw[[column for column in [
        "title", "company_profile", "description", "requirements", "benefits",
        "location", "employment_type", "required_experience", "industry",
        "salary_range", "telecommuting",
    ] if column in raw.columns]].copy()
    raw_subset["row_id"] = [f"row_{index + 1:05d}" for index in range(len(raw_subset))]
    error_frame = predictions.merge(raw_subset, on="row_id", how="left")

    false_positives = error_frame[error_frame["precision_focused_error"] == "false_positive"].copy()
    false_negatives = error_frame[error_frame["precision_focused_error"] == "false_negative"].copy()

    def pattern_summary(frame):
        if frame.empty:
            return {
                "count": 0,
                "missing_company_profile": 0,
                "remote_work": 0,
                "no_experience": 0,
                "fee_or_payment_language": 0,
                "short_description": 0,
            }
        text = (
            frame["company_profile"].fillna("").astype(str)
            + " "
            + frame["description"].fillna("").astype(str)
            + " "
            + frame["requirements"].fillna("").astype(str)
        ).str.lower()
        description = frame["description"].fillna("").astype(str)
        return {
            "count": int(len(frame)),
            "missing_company_profile": int(frame["company_profile"].isna().sum() if "company_profile" in frame else 0),
            "remote_work": int(text.str.contains(r"remote|work from home|work-at-home", regex=True).sum()),
            "no_experience": int(text.str.contains(r"no experience|entry level", regex=True).sum()),
            "fee_or_payment_language": int(text.str.contains(r"fee|deposit|crypto|bitcoin|application fee|pay", regex=True).sum()),
            "short_description": int((description.str.len() < 250).sum()),
        }

    error_analysis = {
        "precision_focused_false_positives": pattern_summary(false_positives),
        "precision_focused_false_negatives": pattern_summary(false_negatives),
    }

    final_results = {
        "phase": 3,
        "model_identifier": "text_only_linear_svm_sigmoid_calibrated",
        "artifact_source": str(WINNING_SOURCE.relative_to(PROJECT_DIR)),
        "frozen_model": str(FINAL_MODEL.relative_to(PROJECT_DIR)),
        "model_checksum_sha256": checksum,
        "validation_reproduction": validation_reproduction,
        "test_metrics": test_metrics,
        "error_analysis": error_analysis,
        "test_rows": int(len(y_test)),
        "test_evaluation": "performed exactly once after freeze",
        "threshold_selection": "validation only",
        "dependency_versions": metadata["dependency_versions"],
    }
    (REPORT_DIR / "final_test_metrics.json").write_text(
        json.dumps(final_results, indent=2) + "\n",
        encoding="utf-8",
    )

    write_report(final_results)
    print(json.dumps({
        "frozen_model": str(FINAL_MODEL.relative_to(PROJECT_DIR)),
        "test_rows": int(len(y_test)),
        "test_metrics": test_metrics,
        "error_analysis": error_analysis,
    }, indent=2))


def write_report(results):
    report = [
        "# Phase 3 — Final Test Evaluation",
        "",
        "## Freeze and verification",
        "- The Phase 2 winner was verified as a sigmoid-calibrated text-only TF-IDF Linear SVM.",
        "- The model classes are `[0, 1]` and calibration components are fitted.",
        "- Validation metrics were reproduced before test evaluation.",
        "- The test partition was evaluated exactly once after the frozen model and thresholds were written.",
        "",
        "## Threshold provenance",
        "- Precision-focused threshold: 0.558",
        "- Balanced threshold: 0.500",
        "- High-recall threshold: 0.157",
        "- All thresholds were selected from validation data only.",
        "",
        "## Validation reproduction",
        f"- Precision-focused: precision {results['validation_reproduction']['precision']['validation_precision']:.4%}; recall {results['validation_reproduction']['precision']['validation_recall']:.4%}; F1 {results['validation_reproduction']['precision']['validation_f1']:.4%}",
        f"- PR-AUC: {results['validation_reproduction']['pr_auc']:.4%}",
        f"- ROC-AUC: {results['validation_reproduction']['roc_auc']:.4%}",
        f"- Brier score: {results['validation_reproduction']['brier_score']:.6f}",
        "",
        "## Final test metrics",
    ]
    for mode, values in results["test_metrics"].items():
        report.extend([
            f"### {mode}",
            f"- Accuracy: {values['accuracy']:.4%}",
            f"- Fraud precision: {values['fraud_precision']:.4%}",
            f"- Fraud recall: {values['fraud_recall']:.4%}",
            f"- Fraud F1: {values['fraud_f1_score']:.4%}",
            f"- PR-AUC: {values['pr_auc']:.4%}",
            f"- ROC-AUC: {values['roc_auc']:.4%}",
            f"- Brier score: {values['brier_score']:.6f}",
            f"- Confusion matrix: {values['confusion_matrix']}",
            f"- TP: {values['true_positives']}; TN: {values['true_negatives']}; FP: {values['false_positives']}; FN: {values['false_negatives']}",
            "",
        ])
    report.extend([
        "## Generalization",
        "The validation and test metrics above should be compared directly. Test results were not used to change thresholds or retrain the model.",
        "",
        "## Error analysis",
        f"- Precision-mode false positives: {results['error_analysis']['precision_focused_false_positives']}",
        f"- Precision-mode false negatives: {results['error_analysis']['precision_focused_false_negatives']}",
        "",
        "## Artifacts",
        f"- Frozen model: `{results['frozen_model']}`",
        "- Threshold configuration: `models/final_candidate/threshold_config.json`",
        "- Model metadata: `models/final_candidate/model_metadata.json`",
        "- Test metrics: `report/final_test_metrics.json`",
        "- Test predictions: `report/final_test_predictions.csv`",
        "",
        "## Limitations",
        "- Results describe the fixed EMSCAD corpus partition, not real-world deployment performance.",
        "- Test error patterns are descriptive and were not used to tune the model.",
        "- `app.py` and production model/threshold files were not modified.",
    ])
    (REPORT_DIR / "PHASE3_FINAL_EVALUATION.md").write_text(
        "\n".join(report) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
