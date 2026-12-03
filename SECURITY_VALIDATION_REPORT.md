# ScamLens_AI Security Validation Report

## Scope

Reviewed authentication, authorization, password storage, sessions, SQLite SQL,
ownership checks, logs, environment variables, HTML rendering, Docker/TLS, demo mode,
and error behavior.

## Security controls

- Salted scrypt password hashes.
- Unique case-insensitive email constraint.
- Parameterized SQLite operations.
- Foreign-key enforcement.
- 12-hour opaque hashed server sessions.
- Failed-login throttling.
- Candidate and company owner checks.
- Admin role checks.
- Demo administrator credential removed.
- Optional demo mode is Candidate/Company only.
- Centralized logs omit password and session fields.
- Docker container runs as a non-root user.
- Streamlit error details disabled in container configuration.
- `.env` and SQLite files excluded from Git.

## Dependency validation

`pip check` passed. It is not a vulnerability advisory database; an external CVE
scanner was not available or verified in this Phase 6 environment.

## Remaining production controls

- Terminate TLS through a trusted reverse proxy or cloud load balancer.
- Store real secrets in the deployment platform's secret manager.
- Restrict log, backup, and SQLite filesystem permissions.
- Restrict Docker to one application instance with private persistent `/app/data`.
- Run a target-deployment browser/auth role test.
