"""Reproducible duplicate-group-aware train/validation/test splitting."""

import hashlib
import random
from collections.abc import Iterable

import pandas as pd


def stable_duplicate_key(normalized_text: str) -> str:
    digest = hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()
    return f"dup_{digest}"


def make_stratified_group_split(
    frame: pd.DataFrame,
    group_column: str,
    label_column: str,
    seed: int = 42,
    test_fraction: float = 0.15,
    validation_fraction: float = 0.15,
    candidates: int = 1500,
) -> pd.Series:
    if abs(test_fraction + validation_fraction - 0.30) > 1e-9:
        raise ValueError("Train/validation/test proportions must leave 70% for training.")
    if label_column not in frame.columns or group_column not in frame.columns:
        raise ValueError("Missing label or group column.")

    y = frame[label_column].astype(str).str.strip().str.lower()
    label_map = y.map({"f": 0, "t": 1})
    if label_map.isna().any():
        raise ValueError("Unexpected fraud label values.")

    groups = frame[[group_column, label_column]].copy()
    groups["_binary_label"] = label_map
    summary = groups.groupby(group_column, sort=False).agg(
        rows=(group_column, "size"),
        fraud=(" _binary_label", "sum") if False else ("_binary_label", "sum"),
    )

    overall_rows = len(frame)
    overall_fraud_fraction = float(label_map.mean())
    test_target = overall_rows * test_fraction
    validation_target = overall_rows * validation_fraction
    group_ids = summary.index.tolist()
    rng = random.Random(seed)
    best_assignment = None
    best_score = float("inf")

    for _ in range(candidates):
        shuffled = group_ids.copy()
        rng.shuffle(shuffled)

        test_ids = set()
        test_rows = 0
        for group_id in shuffled:
            group_rows = int(summary.loc[group_id, "rows"])
            if test_rows < test_target:
                test_ids.add(group_id)
                test_rows += group_rows

        remaining = [group_id for group_id in shuffled if group_id not in test_ids]
        validation_ids = set()
        validation_rows = 0
        for group_id in remaining:
            group_rows = int(summary.loc[group_id, "rows"])
            if validation_rows < validation_target:
                validation_ids.add(group_id)
                validation_rows += group_rows

        train_ids = set(group_ids) - test_ids - validation_ids
        partitions = frame[group_column].map(
            lambda group_id: (
                "test" if group_id in test_ids
                else "validation" if group_id in validation_ids
                else "train"
            )
        )
        partition_frames = []
        for partition in ("train", "validation", "test"):
            mask = partitions.eq(partition).to_numpy()
            rows = int(mask.sum())
            frauds = int(label_map.iloc[mask.nonzero()[0]].sum())
            partition_frames.append((partition, rows, frauds))

        score = 0.0
        for partition, rows, frauds in partition_frames:
            target_fraction = {"train": 0.70, "validation": 0.15, "test": 0.15}[partition]
            size_error = abs(rows / overall_rows - target_fraction)
            fraud_fraction = frauds / rows if rows else 0.0
            fraud_error = abs(fraud_fraction - overall_fraud_fraction)
            score += 8.0 * size_error + 2.0 * fraud_error

        if score < best_score:
            best_score = score
            best_assignment = partitions

    if best_assignment is None:
        raise RuntimeError("Could not generate a group-aware split.")
    return best_assignment.rename("split")


def make_inner_group_split(
    frame: pd.DataFrame,
    group_column: str,
    label_column: str,
    seed: int = 42,
    validation_fraction: float = 0.20,
    candidates: int = 500,
) -> pd.Series:
    """Create only fit/validation labels for an inner model-development partition."""
    y = frame[label_column].astype(str).str.strip().str.lower()
    binary = y.map({"f": 0, "t": 1})
    if binary.isna().any():
        raise ValueError("Unexpected fraud label values.")

    summary = frame[[group_column, label_column]].copy()
    summary["_binary_label"] = binary
    group_summary = summary.groupby(group_column, sort=False).agg(
        rows=(group_column, "size"),
        fraud=("_binary_label", "sum"),
    )
    overall_rows = len(frame)
    overall_fraud_fraction = float(binary.mean())
    validation_target = overall_rows * validation_fraction
    group_ids = group_summary.index.tolist()
    rng = random.Random(seed)
    best_assignment = None
    best_score = float("inf")

    for _ in range(candidates):
        shuffled = group_ids.copy()
        rng.shuffle(shuffled)
        validation_ids = set()
        validation_rows = 0
        for group_id in shuffled:
            if validation_rows < validation_target:
                validation_ids.add(group_id)
                validation_rows += int(group_summary.loc[group_id, "rows"])

        partitions = frame[group_column].map(
            lambda group_id: "validation" if group_id in validation_ids else "fit"
        )
        score = 0.0
        for partition, target_fraction in (("fit", 1 - validation_fraction), ("validation", validation_fraction)):
            mask = partitions.eq(partition)
            rows = int(mask.sum())
            frauds = int(binary.loc[mask].sum())
            size_error = abs(rows / overall_rows - target_fraction)
            fraud_fraction = frauds / rows if rows else 0.0
            score += 8.0 * size_error + 2.0 * abs(fraud_fraction - overall_fraud_fraction)
        if score < best_score:
            best_score = score
            best_assignment = partitions

    if best_assignment is None:
        raise RuntimeError("Could not generate an inner group-aware split.")
    return best_assignment.rename("inner_split")

