# ScamLens_AI Deployment Guide

## Recommended platform

The recommended hosted option is **Streamlit Community Cloud** for a demonstration or
submission build because it executes Streamlit applications directly from a GitHub
repository. Use a container platform with persistent storage for a deployment that
must retain user data.

The application entry point is `app.py`.

## Streamlit Community Cloud

1. Push the repository to GitHub. Do not push `.env`, SQLite databases, logs, or backups.
2. Use Python 3.12 as configured by `.python-version`.
3. In Streamlit Community Cloud, select the repository and set the main file to `app.py`.
4. Add secrets only for the administrator account:
   - `SCAMLENS_ADMIN_EMAIL`
   - `SCAMLENS_ADMIN_PASSWORD`
5. Set `SCAMLENS_DEMO_MODE=false`.
6. Deploy and verify `/_stcore/health`.

Secrets entered in Streamlit Cloud must use TOML syntax:

```toml
SCAMLENS_ADMIN_EMAIL = "admin@example.test"
SCAMLENS_ADMIN_PASSWORD = "replace-with-a-long-unique-password"
SCAMLENS_DEMO_MODE = "false"
```

## SQLite persistence

The current database is `data/scamlens_auth.sqlite3` unless `SCAMLENS_AUTH_DB` overrides
it. Streamlit Community Cloud and many container replacements do not guarantee that
the local filesystem survives redeployment or instance replacement.

For production, use a volume-backed host or migrate the existing SQLite schema to a
persistent database service. Preserve and test existing records before any migration.
SQLite is appropriate for a local or demonstrator deployment only until persistent
storage is configured.

Create a private backup from the running application:

```powershell
python -c "from utils.auth_service import create_database_backup; print(create_database_backup())"
```

The snapshot contains password hashes and private account, posting, and chat data.
Do not upload it to public repositories or logs.

## Docker deployment

```powershell
docker build -t scamlens-ai .
docker run --rm -p 8501:8501 `
  -e SCAMLENS_ADMIN_EMAIL="admin@example.test" `
  -e SCAMLENS_ADMIN_PASSWORD="replace-with-a-long-unique-password" `
  -e SCAMLENS_DEMO_MODE="false" `
  -e SCAMLENS_AUTH_DB="/app/data/scamlens_auth.sqlite3" `
  scamlens-ai
```

For persistent SQLite storage, mount a private volume at a directory represented by
`SCAMLENS_AUTH_DB`, for example:

```powershell
docker volume create scamlens-data
docker run --rm -p 8501:8501 `
  -v scamlens-data:/app/data `
  -e SCAMLENS_AUTH_DB="/app/data/scamlens_auth.sqlite3" `
  -e SCAMLENS_DEMO_MODE="false" `
  scamlens-ai
```

The container runs as a non-root `scamlens` user and includes `/app/models`,
`/app/assets`, and the application source. The Docker host must provide a
private persistent volume for `/app/data` and should terminate TLS through a
trusted reverse proxy or load balancer.

The health endpoint is `http://localhost:8501/_stcore/health`.

## Environment variables

| Variable | Required | Purpose |
|---|---:|---|
| `SCAMLENS_ADMIN_EMAIL` | For first admin provisioning | Administrator email |
| `SCAMLENS_ADMIN_PASSWORD` | For first admin provisioning | Initial administrator password |
| `SCAMLENS_AUTH_DB` | Optional | SQLite database path |
| `SCAMLENS_DEMO_MODE` | Optional | Enables demo credentials only when explicitly `true` |
| `SCAMLENS_LOG_LEVEL` | Optional | `CRITICAL`, `ERROR`, `WARNING`, `INFO`, or `DEBUG` |
| `SCAMLENS_LOG_DIR` | Optional | Private directory for `scamlens.log` |

## Deployment verification

1. Confirm the application starts with `streamlit run app.py`.
2. Confirm the health endpoint responds.
3. Confirm model artifacts load from `models/final_candidate/`.
4. Provision the administrator in the configured database.
5. Test Candidate, Company, and Admin login.
6. Run one prediction and confirm it appears in history.
7. Download a PDF and run an account-isolation check.
8. Verify light/dark themes and 360, 390, 768, 1024, and 1440-pixel layouts.

No live deployment URL or live deployment status should be claimed until these checks
are performed on the target host.
