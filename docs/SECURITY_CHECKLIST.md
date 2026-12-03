# ScamLens_AI Security Checklist

## Authentication

- [x] Passwords require at least 12 characters.
- [x] Passwords are stored as salted scrypt hashes.
- [x] Login uses active status and selected-role validation.
- [x] Failed login attempts are throttled.
- [x] Sessions use opaque tokens and hashed server storage.
- [x] Logout revokes the server-side token.
- [ ] Public HTTPS/TLS is configured at the hosting platform.

## Authorization

- [x] Candidate pages resolve against Candidate role.
- [x] Company pages resolve against Company role.
- [x] Admin pages resolve against Admin role.
- [x] Candidate history, chat, and bookmarks use owner predicates.
- [x] Company jobs use company ownership predicates.
- [x] Admin actions require active administrator privileges.

## Database

- [x] SQL statements use bound parameters.
- [x] Foreign keys are enabled per connection.
- [x] Transactions commit/rollback through `_connect()`.
- [x] Password hashes are not displayed in UI or aggregate APIs.
- [x] SQLite backups validate integrity and foreign keys.

## Secrets and configuration

- [x] `.env.example` contains placeholders only.
- [x] `.env` and SQLite files are excluded by Git.
- [x] Administrator password environment variable is removed after provisioning.
- [ ] Production secrets are injected through the target host secret manager.

## Logging

- [x] Centralized application logger avoids password and token fields.
- [x] Database exceptions are logged through existing service logging.
- [ ] Deployments should route container logs to a private managed log sink.
