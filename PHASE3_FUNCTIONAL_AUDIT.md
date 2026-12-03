# ScamLens_AI Phase 3 Functional Audit

## Existing working features

- Public landing page, authentication, role routing, and sign-out.
- Candidate, Company, and Admin role boundaries.
- Frozen TF-IDF/Linear SVM prediction pipeline with validation-selected thresholds.
- Separate rule-based warning indicators.
- Candidate private history, saved reports, PDF export, and profile access.
- Candidate scripted chatbot with account persistence.
- English/Hindi selection.
- Company profile, job listings, status lifecycle, filtering, analytics, and no-invention application placeholder.
- Admin dashboard, user management, and database-derived analytics.
- SQLite migrations and owner-scoped database operations.
- Streamlit AppTest, model, database, PDF, layout, and privacy regression coverage.

## Partial or hardened features

- Prediction submission now shows progress and prevents identical duplicate submissions during a rerun.
- Prediction results now separate classification, threshold, supporting indicators, and safety guidance.
- Chat privacy text now matches stored chat behavior.
- Demo mode remains opt-in, but administrator demo credentials are no longer offered or initialized.
- Empty chatbot input is ignored rather than persisted.

## Missing or unavailable functionality

- No candidate application-to-company application workflow exists.
- No external generative AI integration exists; the chatbot is intentionally scripted.
- No hosted managed-database migration is implemented.
- Browser-only visual testing must be repeated on the target host and viewport.

## Security findings addressed

- Removed the known demo administrator credential.
- Preserved role checks at navigation and service layers.
- Preserved parameterized SQL and owner predicates.
- Preserved password scrypt hashes and opaque server-side session digests.
- Added a pending-submission guard for duplicate identical prediction callbacks.

## Storage limitation

The application already uses SQLite for account, analysis, bookmark, chat, job, and session
records. This is suitable for local or persistent-volume deployments but must not be
assumed durable across ephemeral hosting instances.
