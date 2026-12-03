# ScamLens_AI Final Validation Report

## Evidence summary

Verified repository baseline:

- `pytest`: 70 tests passed.
- Python compilation: passed.
- `pip check`: passed.
- Frozen model: loaded successfully with exact `Path` arguments.
- SQLite: schema 5.
- SQLite integrity: `ok`.
- Foreign-key violations: 0.
- Streamlit health: previously verified `200 ok`.
- Security review: no reviewed vulnerabilities found.
- Docker: unavailable on the current host; image build and container runtime not executed.
- Live public cloud deployment: not performed.

## Authentication

Registration, login, logout, role resolution, password hashing, session expiry,
invalid credentials, account status, duplicate email, and role mismatch behavior
are covered by `tests/test_auth_service.py` and public auth AppTests.

## Candidate workflow

Candidate pages include dashboard, job analysis, history, saved reports, profile,
safety, guidance, and scripted assistant. Owner predicates and candidate-only service
functions enforce private history and chat access.

## Company workflow

Company pages include dashboard, profile, post/manage jobs, analytics, analysis,
guidance, and explicit application-unavailable status. Listing changes include
company ownership checks.

## Admin workflow

Admin analytics and user management use database data. Password hashes and private
posting inputs are not returned to dashboard tables.

## ML workflow

The frozen app artifact is a text-only sigmoid-calibrated Linear SVM over TF-IDF.
Input preprocessing creates `combined_text`. The selected mode applies a threshold;
rule-based indicators remain separate. No model retraining or threshold change was
performed during final validation.

## Database

Required SQLite tables and migration 5 are present. WAL is enabled during initialization.
Foreign-key enforcement is connection-level. Backup and restore use SQLite online backup
and integrity/foreign-key validation.

## Remaining manual work

- Build and run the Docker image on a host with Docker.
- Verify HTTPS/TLS and target-host secrets.
- Verify browser viewports 360, 390, 768, 1024, and 1440.
- Verify target-host light/dark themes and PDF native download.
- Configure persistent SQLite storage or document accepted ephemeral demonstration storage.
- Run a CVE/dependency advisory scan outside `pip check` if required.
