# ScamLens_AI Docker Deployment Guide

## What the image contains

The Docker image contains:

- Python 3.12 slim runtime.
- Pinned Python dependencies.
- Streamlit application entry point `app.py`.
- Frontend and backend source modules.
- Frozen model files under `models/final_candidate/`.
- Required logo assets under `assets/logo/`.

The image intentionally does not contain:

- `.env` files.
- SQLite production databases.
- Logs or backups.
- Git metadata.
- Virtual environments or cache directories.

## Build

```powershell
docker build -t scamlens-ai .
```

Docker is not available on every host. The repository currently does not claim
that an image was built unless the build command has been executed successfully.

## Run with persistent SQLite

```powershell
docker volume create scamlens-data
docker run --rm -p 8501:8501 `
  -v scamlens-data:/app/data `
  -e SCAMLENS_ADMIN_EMAIL="admin@example.test" `
  -e SCAMLENS_ADMIN_PASSWORD="replace-with-a-long-unique-password" `
  -e SCAMLENS_AUTH_DB="/app/data/scamlens_auth.sqlite3" `
  -e SCAMLENS_DEMO_MODE="false" `
  scamlens-ai
```

The container uses a non-root `scamlens` account. The volume must remain private
and should not be shared between multiple replicas.

## Health check

```text
http://host:8501/_stcore/health
```

Expected response: `ok`.

## TLS and secrets

The container listener is HTTP internally. Place TLS termination in front of it
using a trusted reverse proxy or cloud load balancer. Store administrator
credentials and environment values in the platform secret manager, not in Docker
build arguments or source control.

## SQLite constraints

Run one application instance with one mounted SQLite database. Do not mount the
same SQLite file, WAL, or SHM files across independent replicas. For horizontal
scaling, migrate to a managed persistent database after preserving and validating
all existing records.
