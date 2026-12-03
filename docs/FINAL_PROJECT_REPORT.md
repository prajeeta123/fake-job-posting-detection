# ScamLens_AI Final Project Report

> Academic placeholders: replace institution, department, guide, student name, roll
> number, submission date, and certificate/declaration details before formal submission.

## 1. Title

ScamLens_AI: A Local Job Posting Scam Detection and Role-Based Management System

## 2. Abstract

ScamLens_AI is a Streamlit application that estimates whether a job posting resembles
known fraudulent or legitimate recruitment examples. It combines a frozen text-only
TF-IDF and sigmoid-calibrated Linear SVM pipeline with separate rule-based warning
indicators. Candidate users can retain private analysis history, bookmarks, and PDF
reports. Company users can manage profiles and job listings. Administrators can review
database-derived analytics and authorized account information. The SQLite implementation
uses password hashing, opaque server-side sessions, role checks, parameterized queries,
owner-scoped services, and schema migrations.

## 3. Problem statement

Recruitment scams can use realistic language and channels. Manual verification is
time-consuming, and keyword-only screening can miss context or false-positive benign
posting language. ScamLens_AI supports an initial automated review while directing users
to independent employer verification.

## 4. Objectives

- Preserve a reproducible frozen ML inference pipeline.
- Separate ML probabilities from user-selected rule indicators.
- Provide Candidate, Company, and Admin workflows.
- Preserve prediction and account history in SQLite.
- Export stored reports without rerunning the model.
- Secure account sessions and enforce record ownership.
- Provide responsive English/Hindi documentation and interface support.

## 5. Existing and proposed system

The existing system is a Streamlit application rather than separate web and API servers.
Python modules provide presentation, routing, database services, and model integration.
The system is local in its inference and database behavior. It does not require an external
AI API.

## 6. Technology stack

- Python
- Streamlit
- pandas and NumPy
- scikit-learn
- Joblib
- SQLite
- ReportLab
- unittest/AppTest

## 7. System architecture

See [System Architecture](architecture/SYSTEM_ARCHITECTURE.md) and
[Workflow Diagrams](architecture/WORKFLOWS.md).

## 8. Database design

The implementation uses additive SQLite migrations. Main tables include `users`,
`auth_sessions`, `analyses`, `analysis_bookmarks`, `chat_messages`, `job_listings`,
`login_attempts`, and `schema_migrations`. Foreign keys enforce ownership/cascade
relationships where implemented. Unique constraints protect account emails,
bookmarks, and job idempotency keys.

## 9. ML workflow

The app loads:

- `models/final_candidate/text_only_linear_svm_sigmoid_calibrated.joblib`
- `models/final_candidate/threshold_config.json`
- `models/final_candidate/model_metadata.json`

Posting text is cleaned and normalized before vectorization. The pipeline outputs a
calibrated probability. The selected threshold determines the label. Warning indicators
are separate and do not alter the probability.

## 10. Modules

- Public landing, language, and authentication.
- Candidate dashboard, analysis, history, bookmarks, reports, and chatbot.
- Company dashboard, profile, job posting, management, and analytics.
- Admin analytics and user management.
- Shared layout, translations, CSS, and presentation components.

## 11. Testing

The repository includes database, authentication, authorization, routing, PDF, ML input,
model, layout, and Streamlit AppTest coverage. The latest executed Phase 5 suite reported
61 passing tests.

No model was retrained or changed during stabilization and deployment preparation.

## 12. Security

- Salted scrypt password hashes.
- Opaque 12-hour session tokens with hashed server storage.
- Active-account and selected-role validation.
- Failed-login throttling.
- Parameterized SQL.
- Owner-scoped candidate/company operations.
- Protected SQLite database files through `.gitignore`.
- Placeholder-only environment configuration.

## 13. Limitations

- SQLite may not persist across ephemeral host/container replacement.
- The hosted database is not a multi-instance relational production database.
- Application/view tracking is not implemented.
- Prediction performance may vary on current or multilingual postings.
- Browser visual verification and external CVE scanning require deployment-specific work.

## 14. Future scope

- Persistent managed database migration.
- Verified application and candidate-interest tracking.
- Independent periodic model validation.
- Improved multilingual model support.
- Security-header and HTTPS configuration on the selected host.
- Optional external PDF font packaging.
- Accessibility and automated browser testing.

## 15. Conclusion

ScamLens_AI demonstrates a complete local Streamlit application for initial job-scam
review with role-based access and private persistence. Final deployment certification
requires target-host persistence, browser verification, and dependency advisory scanning.
