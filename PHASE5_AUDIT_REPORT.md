# Phase 5 Technical Audit Report

## Scope

Audited the Streamlit entry point, authentication, role routing, candidate features, company features, admin analytics, SQLite services, ML integration, PDF generation, chatbot, translations, layout CSS, dependency manifests, and automated tests.

## Overall assessment

The application has a coherent modular Streamlit architecture and no production database reset was performed. Candidate, company, admin, and public workflows are protected by active-account and role checks. The implementation is suitable for controlled/local deployment, but it is not fully declared production-ready until external CVE scanning and browser-based verification are completed.

## Security findings

1. **Fixed: failed-login throttling.** Added 15-minute throttling after 10 failed attempts for an email/role pair.
2. **Fixed: login audit.** Added `login_attempts` records with email, role, outcome, and UTC timestamp.
3. **Fixed: stronger scrypt cost.** New password hashes use scrypt with N=32768; existing scrypt hashes remain compatible.
4. **Session tokens are opaque.** Stored sessions contain only token hashes; plaintext session tokens are not persisted.
5. **Passwords are never stored in plaintext.** The registration and demo account paths use salted scrypt hashes.
6. **SQL is parameterized.** Dynamic filters use bound parameters and explicit search wildcard escaping.
7. **No credentials found in tracked configuration.** A placeholder-only `.env.example` was added.

## Functional findings

1. Candidate history, bookmarks, PDF export, and account isolation pass dedicated tests.
2. Company profile and job listing APIs enforce company ownership.
3. Company job editing was added to the management interface.
4. Closed listings cannot be reopened and destructive actions require confirmation.
5. Application management remains unavailable by design because no application/view-tracking tables exist.
6. Admin dashboards use database aggregation and do not expose password fields.

## Database findings

- SQLite foreign keys and busy timeouts are enabled.
- Transactions are committed or rolled back through the shared connection context.
- Existing bookmark and job ownership constraints remain intact.
- Schema migration now reaches version 4.
- Login attempts, jobs, bookmarks, analyses, chat, sessions, and users are in the existing SQLite database.
- The test suite uses temporary databases and never resets the production database.

## Performance findings

- Model loading is cache-protected with `@st.cache_resource`.
- Candidate history and admin/SQL aggregates use pagination or database-side totals.
- PDF bytes are not computed until a report download control is generated.
- CSV export is lazy and streams database rows in batches.
- Private user datasets are not placed in process-wide data caches.

## UI and responsiveness

- Existing navbar/layout CSS was preserved.
- Company controls use responsive columns and native Streamlit containers.
- Automated AppTest role navigation passed in English and Hindi paths.
- Full 360/390/768/1024/1440 browser layout verification was not executed in this session and remains a deployment check.

## Remaining technical debt

- A migration from scrypt to Argon2 or bcrypt is optional rather than required for the existing secure scrypt implementation.
- CVE/vulnerability scanning by an external advisory scanner was not available.
- Application submission and job-view tracking are not implemented.
- Browser-native download events and visual theme screenshots require manual or browser automation verification.
