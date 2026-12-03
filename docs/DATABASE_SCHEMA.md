# ScamLens_AI Database Schema

The application uses SQLite only. The normal database file is
`data/scamlens_auth.sqlite3` and can be overridden with `SCAMLENS_AUTH_DB`.

## Tables

### users

Primary key: `id`

Stores account identity, salted scrypt password hash, role, status, profile fields,
timestamps, and last-login time. Email is unique with `COLLATE NOCASE`.

Roles are constrained to `candidate`, `company`, and `admin`.

### auth_sessions

Primary key: `token_hash`

Stores only a SHA-256 digest of the random opaque session token, account foreign key,
creation time, and expiration time. The foreign key cascades on user deletion.

### analyses

Primary key: `id`

Stores account-owned prediction results, probability, mode, threshold, warning indicators,
stored posting inputs, model identifier, and timestamp. `user_id` references `users(id)`
with cascade deletion.

### analysis_bookmarks

Primary key: `id`

Uses a unique `(user_id, analysis_id)` pair and a composite foreign key to the
account-owned analysis.

### chat_messages

Primary key: `id`

Stores account-owned Candidate question/response exchanges and timestamps.

### login_attempts

Primary key: `id`

Stores email, selected role, success flag, and attempted timestamp for throttling.

### job_listings

Primary key: `id`

Stores company-owned listing details, status, compensation, deadline, application details,
idempotency key, timestamps, and closure time.

### schema_migrations

Primary key: `version`

Records applied schema migrations and their UTC timestamps.

## Relationships

- `users 1 -> many auth_sessions`
- `users 1 -> many analyses`
- `users 1 -> many chat_messages`
- `users 1 -> many job_listings`
- `users 1 -> many analysis_bookmarks`
- `analyses 1 -> many analysis_bookmarks`

## Current indexes

- `ix_auth_sessions_user`
- `ix_auth_sessions_expiry`
- `ix_analyses_user_created`
- `ix_analyses_prediction_created`
- `ix_chat_messages_user_created`
- `ix_login_attempts_email_time`
- `ix_login_attempts_email_role_time`
- `ix_analysis_bookmarks_user_created`
- `ux_analyses_id_user`
- `ix_job_listings_company_status`
- `ix_job_listings_company_created`
- `ix_job_listings_status_created`
- `ix_job_listings_category`
- `ux_job_listings_idempotency`
- `ix_users_role_status`
