# ScamLens_AI Database Testing Report

## Executed coverage

- Registration persistence and duplicate email constraints.
- Login role/credential verification and logout session removal.
- Prediction history persistence and cross-account isolation.
- Chat persistence and candidate-only retrieval.
- SQL-like text stored as data, with no injection effect.
- Foreign-key enforcement and orphan prevention.
- Legacy schema migration preservation.
- Online backup creation and backup destination protection.
- Database integrity and foreign-key validation.
- Restoring a backup into an isolated destination.
- Transaction rollback.
- Invalid analysis probabilities and required fields.
- Cross-owner analysis reads.
- Invalid/unauthorized company operations.

## Live database verification

Applied migration 5 to the existing SQLite database.

Actual health output:

```text
valid: True
integrity: ok
foreign_key_violations: 0
schema_version: 5
missing_tables: []
```

No production record was deleted or reset.

## Isolated persistence verification

Created a temporary SQLite database, registered a candidate, stored a prediction,
created a backup, restored it, and retrieved the prediction successfully from the
restored database. The backup was reported valid and the restored schema was version 5.
