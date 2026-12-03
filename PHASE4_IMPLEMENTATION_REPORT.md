# ScamLens_AI Phase 4 Database Implementation Report

## Database technology

The project uses SQLite. Existing schema, migrations, account storage, sessions,
prediction history, chat, bookmarks, and job listings remain in the existing
`auth_service.py` implementation.

No PostgreSQL or second database was introduced.

## Improvements implemented

- Added schema migration 5.
- Enabled WAL journal mode for database initialization.
- Enabled normal synchronous mode.
- Added role/status and analysis prediction indexes.
- Added session-expiry and login-attempt indexes.
- Added job status/category indexes.
- Added database integrity and foreign-key health validation.
- Added validated online backup checks.
- Added validated restore with an optional pre-restore safety snapshot.
- Added stronger analysis-record validation.
- Required active candidate/company account ownership for analysis writes.
- Preserved historical reads for inactive account records.
- Hardened chat reads and clearing by candidate role.
- Prevented profile updates to inactive accounts.

## Persistence verified

- User registration survives initialization and login.
- Predictions persist with their exact probability, label, mode, threshold, and inputs.
- Chat exchanges persist and remain candidate-scoped.
- Application restart and re-authentication retrieve existing account/session data.
- SQLite backup and restore preserve an isolated test account and analysis.

## Ownership verified

- Candidate history queries require the owner ID in predicates.
- Analysis details require owner ID and analysis ID.
- Chat history requires Candidate role and Candidate ID.
- Company and job operations retain company-ID predicates.
- Cross-owner database reads return no record or empty candidate history.

## Security and constraints

- SQL statements remain parameterized.
- Foreign keys are enabled per connection.
- Passwords use salted scrypt.
- Session storage uses SHA-256 token digests.
- Transactions commit or roll back through the shared connection context.
- Backup and restore validate integrity and foreign keys.

## Testing

- Targeted database/company suite: 23 passed.
- Complete pytest suite: 70 passed.
- `pip check`: passed.
- Live database migration: schema 5.
- Live integrity: `ok`.
- Live foreign-key violations: 0.
- Live missing required tables: 0.

## Remaining deployment limitation

SQLite remains appropriate for local and persistent-volume deployments. It may not
survive an ephemeral hosted filesystem and may not support multiple application
instances with confidence. Managed PostgreSQL should be considered only for a host
that requires shared durable storage and horizontal scaling.
