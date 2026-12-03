# ScamLens_AI Phase 6 Feature Inventory

| Feature | Implemented | Tested | Status |
|---|---:|---:|---|
| Authentication | Yes | Yes | Working: registration, login, logout, session expiry, inactive-account checks |
| Role-based access | Yes | Yes | Working: Candidate, Company, Admin routing and service checks |
| Candidate dashboard | Yes | Yes | Working: account analyses, charts, recent activity, safety guidance |
| Company dashboard | Yes | Yes | Working: profile, job listings, analytics, status management |
| Admin dashboard | Yes | Yes | Working: database-backed analytics and user management |
| ML scam detection | Yes | Yes | Working: frozen text-only TF-IDF/Linear SVM and validation-selected thresholds |
| Prediction history | Yes | Yes | Working: owner-scoped history, filtering, sorting, details |
| Candidate chatbot | Yes | Yes | Working: fixed scripted intents, persistence, clear chat |
| Multilingual support | Yes | Yes | Working: English/Hindi UI translation and intent handling |
| Dark/light mode | Yes | Yes | Working: Streamlit theme definitions and layout selectors |
| SQLite persistence | Yes | Yes | Working: schema 5, additive migrations, live integrity verified |
| Backup and restore | Yes | Yes | Working: isolated online backup/restore tests pass |
| Centralized logging | Yes | Yes | Working: console and optional private file logging |
| Docker configuration | Yes | Unbuilt | Configured: image cannot be built in the Docker-unavailable current host |
| Candidate saved reports | Yes | Yes | Working: bookmarks, ownership checks, PDF export |
| PDF export | Yes | Yes | Working: ReportLab stored-record PDF generation |
| Responsive landing | Yes | Partially | Browser smoke verified at landing/mobile 390px; full matrix manual |
| Applications workflow | No | Not applicable | Explicitly unavailable; no application/job-view database system |
