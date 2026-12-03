# Phase 5 Test Report

## Executed suite

Command:

```powershell
$env:PYTHONPATH='.;src'
python -m unittest discover -s tests
```

Result: **61 tests passed**, 0 failures.

## Focused security tests

- Authentication and company service tests: **21 tests passed**.
- Python source compilation completed successfully.
- `pip check`: no broken requirements.

## Coverage areas

- Password hashing and password-hash privacy.
- Registration duplicate protection.
- Unique email constraints.
- Session creation, lookup, expiration, and logout.
- Candidate and company account-role isolation.
- Candidate history filters, pagination, ownership, bookmarks, and PDF records.
- Company profile validation and ownership.
- Job creation, idempotency, filtering, updates, status transitions, closing, and deletion.
- Cross-company record denial.
- Closed-job reopen denial.
- Admin authorization and user-management logic.
- Database migration preservation.
- Foreign-key integrity.
- ML input preprocessing and mock prediction behavior.
- PDF generation.
- Streamlit role routing in English and Hindi.
- Existing candidate, company, and admin workflows.

## Login throttling verification

The new test verifies that 10 failed attempts block a subsequent correct login for 15 minutes and records no duplicate password data.

## ML verification

Existing frozen-model and application integration tests passed. No model, threshold, feature preprocessing, or classification behavior was changed during Phase 5.

## Live startup verification

Python compilation passed. The application was previously verified at `streamlit run app.py`; startup should remain:

```powershell
streamlit run app.py
```

## Not executed

- External CVE advisory scan.
- Real-browser desktop/mobile screenshots.
- Native download-event verification in a browser.
- Production HTTPS/deployment-header review.
