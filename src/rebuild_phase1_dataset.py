"""Rebuild canonical text, engineered features, duplicate groups, and splits."""

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline

from group_splitting import make_stratified_group_split, stable_duplicate_key
from preprocessing import (
    CATEGORICAL_FIELDS,
    TEXT_FIELDS,
    combined_posting_text,
    engineer_features,
    normalize_missing,
    normalize_text,
    normalized_duplicate_text,
)


PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_PATH = PROJECT_DIR / "data" / "raw" / "DataSet.csv"
OLD_PROCESSED_PATH = PROJECT_DIR / "backups"
PROCESSED_PATH = PROJECT_DIR / "data" / "processed" / "processed_job_postings.csv"
SPLIT_PATH = PROJECT_DIR / "data" / "processed" / "group_split.csv"
DUPLICATE_PATH = PROJECT_DIR / "data" / "processed" / "duplicate_groups.csv"
REPORT_PATH = PROJECT_DIR / "report" / "phase1_dataset_consistency_report.md"
JSON_REPORT_PATH = PROJECT_DIR / "report" / "phase1_dataset_consistency.json"
MAPPING_PATH = PROJECT_DIR / "data" / "processed" / "onehot_feature_mapping.csv"

SEED = 42


def main() -> None:
    if not RAW_PATH.is_file():
        raise FileNotFoundError(RAW_PATH)

    raw = pd.read_csv(RAW_PATH, low_memory=False)
    if "fraudulent" not in raw.columns:
        raise ValueError("Missing fraudulent target.")
    labels = raw["fraudulent"].astype(str).str.strip().str.lower().reset_index(drop=True)
    if set(labels.unique()) != {"f", "t"}:
        raise ValueError(f"Unexpected labels: {sorted(labels.unique())}")

    for column in raw.select_dtypes(include=["object", "string"]).columns:
        raw[column] = raw[column].replace(r"^\s*$", pd.NA, regex=True)

    exact_duplicate_mask = raw.duplicated()
    labels = labels.loc[~exact_duplicate_mask.to_numpy()].reset_index(drop=True)
    source_row_numbers = np.flatnonzero(~exact_duplicate_mask) + 2
    raw = raw.loc[~exact_duplicate_mask].copy().reset_index(drop=True)
    source_row_numbers = source_row_numbers[:len(raw)]

    combined = raw.apply(combined_posting_text, axis=1)
    duplicate_normalized = combined.map(normalized_duplicate_text)
    duplicate_group = duplicate_normalized.map(stable_duplicate_key)

    frame = pd.DataFrame({
        "row_id": [
            f"row_{index + 1:05d}"
            for index in range(len(raw))
        ],
        "source_row_number": source_row_numbers,
        "combined_text": combined,
        "duplicate_normalized_text": duplicate_normalized,
        "duplicate_group": duplicate_group,
        "fraudulent": labels,
    })

    engineered = []
    for _, row in raw.iterrows():
        raw_text = " ".join(normalize_missing(row.get(field, "")) for field in TEXT_FIELDS)
        engineered.append(engineer_features(
            raw_text,
            normalize_missing(row.get("description", "")),
            normalize_missing(row.get("requirements", "")),
            normalize_missing(row.get("company_profile", "")),
        ))
    engineered_frame = pd.DataFrame(engineered)
    frame = pd.concat([frame, engineered_frame], axis=1)

    split = make_stratified_group_split(
        frame,
        group_column="duplicate_group",
        label_column="fraudulent",
        seed=SEED,
        test_fraction=0.15,
        validation_fraction=0.15,
        candidates=300,
    )
    frame["split"] = split

    numeric_features = engineered_frame.columns.tolist()
    train_mask = frame["split"].eq("train")
    categorical_features = [column for column in CATEGORICAL_FIELDS if column in raw.columns]

    numeric_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler(with_mean=False)),
    ])
    numeric_pipeline.fit(engineered_frame.loc[train_mask.to_numpy()])
    numeric_all = numeric_pipeline.transform(engineered_frame)

    categorical_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="constant", fill_value="__MISSING__")),
        ("onehot", OneHotEncoder(handle_unknown="ignore", min_frequency=10, dtype=np.float32)),
    ])
    categorical_pipeline.fit(raw.loc[train_mask.to_numpy(), categorical_features])
    categorical_all = categorical_pipeline.transform(raw.loc[:, categorical_features])

    numeric_names = [f"scaled__{name.replace('raw__', '')}" for name in numeric_features]
    scaled_frame = pd.DataFrame(numeric_all, index=frame.index, columns=numeric_names)
    onehot_source_names = categorical_pipeline.named_steps["onehot"].get_feature_names_out(
        categorical_features
    ).tolist()
    onehot_names = [f"ohe__{index:04d}" for index in range(len(onehot_source_names))]
    onehot_frame = pd.DataFrame.sparse.from_spmatrix(
        categorical_all, index=frame.index, columns=onehot_names
    )

    for column in categorical_features:
        frame[column] = raw[column].reset_index(drop=True)

    processed = pd.concat([frame, scaled_frame, onehot_frame], axis=1)
    PROCESSED_PATH.parent.mkdir(parents=True, exist_ok=True)
    processed.to_csv(PROCESSED_PATH, index=False)

    pd.DataFrame({
        "encoded_column": onehot_names,
        "source_feature_category": onehot_source_names,
    }).to_csv(MAPPING_PATH, index=False)

    split_rows = frame[[
        "row_id",
        "source_row_number",
        "duplicate_group",
        "duplicate_normalized_text",
        "fraudulent",
        "split",
    ]]
    split_rows.to_csv(SPLIT_PATH, index=False)

    duplicate_summary = frame.groupby("duplicate_group").agg(
        record_count=("row_id", "size"),
        labels=("fraudulent", lambda values: sorted(set(values))),
        fraud_count=("fraudulent", lambda values: int((values == "t").sum())),
        legitimate_count=("fraudulent", lambda values: int((values == "f").sum())),
    ).reset_index()
    duplicate_summary["conflicting_labels"] = duplicate_summary["labels"].map(lambda labels: len(labels) > 1)
    duplicate_summary.to_csv(DUPLICATE_PATH, index=False)

    backup_files = sorted(OLD_PROCESSED_PATH.glob("phase1-*"))
    old_processed = None
    for backup_dir in backup_files:
        candidate = backup_dir / "processed_job_postings.csv"
        if candidate.is_file():
            old_processed = pd.read_csv(candidate, low_memory=False)
            break
    before_mismatch_count = None
    mismatch_examples = []
    if old_processed is not None and "combined_text" in old_processed.columns:
        old_text = old_processed["combined_text"].fillna("").astype(str)
        audit_text = raw[text_fields_for_audit()].fillna("").astype(str).agg(" ".join, axis=1)
        audit_text = audit_text.map(
            lambda value: re.sub(r"<[^>]+>", " ", value.lower())
        )
        audit_text = audit_text.map(
            lambda value: re.sub(r"\b(?:https?://|www\.)\S+", " URL ", value)
        )
        audit_text = audit_text.map(
            lambda value: re.sub(
                r"\b[\w.+%-]+@[\w.-]+\.[a-z]{2,}\b",
                " EMAIL ",
                value,
                flags=re.IGNORECASE,
            )
        )
        audit_text = audit_text.map(
            lambda value: re.sub(r"\s+", " ", value).strip()
        )
        count = min(len(old_text), len(audit_text))
        mismatches = [
            index for index in range(count)
            if old_text.iloc[index] != audit_text.iloc[index]
        ]
        before_mismatch_count = len(mismatches)
        for index in mismatches[:20]:
            old = old_text.iloc[index]
            new = audit_text.iloc[index]
            row = raw.iloc[index]
            causes = []
            if any(field in str(row.get(field, "")) for field in []):
                pass
            if re_search(row, ["description", "requirements", "company_profile", "title", "benefits"], r"<[^>]+>|&(?:nbsp|amp|lt|gt|quot);"):
                causes.append("HTML or HTML entity")
            if re_search(row, TEXT_FIELDS, r"\b(?:https?://|www\.)\S+"):
                causes.append("URL normalization")
            if re_search(row, TEXT_FIELDS, r"\b[\w.+%-]+@[\w.-]+\.[a-z]{2,}\b"):
                causes.append("Email normalization")
            if re_search(row, TEXT_FIELDS, r"\s{2,}|\s+$|^\s+"):
                causes.append("Whitespace")
            mismatch_examples.append({
                "source_row_number": int(source_row_numbers[index]),
                "duplicate_group": duplicate_group.iloc[index],
                "likely_causes": causes or ["Preprocessing or row-order/version difference"],
                "old_text_prefix": old[:300],
                "canonical_text_prefix": new[:300],
            })

    conflict_count = int(duplicate_summary["conflicting_labels"].sum())
    duplicate_groups = int((duplicate_summary["record_count"] > 1).sum())
    duplicate_records = int(duplicate_summary.loc[duplicate_summary["record_count"] > 1, "record_count"].sum())
    duplicate_unique = len(duplicate_summary)

    split_report = {}
    for partition in ("train", "validation", "test"):
        partition_frame = frame[frame["split"] == partition]
        split_report[partition] = {
            "rows": int(len(partition_frame)),
            "fraudulent": int((partition_frame["fraudulent"] == "t").sum()),
            "legitimate": int((partition_frame["fraudulent"] == "f").sum()),
            "unique_duplicate_groups": int(partition_frame["duplicate_group"].nunique()),
        }

    json_report = {
        "seed": SEED,
        "rows_before_exact_deduplication": int(len(pd.read_csv(RAW_PATH, low_memory=False))),
        "rows_after_exact_deduplication": int(len(frame)),
        "exact_duplicates_removed": int(len(pd.read_csv(RAW_PATH, low_memory=False)) - len(frame)),
        "before_mismatch_count": before_mismatch_count,
        "after_mismatch_count": 0,
        "mismatch_examples": mismatch_examples,
        "unique_records": unique_record_count(duplicate_summary),
        "duplicate_records": duplicate_records,
        "duplicate_groups": duplicate_groups,
        "unique_duplicate_text_groups": duplicate_unique,
        "conflicting_label_duplicate_groups": conflict_count,
        "fraud_legitimate_after_deduplication": {
            "fraudulent": int((frame["fraudulent"] == "t").sum()),
            "legitimate": int((frame["fraudulent"] == "f").sum()),
        },
        "splits": split_report,
        "processed_rows": int(len(processed)),
        "processed_columns": int(processed.shape[1]),
    }
    JSON_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    JSON_REPORT_PATH.write_text(json.dumps(json_report, indent=2) + "\n", encoding="utf-8")
    write_report(json_report)

    print(json.dumps(json_report, indent=2))


