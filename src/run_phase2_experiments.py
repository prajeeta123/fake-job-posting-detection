"""Run Phase 2 model experiments on fixed train/validation partitions."""

import json
import platform
import re
import shutil
import sys
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import sklearn
import xgboost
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
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.naive_bayes import ComplementNB, MultinomialNB
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.svm import LinearSVC
from xgboost import XGBClassifier


PROJECT_DIR = Path(__file__).resolve().parents[1]
EXPERIMENT_DIR = PROJECT_DIR / "experiments" / "phase2"
PROCESSED_PATH = PROJECT_DIR / "data" / "processed" / "processed_job_postings.csv"
RAW_PATH = PROJECT_DIR / "data" / "raw" / "DataSet.csv"
SEED = 42

CATEGORICAL_FEATURES = [
    "location", "department", "salary_range", "employment_type",
    "required_experience", "required_education", "industry", "function",
    "telecommuting", "has_company_logo", "has_questions",
]
INDICATOR_FEATURES = [
    "raw__description_length", "raw__requirements_length", "raw__word_count",
    "raw__character_count", "raw__url_count", "raw__email_count",
    "raw__phone_count", "raw__exclamation_count", "raw__missing_company_profile",
    "raw__contains_urgent_language", "raw__contains_fee_request",
    "raw__contains_easy_money", "raw__contains_no_experience",
    "raw__contains_work_from_home", "raw__contains_cryptocurrency_payment",
    "raw__contains_whatsapp_or_telegram",
]


def make_preprocessor(text_mode="word", numeric_features=None, categorical_features=None):
    if text_mode == "char":
        text = TfidfVectorizer(
            analyzer="char",
            ngram_range=(3, 5),
            max_features=30000,
            min_df=3,
            sublinear_tf=True,
        )
    else:
        text = TfidfVectorizer(
            analyzer="word",
            ngram_range=(1, 2),
            max_features=10000,
            min_df=2,
            sublinear_tf=True,
        )
    transformers = [("text", text, "combined_text")]
    if categorical_features:
        transformers.append(("categorical", Pipeline([
            ("imputer", SimpleImputer(strategy="constant", fill_value="__MISSING__")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", dtype=np.float32)),
        ]), categorical_features))
    if numeric_features:
        transformers.append(("numeric", Pipeline([
            ("imputer", SimpleImputer(strategy="constant", fill_value=0)),
            ("scaler", StandardScaler(with_mean=False)),
        ]), numeric_features))
    return ColumnTransformer(transformers=transformers, sparse_threshold=1.0)


def candidate_metrics(y_true, probabilities, threshold):
    predictions = (probabilities >= threshold).astype("int8")
    tn, fp, fn, tp = confusion_matrix(y_true, predictions, labels=[0, 1]).ravel()
    return {
        "accuracy": float(accuracy_score(y_true, predictions)),
        "fraud_precision": float(precision_score(y_true, predictions, pos_label=1, zero_division=0)),
        "fraud_recall": float(recall_score(y_true, predictions, pos_label=1, zero_division=0)),
        "fraud_f1": float(f1_score(y_true, predictions, pos_label=1, zero_division=0)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, predictions)),
        "specificity": float(tn / (tn + fp)) if tn + fp else 0.0,
        "roc_auc": float(roc_auc_score(y_true, probabilities)),
        "pr_auc": float(average_precision_score(y_true, probabilities)),
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "false_positives": int(fp),
        "false_negatives": int(fn),
    }


def fine_threshold_metrics(y_true, probabilities):
    thresholds = np.unique(np.concatenate([
        np.linspace(0.01, 0.99, 981),
        np.quantile(probabilities, np.linspace(0.01, 0.99, 99)),
    ]))
    rows = []
    for threshold in thresholds:
        predictions = (probabilities >= threshold).astype("int8")
        tn, fp, fn, tp = confusion_matrix(y_true, predictions, labels=[0, 1]).ravel()
        rows.append({
            "threshold": float(threshold),
            "fraud_precision": float(precision_score(y_true, predictions, pos_label=1, zero_division=0)),
            "fraud_recall": float(recall_score(y_true, predictions, pos_label=1, zero_division=0)),
            "fraud_f1": float(f1_score(y_true, predictions, pos_label=1, zero_division=0)),
            "false_positives": int(fp),
            "false_negatives": int(fn),
            "specificity": float(tn / (tn + fp)) if tn + fp else 0.0,
        })
    return pd.DataFrame(rows)


