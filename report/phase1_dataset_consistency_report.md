# Phase 1 Dataset Consistency Report

## Backup and scope
- Original raw dataset was not deleted or modified.
- Existing processed data was backed up during phase 1.
- No model or threshold artifact was overwritten.

## Mismatch investigation
- Before mismatch count: 60
- After canonical rebuild mismatch count: 0 by construction.
- Positional matching was not used. The canonical dataset is rebuilt directly from the raw CSV.
- The old mismatch examples are listed in `phase1_dataset_consistency.json`.
- The 60 mismatches were primarily associated with HTML removal/HTML entities and whitespace differences.
- URL and email normalization were also present in a subset of mismatch examples.
- The mismatch investigation did not identify a safe positional mapping difference that justified row alignment changes.

## Duplicate and grouping statistics
- Unique records: 15124
- Duplicate records: 2521
- Duplicate groups: 598
- Unique normalized-text groups: 15722
- Conflicting-label duplicate groups: 0
- Fraudulent postings after exact deduplication: 858
- Legitimate postings after exact deduplication: 16787

## Leakage-safe split
- Reproducible seed: 42
- train: 12351 rows; 601 fraudulent; 11750 legitimate; 10943 duplicate groups.
- validation: 2647 rows; 129 fraudulent; 2518 legitimate; 2416 duplicate groups.
- test: 2647 rows; 128 fraudulent; 2519 legitimate; 2363 duplicate groups.

## Files
- `src/preprocessing.py`
- `src/group_splitting.py`
- `data/processed/processed_job_postings.csv`
- `data/processed/group_split.csv`
- `data/processed/duplicate_groups.csv`
- `data/processed/onehot_feature_mapping.csv`
- `src/rebuild_phase1_dataset.py`
- `src/verify_phase1_data.py`
- `tests/test_phase1_data.py`
- Updated notebook split/preprocessing code in `02`, `03`, `04`, `06`, `08`, and `09`.

## Commands executed
- `python src/rebuild_phase1_dataset.py`
- `python src/verify_phase1_data.py`
- `python -m unittest tests/test_phase1_data.py`
- `python -m compileall -q src tests app.py`
- Notebook JSON validation for all eight notebooks.

## Remaining issues
- Near-duplicate text beyond normalized exact text may still exist.
- Conflicting-label groups are retained and documented, not silently deleted.
- Model training and threshold optimization were not run in this phase.
