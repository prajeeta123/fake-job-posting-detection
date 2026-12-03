# ScamLens_AI Environment Configuration

## Required first-start administrator variables

| Variable | Description |
|---|---|
| `SCAMLENS_ADMIN_EMAIL` | Initial administrator email |
| `SCAMLENS_ADMIN_PASSWORD` | Initial password, at least 12 characters |

The password environment variable is removed by the application after provisioning.
The account is initialized only once in the configured database.

## Optional variables

| Variable | Default | Description |
|---|---|---|
| `SCAMLENS_AUTH_DB` | `data/scamlens_auth.sqlite3` | SQLite database path |
| `SCAMLENS_DEMO_MODE` | `false` | Enables opt-in Candidate/Company demo accounts only |
| `SCAMLENS_LOG_LEVEL` | `INFO` | Logging level |
| `SCAMLENS_LOG_DIR` | unset | Optional private log directory |

## Local example

Copy `.env.example` to a local untracked environment file and replace the placeholder
administrator values. `.env` and `.env.*` are ignored by Git except for `.env.example`.

Never set demo mode in production. Never place real passwords in Docker build
arguments or committed configuration.
