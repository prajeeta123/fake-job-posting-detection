# ScamLens_AI Troubleshooting Guide

## App does not start

1. Confirm Python 3.12 or a compatible supported environment.
2. Install `requirements.txt`.
3. Confirm the frozen model files exist under `models/final_candidate/`.
4. Run `streamlit run app.py`.
5. Inspect startup logs in the console or `SCAMLENS_LOG_DIR`.

## Database initialization fails

1. Confirm the database parent directory is writable.
2. Confirm `SCAMLENS_AUTH_DB` is a valid SQLite file path.
3. Run `validate_database()` against the configured path.
4. Restore a validated backup if integrity fails.
5. Do not delete the database to "repair" account or history data.

## Model loading fails

1. Confirm all three final-candidate files exist.
2. Confirm scikit-learn and NumPy versions are compatible.
3. Do not retrain or replace the frozen model during deployment.
4. Restore the model artifacts from source control or the release package.

## Health endpoint fails

1. Confirm port 8501 is listening.
2. Confirm the host process or container is not exited.
3. Open `/_stcore/health`.
4. Inspect application startup logs for database or artifact errors.

## SQLite record appears missing

1. Confirm the container has mounted `/app/data` persistently.
2. Confirm `SCAMLENS_AUTH_DB` points to the mounted file.
3. Confirm no second container is using the same database.
4. Restore a validated backup if data was lost by an ephemeral filesystem.