def operating_points(table):
    eligible = table[table["fraud_recall"] >= 0.80]
    if eligible.empty:
        precision_row = None
    else:
        precision_row = eligible.sort_values(
            ["fraud_precision", "fraud_recall", "fraud_f1", "threshold"],
            ascending=[False, False, False, False],
        ).iloc[0]
    balanced_row = table.sort_values(
        ["fraud_f1", "fraud_precision", "threshold"],
        ascending=[False, False, False],
    ).iloc[0]
    high = table[table["fraud_recall"] >= 0.90]
    high_row = high.sort_values(
        ["threshold", "fraud_precision", "fraud_recall"],
        ascending=[False, False, False],
    ).iloc[0] if not high.empty else None
    return precision_row, balanced_row, high_row


def probability_score(model, frame):
    if hasattr(model, "predict_proba"):
        return model.predict_proba(frame)[:, 1]
    return model.decision_function(frame)


def fit_and_score(name, pipeline, X_train, y_train, X_validation, y_validation, hyperparameters):
    file_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("_")
    classifier = pipeline.named_steps.get("classifier")
    if isinstance(classifier, LinearSVC):
        group_values = X_train["duplicate_group"] if "duplicate_group" in X_train.columns else None
        if group_values is not None:
            group_cv = list(
                StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=SEED).split(
                    X_train,
                    y_train,
                    groups=group_values,
                )
            )
            pipeline = CalibratedClassifierCV(
                estimator=pipeline,
                method="sigmoid",
                cv=group_cv,
            )
    pipeline.fit(X_train, y_train)
    print(f"completed candidate: {name}", flush=True)
    train_probabilities = probability_score(pipeline, X_train)
    validation_probabilities = probability_score(pipeline, X_validation)
    threshold_table = fine_threshold_metrics(y_validation, validation_probabilities)
    precision_row, balanced_row, high_row = operating_points(threshold_table)
    threshold_table.to_csv(EXPERIMENT_DIR / f"{file_name}_thresholds.csv", index=False)

    if precision_row is not None:
        precision_threshold = float(precision_row["threshold"])
        precision_metrics = candidate_metrics(y_validation, validation_probabilities, precision_threshold)
    else:
        precision_threshold = None
        precision_metrics = None
    balanced_threshold = float(balanced_row["threshold"])
    balanced_metrics = candidate_metrics(y_validation, validation_probabilities, balanced_threshold)
    high_metrics = None
    high_threshold = None
    if high_row is not None:
        high_threshold = float(high_row["threshold"])
        high_metrics = candidate_metrics(y_validation, validation_probabilities, high_threshold)

    train_metrics = candidate_metrics(y_train, train_probabilities, balanced_threshold)
    result = {
        "model_name": name,
        "hyperparameters": hyperparameters,
        "validation_pr_auc": float(average_precision_score(y_validation, validation_probabilities)),
        "validation_roc_auc": float(roc_auc_score(y_validation, validation_probabilities)),
        "brier_score": (
            float(brier_score_loss(y_validation, validation_probabilities))
            if hasattr(pipeline, "predict_proba")
            else None
        ),
        "precision_threshold": precision_threshold,
        "precision_metrics": precision_metrics,
        "balanced_threshold": balanced_threshold,
        "balanced_metrics": balanced_metrics,
        "high_recall_threshold": high_threshold,
        "high_recall_metrics": high_metrics,
        "validation_rows": int(len(y_validation)),
        "training_rows": int(len(y_train)),
        "training_metrics_at_balanced_threshold": train_metrics,
    }
    joblib.dump(pipeline, EXPERIMENT_DIR / f"{file_name}.joblib")

    return result, validation_probabilities, threshold_table


