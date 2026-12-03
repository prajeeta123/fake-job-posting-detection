# ScamLens_AI Final System Test Report

## Test commands

```powershell
$env:PYTHONPATH='.;src'
python -m pytest -q
python -m compileall -q app.py frontend src utils tests
python -m pip check
python -c "from utils import auth_service; print(auth_service.validate_database())"
streamlit run app.py
```

## Results

| Check | Result |
|---|---|
| pytest | 70 passed |
| Python compilation | Passed |
| pip check | Passed |
| Frozen model load | Passed |
| SQLite schema | 5 |
| SQLite integrity | `ok` |
| Foreign-key violations | 0 |
| Streamlit health | 200 OK previously verified |
| Docker build | Not run; Docker unavailable |
| Live cloud deployment | Not performed |
| Browser full role journey | Partial/target-host manual work remains |

## Database tests

Temporary test databases cover:

- Registration and login persistence.
- Duplicate email rejection.
- Prediction storage and isolation.
- Chat persistence and clearing.
- Cross-owner report denial.
- Backup validation.
- Restore validation.
- Transaction rollback.
- Legacy migration preservation.
- Foreign-key constraints.
