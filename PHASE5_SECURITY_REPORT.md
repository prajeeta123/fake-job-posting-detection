# Phase 5 Security Report

## Security controls

### Password security

- Passwords require at least 12 characters.
- Password values are accepted only as strings and are limited to 256 characters during authentication.
- Passwords are hashed with salted scrypt.
- New hashes use N=32768, r=8, p=1, a 16-byte salt, and 64-byte output.
- Existing scrypt hashes remain verifiable.
- Dummy-hash verification reduces timing differences for unknown accounts.

### Authentication and sessions

- Email addresses are normalized and validated.
- Registration emails are unique and case-insensitive.
- Sessions use 256-bit URL-safe opaque tokens.
- Only SHA-256 token digests are stored.
- Sessions expire after 12 hours.
- Logout deletes the matching server-side session.
- Failed login attempts are throttled after 10 failures in 15 minutes.
- Successful authentication clears prior failures for that email/role pair.

### Authorization

- UI routing uses the role returned from the authenticated user record.
- Candidate service operations require an active candidate account.
- Company service operations require an active company account.
- Job retrieval, editing, status changes, and deletion include `company_id` ownership predicates.
- Candidate report retrieval includes candidate ID ownership predicates.
- Admin service operations require active administrator privileges.

### Database security

- SQLite foreign-key enforcement is enabled per connection.
- Queries use bound parameters, including dynamic filters.
- Wildcard search characters are escaped.
- Transactions roll back on database errors.
- Database initialization uses schema migrations and preserves existing records.
- Production database files are excluded through `.gitignore`.

### Configuration and secrets

- `.env.example` contains placeholder values only.
- `.env`, SQLite databases, backups, logs, and temporary credentials are ignored.
- The admin password environment variable is removed after provisioning.
- No API keys or real passwords are stored in source.

## Issues resolved

- Added login throttling and failed-login auditing.
- Increased password KDF cost for new accounts.
- Added schema 4 login-attempt storage.
- Added editable company job listings.
- Preserved closed-job lifecycle restrictions.
- Added placeholder environment configuration.

## Remaining security limitations

- The application is a local SQLite deployment, not a hosted multi-region database system.
- Streamlit session security must be configured through HTTPS and deployment secrets outside this source audit.
- A formal third-party dependency CVE scan was not executed.
- CVE status can change after report generation and should be rechecked before deployment.
