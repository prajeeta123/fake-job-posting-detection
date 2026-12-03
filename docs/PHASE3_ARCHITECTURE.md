# ScamLens_AI Phase 3 Architecture

## Layers

- **Presentation:** Streamlit modules under `frontend/`.
- **Application entry and routing:** `app.py`.
- **ML integration:** `src/app_services.py` and frozen artifacts under `models/final_candidate/`.
- **Chatbot behavior:** `src/assistant.py`.
- **Authentication and persistence:** `utils/auth_service.py`.
- **PDF rendering:** `utils/report_pdf.py`.
- **Tests:** `tests/`.

## Separation rules

- UI modules must not contain ML threshold or inference logic.
- ML modules must not write to SQLite or UI session state.
- Authentication and account operations must stay in `utils/auth_service.py`.
- Role access must be checked from the resolved account record in `app.py` and again in
  services when operating on private records.
- Historical report pages must render stored fields only.
- No external AI service is used.

## Future database integration

The existing service API is a suitable boundary for a managed database migration.
Introduce a repository interface behind the current function names, migrate SQLite records
with an explicit backup, preserve foreign keys and unique constraints, and keep Streamlit
modules calling service functions rather than SQL directly.
