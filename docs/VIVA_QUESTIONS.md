# ScamLens_AI Viva Question Bank

## Easy

**What problem does ScamLens_AI address?**
It gives users an initial estimate of whether a job posting resembles examples of
fraudulent or legitimate postings and presents separate review indicators.

**What framework builds the interface?**
Python and Streamlit.

**How are Candidate, Company, and Admin access separated?**
The authentication database stores a role for each account, and the Streamlit entry point
uses that role to select allowed pages and service operations.

**Where is account and prediction data stored?**
In the local SQLite database, normally `data/scamlens_auth.sqlite3`.

**Does the app prove that a posting is fraudulent?**
No. It presents an ML estimate and rule-based indicators for review.

## Intermediate

**What ML pipeline is used?**
The final app loads a frozen text-only TF-IDF and sigmoid-calibrated Linear SVM pipeline.

**What happens during preprocessing?**
Text fields are cleaned, HTML is removed, URLs and email addresses are normalized, and
combined text is sent to the saved pipeline.

**How are thresholds used?**
Precision-focused, balanced, and high-recall modes apply validation-selected thresholds
from `threshold_config.json`. The frontend indicators do not alter the model probability.

**How are passwords stored?**
Each password is salted and hashed with scrypt. Plaintext passwords are not persisted.

**How are sessions represented?**
The browser receives only a random opaque token in Streamlit session state; the database
stores a SHA-256 digest and expiry.

**How are saved reports separated between users?**
Candidate report queries include the authenticated user ID and check active Candidate
ownership before returning or updating records.

**How are jobs isolated between companies?**
Job queries and mutations include `company_id` and the authenticated Company user ID.

**How does PDF export work?**
ReportLab renders the stored historical report record. It does not rerun the ML model.

## Advanced

**Why is a dummy password hash checked during login?**
It gives unknown-account attempts password-verification work similar to a known-account
attempt, reducing a timing-based user enumeration signal.

**What failed-login control exists?**
Ten failures for the same email and role within 15 minutes block further authentication
attempts for that pair.

**How are Streamlit reruns prevented from duplicating jobs?**
A per-session idempotency key is sent with job creation, and the database has a unique
partial index for non-empty company/idempotency pairs. The service also has a fallback
duplicate check for keyless submissions.

**How does the schema migrate safely?**
Tables and columns are created or added with `IF NOT EXISTS`/add-column guards, migration
versions are checked, and existing records are not reset.

**What are the database performance measures?**
Indexed session, analysis, bookmark, chat, job, and login-attempt lookup patterns,
SQL-side totals/filters, and bounded result limits.

**What is not production-ready?**
External-host persistent database storage is host-dependent, an external CVE scan remains
manual, and browser-native responsive/download verification must be repeated on the target
deployment. The local SQLite implementation is not a substitute for a managed database
for multi-instance production workloads.

**What external services are integrated?**
None are required for prediction or chatbot behavior. The application uses only local
model, SQLite, Streamlit, ReportLab, and system package resources.

**What is the limitation of the model?**
It estimates similarity to the training distribution and may perform differently on newer
languages, industries, locations, or hiring formats.
