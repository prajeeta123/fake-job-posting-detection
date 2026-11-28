"""Automated verification for canonical data and leakage-safe splits."""

from pathlib import Path

import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

from preprocessing import TEXT_FIELDS, combined_posting_text, normalized_duplicate_text


PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_PATH = PROJECT_DIR / "data" / "raw" / "DataSet.csv"
PROCESSED_PATH = PROJECT_DIR / "data" / "processed" / "processed_job_postings.csv"
SPLIT_PATH = PROJECT_DIR / "data" / "processed" / "group_split.csv"
DUPLICATE_PATH = PROJECT_DIR / "data" / "processed" / "duplicate_groups.csv"


def verify() -> dict:
    raw = pd.read_csv(RAW_PATH, low_memory=False)
    processed = pd.read_csv(PROCESSED_PATH, low_memory=False)
    split = pd.read_csv(SPLIT_PATH, low_memory=False)
    duplicates = pd.read_csv(DUPLICATE_PATH, low_memory=False)

    raw = raw.loc[~raw.duplicated()].copy().reset_index(drop=True)
    if len(processed) != len(raw):
        raise AssertionError(f"Row count changed: raw deduplicated={len(raw)}, processed={len(processed)}")
    if len(split) != len(processed):
        raise AssertionError("Split file row count differs from processed data.")

    canonical = raw.apply(combined_posting_text, axis=1)
    if not canonical.equals(processed["combined_text"].fillna("").astype(str)):
        raise AssertionError("Processed combined_text differs from canonical preprocessing.")

    normalized = canonical.map(normalized_duplicate_text)
    if not normalized.equals(processed["duplicate_normalized_text"].fillna("").astype(str)):
        raise AssertionError("Duplicate normalized text differs from canonical normalization.")

    if not processed["row_id"].equals(split["row_id"]):
        raise AssertionError("Row identities differ between processed and split files.")
    if not processed["duplicate_group"].equals(split["duplicate_group"]):
        raise AssertionError("Duplicate group identifiers differ between processed and split files.")
    if not processed["fraudulent"].equals(split["fraudulent"]):
        raise AssertionError("Fraud labels differ between processed and split files.")

    split_by_row = processed["split"]
    counts = split_by_row.value_counts()
    if set(counts.index) != {"train", "validation", "test"}:
        raise AssertionError(f"Unexpected split labels: {sorted(counts.index)}")

    for partition in ("train", "validation", "test"):
        groups = set(processed.loc[processed["split"] == partition, "duplicate_group"])
        other_groups = set(processed.loc[processed["split"] != partition, "duplicate_group"])
        overlap = groups & other_groups
        if overlap:
            raise AssertionError(f"{len(overlap)} duplicate groups cross partition boundary: {partition}")

    cross_normalized = {}
    for partition in ("train", "validation", "test"):
        cross_normalized[partition] = set(
            processed.loc[processed["split"] == partition, "duplicate_normalized_text"]
        )
    for left in ("train", "validation"):
        for right in ("test", "validation"):
            if left == right:
                continue
            overlap = cross_normalized[left] & cross_normalized[right]
            if overlap:
                raise AssertionError(f"Normalized text crosses {left}/{right}: {len(overlap)}")

    conflicting = int(duplicates["conflicting_labels"].fillna(False).sum())
    if conflicting != 0:
        conflict_groups = duplicates.loc[
            duplicates["conflicting_labels"].fillna(False),
            "duplicate_group",
        ].tolist()
        if len(conflict_groups) == 0:
            raise AssertionError("Conflicting-label duplicate group summary is inconsistent.")

    labels = raw["fraudulent"].astype(str).str.strip().str.lower().reset_index(drop=True)
    if not labels.equals(processed["fraudulent"].astype(str).str.strip().str.lower()):
        raise AssertionError("Raw and processed labels are not row-aligned.")

    total = len(processed)
    fractions = {
        partition: int((split_by_row == partition).sum()) / total
        for partition in ("train", "validation", "test")
    }
    if abs(fractions["train"] - 0.70) > 0.02:
        raise AssertionError(f"Training fraction outside tolerance: {fractions['train']}")
    if abs(fractions["validation"] - 0.15) > 0.02:
        raise AssertionError(f"Validation fraction outside tolerance: {fractions['validation']}")
    if abs(fractions["test"] - 0.15) > 0.02:
        raise AssertionError(f"Test fraction outside tolerance: {fractions['test']}")

    return {
        "processed_rows": int(total),
        "split_counts": counts.sort_index().to_dict(),
        "split_fractions": fractions,
        "duplicate_groups": int(processed["duplicate_group"].nunique()),
        "conflicting_label_groups": conflicting,
        "normalized_text_cross_partition_overlap": 0,
    }


if __name__ == "__main__":
    print(verify())
