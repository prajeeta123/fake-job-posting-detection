"""Reproducible model optimization with duplicate-aware splitting."""

import json
import re
import shutil
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    precision_recall_curve,
    precision_recall_fscore_support,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import (
    StratifiedGroupKFold,
    train_test_split,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import LinearSVC

from group_splitting import make_inner_group_split


PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_PATH = PROJECT_DIR / "data" / "raw" / "DataSet.csv"
PROCESSED_PATH = PROJECT_DIR / "data" / "processed" / "processed_job_postings.csv"
MODEL_DIR = PROJECT_DIR / "models"
REPORT_DIR = PROJECT_DIR / "report"

SEED = 42
NUMERIC_FEATURES = [
    "raw__description_length", "raw__requirements_length", "raw__word_count",
    "raw__character_count", "raw__url_count", "raw__email_count",
    "raw__phone_count", "raw__exclamation_count", "raw__missing_company_profile",
    "raw__contains_urgent_language", "raw__contains_fee_request",
    "raw__contains_easy_money", "raw__contains_no_experience",
    "raw__contains_work_from_home", "raw__contains_cryptocurrency_payment",
    "raw__contains_whatsapp_or_telegram",
]
CATEGORICAL_FEATURES = [
    "location", "department", "salary_range", "employment_type",
    "required_experience", "required_education", "industry", "function",
    "telecommuting", "has_company_logo", "has_questions",
]


def clean_text(value: object) -> str:
    text = "" if pd.isna(value) else str(value).lower()
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\b(?:https?://|www\.)\S+", " URL ", text)
    text = re.sub(r"\b[\w.+%-]+@[\w.-]+\.[a-z]{2,}\b", " EMAIL ", text)
    return re.sub(r"\s+", " ", text).strip()


def make_preprocessor(characters=False):
    text_transformer = TfidfVectorizer(
        max_features=30000 if characters else 10000,
        ngram_range=(2, 5) if characters else (1, 2),
        min_df=3 if characters else 2,
        sublinear_tf=True,
        analyzer="char" if characters else "word",
    )
    return ColumnTransformer(
        transformers=[
            ("text", text_transformer, "combined_text"),
            ("categorical", Pipeline([
                ("imputer", SimpleImputer(strategy="constant", fill_value="__MISSING__")),
                ("onehot", OneHotEncoder(handle_unknown="ignore", dtype=np.float32)),
            ]), CATEGORICAL_FEATURES),
            ("numeric", Pipeline([
                ("imputer", SimpleImputer(strategy="constant", fill_value=0)),
                ("scaler", StandardScaler(with_mean=False)),
            ]), NUMERIC_FEATURES),
        ],
        sparse_threshold=1.0,
    )


def threshold_metrics(y_true, probabilities):
    rows = []
    thresholds = np.round(np.arange(0.05, 0.951, 0.01), 2)
    for threshold in thresholds:
        predictions = (probabilities >= threshold).astype("int8")
        precision, recall, f1, _ = precision_recall_fscore_support(
            y_true, predictions, average=None, labels=[0, 1], zero_division=0
        )
        tn, fp, fn, tp = confusion_matrix(y_true, predictions, labels=[0, 1]).ravel()
        rows.append({
            "threshold": float(threshold),
            "fraud_precision": float(precision[1]),
            "fraud_recall": float(recall[1]),
            "fraud_f1": float(f1[1]),
            "false_positives": int(fp),
            "false_negatives": int(fn),
            "specificity": float(tn / (tn + fp)),
        })
    return pd.DataFrame(rows)


def select_operating_points(table):
    eligible = table[table["fraud_recall"] >= 0.80]
    precision_row = eligible.sort_values(
        ["fraud_precision", "fraud_recall", "fraud_f1"], ascending=False
    ).iloc[0] if not eligible.empty else table.iloc[-1]
    balanced_row = table.sort_values(
        ["fraud_f1", "fraud_precision", "fraud_recall"], ascending=False
    ).iloc[0]
    high = table[table["fraud_recall"] >= 0.90]
    high_row = high.sort_values(
        ["fraud_recall", "fraud_precision"], ascending=[True, False]
    ).iloc[0] if not high.empty else table.iloc[-1]
    return precision_row, balanced_row, high_row


def load_data():
    raw = pd.read_csv(RAW_PATH, low_memory=False).drop_duplicates().copy()
    processed = pd.read_csv(
        PROCESSED_PATH,
        usecols=["combined_text", "fraudulent", "split", "duplicate_group", *NUMERIC_FEATURES],
        low_memory=False,
    )
    if len(raw) != len(processed):
        raise ValueError("Deduplicated raw and processed row counts differ.")

    labels = raw["fraudulent"].astype(str).str.strip().str.lower().to_numpy()
    if not np.array_equal(labels, processed["fraudulent"].astype(str).str.strip().str.lower().to_numpy()):
        raise ValueError("Raw and processed label alignment failed.")

    X = processed[["combined_text", "split", "duplicate_group", *NUMERIC_FEATURES]].copy()
    for column in CATEGORICAL_FEATURES:
        X[column] = raw[column].reset_index(drop=True)
    X = X[["combined_text", "split", "duplicate_group", *CATEGORICAL_FEATURES, *NUMERIC_FEATURES]]
    y = pd.Series(labels, index=X.index).map({"f": 0, "t": 1}).astype("int8")
    return X, y


def main():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    X, y = load_data()

    outer_train_mask = X["split"].isin(["train", "validation"]).to_numpy()
    outer_test_mask = X["split"].eq("test").to_numpy()
    X_train = X.loc[outer_train_mask].drop(columns=["split"]).reset_index(drop=True)
    X_test = X.loc[outer_test_mask].drop(columns=["split"]).reset_index(drop=True)
    y_train = y.loc[outer_train_mask].reset_index(drop=True)
    y_test = y.loc[outer_test_mask].reset_index(drop=True)

    inner_frame = pd.DataFrame({
        "duplicate_group": X_train["duplicate_group"],
        "fraudulent": y_train,
    })
    inner_split = make_inner_group_split(
        inner_frame,
        group_column="duplicate_group",
        label_column="fraudulent",
        seed=SEED,
        validation_fraction=0.20,
    )
    fit_mask = inner_split.eq("fit").to_numpy()
    validation_mask = inner_split.eq("validation").to_numpy()
    X_fit = X_train.loc[fit_mask].reset_index(drop=True)
    X_validation = X_train.loc[validation_mask].reset_index(drop=True)
    y_fit = y_train.loc[fit_mask].reset_index(drop=True)
    y_validation = y_train.loc[validation_mask].reset_index(drop=True)

    candidates = {
        "logistic_balanced_c1": Pipeline([
            ("preprocessor", make_preprocessor(False)),
            ("classifier", LogisticRegression(
                C=1.0, class_weight="balanced", max_iter=2000, solver="liblinear", random_state=SEED
            )),
        ]),
        "linear_svm_balanced_c0.5": Pipeline([
            ("preprocessor", make_preprocessor(False)),
            ("classifier", LinearSVC(
                C=0.5, class_weight="balanced", max_iter=50000, tol=1e-3, random_state=SEED
            )),
        ]),
        "linear_svm_balanced_c1": Pipeline([
            ("preprocessor", make_preprocessor(False)),
            ("classifier", LinearSVC(
                C=1.0, class_weight="balanced", max_iter=50000, tol=1e-3, random_state=SEED
            )),
        ]),
        "linear_svm_balanced_c2": Pipeline([
            ("preprocessor", make_preprocessor(False)),
            ("classifier", LinearSVC(
                C=2.0, class_weight="balanced", max_iter=50000, tol=1e-3, random_state=SEED
            )),
        ]),
    }

    comparison = []
    validation_probabilities = {}
    for name, pipeline in candidates.items():
        pipeline.fit(X_fit, y_fit)
        calibrated = CalibratedClassifierCV(estimator=pipeline, method="sigmoid", cv=3)
        calibrated.fit(X_fit, y_fit)
        probabilities = calibrated.predict_proba(X_validation)[:, 1]
        validation_probabilities[name] = probabilities
        pr_auc = average_precision_score(y_validation, probabilities)
        roc_auc = roc_auc_score(y_validation, probabilities)
        table = threshold_metrics(y_validation, probabilities)
        precision_row, balanced_row, high_row = select_operating_points(table)
        comparison.append({
            "model": name,
            "validation_pr_auc": pr_auc,
            "validation_roc_auc": roc_auc,
            "validation_brier": brier_score_loss(y_validation, probabilities),
            "precision_threshold": precision_row["threshold"],
            "precision": precision_row["fraud_precision"],
            "recall_at_precision": precision_row["fraud_recall"],
            "balanced_threshold": balanced_row["threshold"],
            "balanced_f1": balanced_row["fraud_f1"],
            "high_recall_threshold": high_row["threshold"],
            "high_recall": high_row["fraud_recall"],
        })
        print(name, "PR-AUC", round(pr_auc, 5), "precision point",
              round(precision_row["fraud_precision"], 5),
              "recall", round(precision_row["fraud_recall"], 5))

    comparison_df = pd.DataFrame(comparison)
    viable = comparison_df[
        comparison_df["recall_at_precision"].fillna(0) >= 0.80
    ]
    ranking = viable if not viable.empty else comparison_df
    comparison_df = ranking.sort_values(
        ["precision", "recall_at_precision", "validation_pr_auc"],
        ascending=[False, False, False],
    ).copy()
    comparison_df.to_csv(REPORT_DIR / "optimized_model_comparison.csv", index=False)
    selected_name = comparison_df.iloc[0]["model"]
    selected_pipeline = candidates[selected_name]

    calibrated = CalibratedClassifierCV(estimator=selected_pipeline, method="sigmoid", cv=3)
    calibrated.fit(X_train, y_train)

    selected_validation_probabilities = validation_probabilities[selected_name]
    threshold_table = threshold_metrics(y_validation, selected_validation_probabilities)
    threshold_table.to_csv(REPORT_DIR / "optimized_threshold_table.csv", index=False)
    precision_row, balanced_row, high_row = select_operating_points(threshold_table)

    threshold_config = {
        "selected_threshold": float(balanced_row["threshold"]),
        "balanced_threshold": float(balanced_row["threshold"]),
        "precision_focused_threshold": float(precision_row["threshold"]),
        "high_recall_threshold": float(high_row["threshold"]),
        "selection_metric": "precision_at_minimum_recall_then_validation_pr_auc",
        "minimum_recall_constraint": 0.80,
        "high_recall_target": 0.90,
        "high_recall_target_met": bool(high_row["fraud_recall"] >= 0.90),
        "validation_precision": float(precision_row["fraud_precision"]),
        "validation_recall": float(precision_row["fraud_recall"]),
        "validation_f1_score": float(precision_row["fraud_f1"]),
        "balanced_validation_precision": float(balanced_row["fraud_precision"]),
        "balanced_validation_recall": float(balanced_row["fraud_recall"]),
        "balanced_validation_f1": float(balanced_row["fraud_f1"]),
        "high_recall": float(high_row["fraud_recall"]),
        "high_recall_precision": float(high_row["fraud_precision"]),
        "validation_rows": int(len(y_validation)),
        "outer_training_rows": int(len(y_train)),
        "final_test_rows_used": int(len(y_test)),
        "final_test_status": "used only after model and threshold selection",
        "split_method": "Precomputed 70/15/15 stratified group split; inner fit/validation split is group-aware",
        "duplicate_group": "normalized combined_text",
        "probability_model": f"sigmoid-calibrated {selected_name}",
    }
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    (MODEL_DIR / "fake_job_detector.joblib").with_suffix(".pre-optimization-backup.joblib")
    shutil.copy2(MODEL_DIR / "fake_job_detector.joblib",
                 MODEL_DIR / "fake_job_detector.pre-optimization-backup.joblib")
    shutil.copy2(MODEL_DIR / "model_threshold.json",
                 MODEL_DIR / "model_threshold.pre-optimization-backup.json")

    joblib.dump(calibrated, MODEL_DIR / "fake_job_detector.joblib")
    (MODEL_DIR / "model_threshold.json").write_text(
        json.dumps(threshold_config, indent=2) + "\n", encoding="utf-8"
    )
    joblib.dump(calibrated, MODEL_DIR / "optimized_candidate.joblib")

    # Final test evaluation, exactly once, after model and thresholds are frozen.
    old_model = joblib.load(MODEL_DIR / "fake_job_detector.pre-optimization-backup.joblib")
    old_probability = old_model.predict_proba(X_test)[:, 1]
    old_prediction = (old_probability >= 0.40).astype("int8")

    new_probability = calibrated.predict_proba(X_test)[:, 1]
    test_metrics = {}
    for mode, threshold in [
        ("precision", precision_row["threshold"]),
        ("balanced", balanced_row["threshold"]),
        ("high_recall", high_row["threshold"]),
    ]:
        prediction = (new_probability >= threshold).astype("int8")
        precision, recall, f1, _ = precision_recall_fscore_support(
            y_test, prediction, average=None, labels=[0, 1], zero_division=0
        )
        tn, fp, fn, tp = confusion_matrix(y_test, prediction, labels=[0, 1]).ravel()
        test_metrics[mode] = {
            "threshold": float(threshold),
            "accuracy": float(accuracy_score(y_test, prediction)),
            "fraud_precision": float(precision[1]),
            "fraud_recall": float(recall[1]),
            "fraud_f1_score": float(f1[1]),
            "roc_auc": float(roc_auc_score(y_test, new_probability)),
            "pr_auc": float(average_precision_score(y_test, new_probability)),
            "balanced_accuracy": float(balanced_accuracy_score(y_test, prediction)),
            "specificity": float(tn / (tn + fp)),
            "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
            "false_positives": int(fp),
            "false_negatives": int(fn),
        }

    old_precision, old_recall, old_f1, _ = precision_recall_fscore_support(
        y_test, old_prediction, average=None, labels=[0, 1], zero_division=0
    )
    old_tn, old_fp, old_fn, old_tp = confusion_matrix(
        y_test, old_prediction, labels=[0, 1]
    ).ravel()
    old_metrics = {
        "threshold": 0.40,
        "accuracy": float(accuracy_score(y_test, old_prediction)),
        "fraud_precision": float(old_precision[1]),
        "fraud_recall": float(old_recall[1]),
        "fraud_f1_score": float(old_f1[1]),
        "roc_auc": float(roc_auc_score(y_test, old_probability)),
        "pr_auc": float(average_precision_score(y_test, old_probability)),
        "confusion_matrix": [[int(old_tn), int(old_fp)], [int(old_fn), int(old_tp)]],
    }

    metadata = {
        "selected_model": selected_name,
        "calibration": "sigmoid",
        "calibration_cv": 3,
        "outer_training_rows": int(len(y_train)),
        "validation_rows": int(len(y_validation)),
        "final_test_rows": int(len(y_test)),
        "final_test_status": "evaluated exactly once after frozen selection",
        "duplicate_group_split": "normalized combined_text",
        "positive_label": 1,
        "label_mapping": {"f": 0, "t": 1},
        "categorical_features": CATEGORICAL_FEATURES,
        "numeric_features": NUMERIC_FEATURES,
        "text_feature": "combined_text",
    }
    (MODEL_DIR / "fake_job_detector_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    (REPORT_DIR / "final_test_metrics.json").write_text(
        json.dumps({"old_model": old_metrics, "optimized_model": test_metrics}, indent=2),
        encoding="utf-8",
    )

    precision_curve, recall_curve, _ = precision_recall_curve(y_test, new_probability)
    fpr, tpr, _ = roc_curve(y_test, new_probability)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    axes[0].plot(recall_curve, precision_curve)
    axes[0].set(title="Precision-recall curve", xlabel="Recall", ylabel="Precision")
    axes[1].plot(fpr, tpr)
    axes[1].plot([0, 1], [0, 1], "k--", alpha=0.5)
    axes[1].set(title="ROC curve", xlabel="False positive rate", ylabel="True positive rate")
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "optimized_curves.png", dpi=160)
    plt.close(fig)

    prob_true, prob_pred = calibration_curve(y_test, new_probability, n_bins=10, strategy="quantile")
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.plot([0, 1], [0, 1], "k--", label="Perfect calibration")
    ax.plot(prob_pred, prob_true, marker="o", label="Optimized model")
    ax.set(title="Calibration plot", xlabel="Mean predicted probability", ylabel="Observed fraction")
    ax.legend()
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "optimized_calibration.png", dpi=160)
    plt.close(fig)

    print("Selected:", selected_name)
    print(json.dumps(test_metrics, indent=2))


if __name__ == "__main__":
    main()