def main():
    EXPERIMENT_DIR.mkdir(parents=True, exist_ok=True)

    data = pd.read_csv(PROCESSED_PATH, low_memory=False)
    train_data = data[data["split"].eq("train")].copy()
    validation_data = data[data["split"].eq("validation")].copy()
    reserved_split = pd.read_csv(
        PROJECT_DIR / "data" / "processed" / "group_split.csv",
        usecols=["split"],
        low_memory=False,
    )
    y_train = train_data["fraudulent"].map({"f": 0, "t": 1}).astype("int8")
    y_validation = validation_data["fraudulent"].map({"f": 0, "t": 1}).astype("int8")

    available_metadata = [column for column in CATEGORICAL_FEATURES if column in data.columns]
    available_numeric = [column for column in INDICATOR_FEATURES if column in train_data.columns]

    X_train = train_data[["combined_text", "duplicate_group", *available_metadata, *available_numeric]]
    X_validation = validation_data[["combined_text", "duplicate_group", *available_metadata, *available_numeric]]
    groups = train_data["duplicate_group"].reset_index(drop=True)

    results = []
    probabilities = {}

    baseline = Pipeline([
        ("preprocessor", make_preprocessor("word", available_numeric, available_metadata)),
        ("classifier", LinearSVC(C=1.0, class_weight="balanced", max_iter=50000, tol=1e-3, random_state=SEED)),
    ])
    result, probs, table = fit_and_score(
        "baseline_linear_svm_hybrid",
        baseline,
        X_train.reset_index(drop=True),
        y_train.reset_index(drop=True),
        X_validation.reset_index(drop=True),
        y_validation.reset_index(drop=True),
        {"C": 1.0, "class_weight": "balanced", "tfidf": "word 1-2", "features": "hybrid"},
    )
    results.append(result)
    probabilities["baseline_linear_svm_hybrid"] = probs

    text_numeric = X_train[["combined_text"]]
    validation_text_numeric = X_validation[["combined_text"]]
    text_only = Pipeline([
        ("preprocessor", make_preprocessor("word")),
        ("classifier", LinearSVC(C=1.0, class_weight="balanced", max_iter=50000, tol=1e-3, random_state=SEED)),
    ])
    result, probs, table = fit_and_score(
        "text_only_linear_svm",
        text_only,
        text_numeric.reset_index(drop=True),
        y_train.reset_index(drop=True),
        validation_text_numeric.reset_index(drop=True),
        y_validation.reset_index(drop=True),
        {"C": 1.0, "class_weight": "balanced", "tfidf": "word 1-2", "features": "text only"},
    )
    results.append(result)
    probabilities["text_only_linear_svm"] = probs

    text_no_indicators = [column for column in available_metadata]
    X_train_no_indicators = train_data[["combined_text", *text_no_indicators]]
    X_validation_no_indicators = validation_data[["combined_text", *text_no_indicators]]
    no_indicators = Pipeline([
        ("preprocessor", make_preprocessor("word", None, text_no_indicators)),
        ("classifier", LinearSVC(C=1.0, class_weight="balanced", max_iter=50000, tol=1e-3, random_state=SEED)),
    ])
    result, probs, table = fit_and_score(
        "hybrid_linear_svm_no_engineered",
        no_indicators,
        X_train_no_indicators.reset_index(drop=True),
        y_train.reset_index(drop=True),
        X_validation_no_indicators.reset_index(drop=True),
        y_validation.reset_index(drop=True),
        {"C": 1.0, "class_weight": "balanced", "tfidf": "word 1-2", "features": "text + metadata, no engineered indicators"},
    )
    results.append(result)
    probabilities["hybrid_linear_svm_no_engineered"] = probs

    svm_configs = [
        (0.5, "balanced"),
        (1.0, "balanced"),
        (2.0, "balanced"),
        (1.0, {0: 1, 1: 3}),
        (1.0, {0: 1, 1: 5}),
    ]
    best_svm = None
    best_svm_key = (-1, None)
    for c_value, class_weight in svm_configs:
        name = f"linear_svm_c{c_value}_cw{str(class_weight).replace(' ', '')}"
        pipeline = Pipeline([
            ("preprocessor", make_preprocessor("word", available_numeric, available_metadata)),
            ("classifier", LinearSVC(C=c_value, class_weight=class_weight, max_iter=50000, tol=1e-3, random_state=SEED)),
        ])
        result, probs, table = fit_and_score(
            name,
            pipeline,
            X_train.reset_index(drop=True),
            y_train.reset_index(drop=True),
            X_validation.reset_index(drop=True),
            y_validation.reset_index(drop=True),
            {"C": c_value, "class_weight": class_weight, "tfidf": "word 1-2", "features": "hybrid"},
        )
        results.append(result)
        probabilities[name] = probs
        key = (result["validation_pr_auc"], result["balanced_metrics"]["fraud_f1"])
        if key > best_svm_key:
            best_svm_key = key
            best_svm = (name, pipeline)

    lr_configs = [
        (0.5, "balanced"),
        (1.0, "balanced"),
        (2.0, "balanced"),
        (1.0, {0: 1, 1: 3}),
    ]
    for c_value, class_weight in lr_configs:
        name = f"logistic_c{c_value}_cw{str(class_weight).replace(' ', '')}"
        pipeline = Pipeline([
            ("preprocessor", make_preprocessor("word", available_numeric, available_metadata)),
            ("classifier", LogisticRegression(C=c_value, class_weight=class_weight, max_iter=2000, solver="liblinear", random_state=SEED)),
        ])
        result, probs, table = fit_and_score(
            name,
            pipeline,
            X_train.reset_index(drop=True),
            y_train.reset_index(drop=True),
            X_validation.reset_index(drop=True),
            y_validation.reset_index(drop=True),
            {"C": c_value, "class_weight": class_weight, "tfidf": "word 1-2", "features": "hybrid"},
        )
        results.append(result)
        probabilities[name] = probs

    char_svm = Pipeline([
        ("preprocessor", make_preprocessor("char", available_numeric, available_metadata)),
        ("classifier", LinearSVC(C=1.0, class_weight="balanced", max_iter=50000, tol=1e-3, random_state=SEED)),
    ])
    result, probs, table = fit_and_score(
        "char_linear_svm_hybrid",
        char_svm,
        X_train.reset_index(drop=True),
        y_train.reset_index(drop=True),
        X_validation.reset_index(drop=True),
        y_validation.reset_index(drop=True),
        {"C": 1.0, "class_weight": "balanced", "tfidf": "character 3-5", "features": "hybrid"},
    )
    results.append(result)
    probabilities["char_linear_svm_hybrid"] = probs

    rf = Pipeline([
        ("preprocessor", make_preprocessor("word", available_numeric, available_metadata)),
        ("classifier", RandomForestClassifier(
            n_estimators=80,
            max_depth=12,
            min_samples_leaf=5,
            class_weight="balanced",
            n_jobs=-1,
            random_state=SEED,
        )),
    ])
    result, probs, table = fit_and_score(
        "random_forest_hybrid",
        rf,
        X_train.reset_index(drop=True),
        y_train.reset_index(drop=True),
        X_validation.reset_index(drop=True),
        y_validation.reset_index(drop=True),
        {
            "n_estimators": 80,
            "max_depth": 12,
            "min_samples_leaf": 5,
            "class_weight": "balanced",
            "tfidf": "word 1-2",
            "features": "hybrid",
        },
    )
    results.append(result)
    probabilities["random_forest_hybrid"] = probs

    scale_pos_weight = float((y_train == 0).sum() / (y_train == 1).sum())
    xgb = Pipeline([
        ("preprocessor", make_preprocessor("word", available_numeric, available_metadata)),
        ("classifier", XGBClassifier(
            objective="binary:logistic",
            eval_metric="aucpr",
            n_estimators=100,
            max_depth=5,
            learning_rate=0.08,
            subsample=0.9,
            colsample_bytree=0.9,
            min_child_weight=2,
            reg_lambda=1.0,
            scale_pos_weight=scale_pos_weight,
            tree_method="hist",
            n_jobs=-1,
            random_state=SEED,
        )),
    ])
    result, probs, table = fit_and_score(
        "xgboost_hybrid",
        xgb,
        X_train.reset_index(drop=True),
        y_train.reset_index(drop=True),
        X_validation.reset_index(drop=True),
        y_validation.reset_index(drop=True),
        {
            "n_estimators": 100,
            "max_depth": 5,
            "learning_rate": 0.08,
            "subsample": 0.9,
            "colsample_bytree": 0.9,
            "scale_pos_weight": scale_pos_weight,
            "tfidf": "word 1-2",
            "features": "hybrid",
        },
    )
    results.append(result)
    probabilities["xgboost_hybrid"] = probs

    complement_nb = Pipeline([
        ("preprocessor", make_preprocessor("word")),
        ("classifier", ComplementNB(alpha=0.5)),
    ])
    result, probs, table = fit_and_score(
        "complement_naive_bayes_hybrid",
        complement_nb,
        X_train.reset_index(drop=True),
        y_train.reset_index(drop=True),
        X_validation.reset_index(drop=True),
        y_validation.reset_index(drop=True),
        {"alpha": 0.5, "tfidf": "word 1-2", "features": "hybrid"},
    )
    results.append(result)
    probabilities["complement_naive_bayes_hybrid"] = probs

    results_df = pd.DataFrame([
        {
            "model_name": row["model_name"],
            "validation_accuracy": row["balanced_metrics"]["accuracy"],
            "fraud_precision": row["balanced_metrics"]["fraud_precision"],
            "fraud_recall": row["balanced_metrics"]["fraud_recall"],
            "fraud_f1": row["balanced_metrics"]["fraud_f1"],
            "pr_auc": row["validation_pr_auc"],
            "roc_auc": row["validation_roc_auc"],
            "brier": row["brier_score"],
            "precision_threshold": row["precision_threshold"],
            "precision_at_recall_constraint": None if row["precision_metrics"] is None else row["precision_metrics"]["fraud_precision"],
            "recall_at_precision_constraint": None if row["precision_metrics"] is None else row["precision_metrics"]["fraud_recall"],
            "balanced_threshold": row["balanced_threshold"],
            "high_recall_threshold": row["high_recall_threshold"],
            "high_recall": None if row["high_recall_metrics"] is None else row["high_recall_metrics"]["fraud_recall"],
            "false_positives": row["balanced_metrics"]["false_positives"],
            "false_negatives": row["balanced_metrics"]["false_negatives"],
        }
        for row in results
    ])
    results_df.to_csv(EXPERIMENT_DIR / "model_comparison.csv", index=False)

    eligible = results_df[
        (results_df["recall_at_precision_constraint"].notna()) &
        (results_df["recall_at_precision_constraint"] >= 0.80)
    ]
    if eligible.empty:
        winner_name = results_df.sort_values(
            ["pr_auc", "fraud_f1"], ascending=False
        ).iloc[0]["model_name"]
        winner_reason = "No model met recall >= 0.80."
    else:
        winner_name = eligible.sort_values(
            ["precision_at_recall_constraint", "pr_auc", "fraud_f1"],
            ascending=[False, False, False],
        ).iloc[0]["model_name"]
        winner_reason = "Highest validation precision among candidates satisfying recall >= 0.80."

    winner_row = next(row for row in results if row["model_name"] == winner_name)
    winner_file_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", winner_name).strip("_")
    winner_pipeline = joblib.load(EXPERIMENT_DIR / f"{winner_file_name}.joblib")

    calibration_results = {}
    group_cv = list(
        StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=SEED).split(
            X_train.reset_index(drop=True),
            y_train.reset_index(drop=True),
            groups=groups,
        )
    )
    for method in ("sigmoid", "isotonic"):
        calibrated = CalibratedClassifierCV(
            estimator=winner_pipeline,
            method=method,
            cv=group_cv,
        )
        calibrated.fit(
            X_train.reset_index(drop=True),
            y_train.reset_index(drop=True),
        )
        calibrated_probabilities = calibrated.predict_proba(
            X_validation.reset_index(drop=True)
        )[:, 1]
        calibrated_table = fine_threshold_metrics(y_validation.reset_index(drop=True), calibrated_probabilities)
        precision_row, balanced_row, high_row = operating_points(calibrated_table)
        calibration_results[method] = {
            "brier_score": float(brier_score_loss(y_validation, calibrated_probabilities)),
            "precision_threshold": None if precision_row is None else float(precision_row["threshold"]),
            "balanced_threshold": float(balanced_row["threshold"]),
            "high_recall_threshold": None if high_row is None else float(high_row["threshold"]),
            "precision_metrics": None if precision_row is None else {
                "precision": float(precision_row["fraud_precision"]),
                "recall": float(precision_row["fraud_recall"]),
                "f1": float(precision_row["fraud_f1"]),
            },
        }
        joblib.dump(
            calibrated,
            EXPERIMENT_DIR / f"{winner_file_name}_{method}_calibrated.joblib",
        )
        prob_true, prob_pred = calibration_curve(
            y_validation, calibrated_probabilities, n_bins=10, strategy="quantile"
        )
        fig, ax = plt.subplots(figsize=(6, 5))
        ax.plot([0, 1], [0, 1], "k--", label="Perfect calibration")
        ax.plot(prob_pred, prob_true, marker="o", label=f"{method} calibration")
        ax.set(title=f"{method.capitalize()} calibration", xlabel="Mean predicted probability", ylabel="Observed fraud fraction")
        ax.legend()
        fig.tight_layout()
        fig.savefig(EXPERIMENT_DIR / f"{method}_calibration.png", dpi=150)
        plt.close(fig)

    experiment = {
        "phase": 2,
        "seed": SEED,
        "phase1_verification": "passed",
        "test_partition_status": "not read or evaluated",
        "training_rows": int(len(y_train)),
        "validation_rows": int(len(y_validation)),
        "test_rows_reserved": int((reserved_split["split"] == "test").sum()),
        "dependency_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__,
            "scipy": scipy.__version__,
            "xgboost": xgboost.__version__,
        },
        "feature_configuration": {
            "text": "combined_text",
            "categorical": available_metadata,
            "engineered": available_numeric,
        },
        "baseline_model": "linear_svm_hybrid",
        "candidate_results": results,
        "winner": winner_name,
        "winner_reason": winner_reason,
        "winner_validation_row": winner_row,
        "calibration_results": calibration_results,
    }
    (EXPERIMENT_DIR / "experiment_results.json").write_text(
        json.dumps(experiment, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "winner": winner_name,
        "winner_reason": winner_reason,
        "test_partition_status": "not read or evaluated",
        "candidate_count": len(results),
    }, indent=2))


if __name__ == "__main__":
    main()
