# ScamLens_AI Backup and Recovery

## Database file

The default database is `data/scamlens_auth.sqlite3`. `SCAMLENS_AUTH_DB` can select
another SQLite path.

## Create a backup

```powershell
python -c "from utils.auth_service import create_database_backup; print(create_database_backup())"
```

The function uses SQLite online backup, refuses to overwrite an existing destination,
validates integrity and foreign keys, and writes the final snapshot atomically.

## Validate a backup

```powershell
python -c "from utils.auth_service import validate_database; import sys; print(validate_database(sys.argv[1]))" C:\private\backup.sqlite3
```

## Restore

Stop the application before replacing a live database.

```powershell
python -c "from utils.auth_service import restore_database_backup; print(restore_database_backup(r'C:\private\backup.sqlite3'))"
```

If the destination database exists, `restore_database_backup()` creates a private
pre-restore safety backup first. The function validates the source and restored copy
before replacement.

## Manual fallback

Only if Python restore tooling is unavailable:

1. Stop Streamlit.
2. Copy the current database to a private pre-recovery location.
3. Copy the chosen snapshot over `data/scamlens_auth.sqlite3` or `SCAMLENS_AUTH_DB`.
4. Start the app.
5. Call `validate_database()` and verify an account, analysis, and chat record.

## Retention

Backups contain password hashes, account records, private posting inputs, chat exchanges,
and job listings. Keep them outside source control and restrict filesystem permissions.