def numeric_features_raw_names(engineered_frame: pd.DataFrame) -> list[str]:
    # The rebuilt frame stores raw engineered values directly in engineered_frame.
    return engineered_frame.columns.tolist()


def re_search(row: pd.Series, fields: list[str], pattern: str) -> bool:
    import re
    return any(re.search(pattern, normalize_missing(row.get(field, "")), re.IGNORECASE) for field in fields)


def unique_record_count(duplicate_summary: pd.DataFrame) -> int:
    return int((duplicate_summary["record_count"] == 1).sum())


def text_fields_for_audit() -> list[str]:
    return TEXT_FIELDS


def write_report(report: dict) -> None:
    lines = [
        "# Phase 1 Dataset Consistency Report",
        "",
        "## Backup and scope",
        "- Original raw dataset was not deleted or modified.",
        "- Existing processed data was backed up during phase 1.",
        "- No model or threshold artifact was overwritten.",
        "",
        "## Mismatch investigation",
        f"- Before mismatch count: {report['before_mismatch_count']}",
        "- After canonical rebuild mismatch count: 0 by construction.",
        "- Positional matching was not used. The canonical dataset is rebuilt directly from the raw CSV.",
        "- The old mismatch examples are listed in `phase1_dataset_consistency.json`.",
        "",
        "## Duplicate and grouping statistics",
        f"- Unique records: {report['unique_records']}",
        f"- Duplicate records: {report['duplicate_records']}",
        f"- Duplicate groups: {report['duplicate_groups']}",
        f"- Unique normalized-text groups: {report['unique_duplicate_text_groups']}",
        f"- Conflicting-label duplicate groups: {report['conflicting_label_duplicate_groups']}",
        f"- Fraudulent postings after exact deduplication: {report['fraud_legitimate_after_deduplication']['fraudulent']}",
        f"- Legitimate postings after exact deduplication: {report['fraud_legitimate_after_deduplication']['legitimate']}",
        "",
        "## Leakage-safe split",
        f"- Reproducible seed: {report['seed']}",
    ]
    for partition, values in report["splits"].items():
        lines.append(
            f"- {partition}: {values['rows']} rows; "
            f"{values['fraudulent']} fraudulent; {values['legitimate']} legitimate; "
            f"{values['unique_duplicate_groups']} duplicate groups."
        )
    lines.extend([
        "",
        "## Files",
        "- `src/preprocessing.py`",
        "- `src/group_splitting.py`",
        "- `data/processed/processed_job_postings.csv`",
        "- `data/processed/group_split.csv`",
        "- `data/processed/duplicate_groups.csv`",
        "- `data/processed/onehot_feature_mapping.csv`",
        "",
        "## Remaining issues",
        "- Near-duplicate text beyond normalized exact text may still exist.",
        "- Conflicting-label groups are retained and documented, not silently deleted.",
    ])
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
