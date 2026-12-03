# ScamLens_AI reference ZIP integration audit

## Audit scope and method

Compared `C:\Users\user\Downloads\Scam_AI_app.zip` (archive root `Scam_AI/`) with the existing `fake-job-detector` project. ZIP file contents were read directly without extracting into or overwriting the working tree. The project currently has one unrelated pre-existing change: `notebooks/03_baseline_models.ipynb` is modified and will be preserved.

The ZIP contains 117 files. The comparison found 24 byte-identical files, 71 differing files, 10 ZIP-only files, and 117 current-only paths (many are the current dataset, ignored auth database, experiment outputs, and pre-audit backups). Several differing files are model reports, metadata, thresholds, app services, training scripts, notebooks, assets, and styling. This is not a safe whole-project replacement.

## Architecture comparison

| Area | Current project | Reference ZIP | Integration decision |
|---|---|---|---|
| Entry point and routing | Root `app.py`, Streamlit, role-verified auth lookup, explicit route dispatch | Same basic shape, imports new assistant/guidance/i18n/theme modules | Preserve current entry point and auth boundary; add limited dispatch branches |
| Authentication and roles | Existing SQLite auth service, candidate/company/admin roles, registration, login, profile and role-scoped pages | Similar flows, but auth/landing implementation differs | Keep current auth service and callbacks; translate UI around stable stored values |
| Job analysis and result | Current frozen artifact loader, validation, model input pipeline, three mode thresholds, rule indicators, persisted account history | Broadly similar, but `app_services.py`, metadata, thresholds and other model files differ | Keep current forms, model pipeline, results and all production artifacts untouched |
| Public landing | Existing branded, responsive SaaS landing with role actions routed to current auth flow | Reworked landing page, also built on current product structure | Retain current landing structure; localize copy/actions and improve its use of existing responsive styles |
| Dashboards and pages | Candidate, company and admin workspaces, analytics, history, safety, profile and admin tools | Similar pages with widespread differences | Preserve current page bodies and role permissions; centralize translation at render level where practical |
| Theme | Dark custom brand in `.streamlit/config.toml` and `frontend/styles.css` | Adds `styles_light.css` and JS-based theme synchronization | Prefer Streamlit's built-in dual light/dark theme and CSS media/variable support; avoid polling custom JS if built-in appearance selection suffices |
| Tests | Existing auth, landing, inputs, service and data tests | Includes `tests/test_new_features.py` | Add focused tests adapted to current architecture and fixture behavior; do not copy assumptions blindly |

## Feature comparison and gaps

| Requested/reference feature | Current status | Gap and planned integration |
|---|---|---|
| English/Hindi selector on public, auth and signed-in pages | Missing | Add centralized `frontend/i18n.py`, Hindi map and selectors. Keep English as default and fall back to English for missing strings. Apply labels at render time while retaining stable internal values/keys so language changes do not change analysis inputs or scores. |
| Translated navigation, forms, dashboards, warnings and results | Missing | Translate shared navigation and page-facing copy, including input option labels with stable underlying values. Translate returned prediction labels for display only; persistence and model inputs stay English. |
| Hindi/Hinglish model limitation | Missing | Display a clear notice that the model was trained on English job postings and Hindi/Hinglish predictions are not reliable. Do not translate or preprocess model input as part of this work. |
| Candidate safety assistant | Missing | Add ZIP's local keyword/scripted assistant, adapt latest-result context to current `latest_analysis` schema, use thresholds from the current result, cap session history, offer suggested questions, and clear chat on logout. Keep assistant candidate-only. |
| Cybercrime and sensitive-information advice | Partial | Current safety center covers basic warnings; assistant adds OTP/bank-data guidance, payment response, evidence preservation, and Indian 1930 / cybercrime.gov.in information. Include non-India fallback and avoid asserting guaranteed recovery. |
| Company guidance/domain comparison | Missing | ZIP-only offline domain comparison and guidance page are useful supplementary improvements. Add scoped routes for candidate/company with no network lookup or storage and explicit warning that a match is not verification. |
| Landing page sections/actions/responsive layout | Mostly present | Current page already includes hero, features, workflow, roles, safety advice, footer and working existing-auth actions. Localize and verify it instead of replacing the page. |
| Light/dark/system appearance | Partial | Dark-only custom styling currently. Enable Streamlit's native Light/Dark appearance toggle through dual theme config; let system preference select the initial appearance per Streamlit's built-in behavior. Adapt CSS custom properties for both appearances. |
| Additional ZIP improvements | Mixed | Added company-domain checking and richer scripted safety content are missing. ZIP's bilingual assistant prompts, no-network boundary and user-session-only chat are also missing. The ZIP's route change exposes Assistant/Guidance to companies too, which will not be copied. |

## ZIP-only files and reuse decision

| ZIP-only file | Decision |
|---|---|
| `frontend/i18n.py` | Reuse concept, fix language selector/state handling, and add translations without relabeling stored widget values. |
| `frontend/translations_hi.py` | Reuse as the starting Hindi dictionary; validate interpolation placeholders and add current-project strings. |
| `frontend/assistant_page.py`, `src/assistant.py` | Reuse scripted/local design; adapt routes, result field guards and current threshold data. Remove hardcoded reference thresholds. |
| `frontend/guidance_page.py`, `src/company_guidance.py` | Reuse as an offline supplemental page and pure domain comparator, with careful presentation of uncertainty. |
| `frontend/theme.py`, `frontend/styles_light.css` | Do not blindly copy the custom polling component; use supported native theme config and CSS adaptation after checking installed Streamlit docs. |
| `tests/test_new_features.py` | Use as a test-plan reference; write/adjust tests to the current app's routes and data. |
| `AI_detect` | Ignore: one-byte ZIP-only stray file, no extension or meaningful implementation. |

## Files that must not be replaced

- `app.py` wholesale, `frontend/auth.py`, `utils/auth_service.py`, current role page definitions, and current page/business logic.
- `src/app_services.py`, `models/final_candidate/text_only_linear_svm_sigmoid_calibrated.joblib`, current model metadata, all threshold JSON, legacy model artifacts, datasets and experiment outputs.
- Existing role permissions and candidate/company/admin routes.
- `notebooks/03_baseline_models.ipynb`, because it already contains a user change unrelated to this task.

The final candidate model binary is byte-identical in the current project and ZIP, but `models/final_candidate/threshold_config.json`, `model_metadata.json`, and `models/model_threshold.json` are different. Requirements files also differ. Therefore, no ZIP model/threshold/report/training changes or dependency changes will be applied unless an implementation need is established and validated.

## Integration risks and mitigations

1. **Threshold drift:** the ZIP assistant quotes reference mode cutoffs. The assistant must instead explain the current session result's applied threshold, and avoid quoting static cutoffs.
2. **Widget value churn:** translated labels can alter Streamlit values. Preserve English machine values and widget keys; localize only visible formatting.
3. **Authorization drift:** the ZIP routes Assistant and Guidance to both candidate and company. Assistant is candidate-only per request; guidance is role-aware and scoped. Keep the admin route set unchanged.
4. **Session privacy:** session chat questions must be removed on sign-out and invalid-session cleanup; no chat is written to the auth database or analysis history.
5. **Model-language mismatch:** translated UI must not imply Hindi/Hinglish prediction validity or modify text sent into the current pipeline.
6. **Theme API/version:** use the installed Streamlit version's documented dual-theme support; avoid introducing the ZIP custom component unless native appearance settings cannot provide the requested behavior.
7. **Visual regressions:** translations change text length. Verify nav, landing, forms, result cards, dashboard and narrow viewport behavior in the launched app and adjust responsive styles.

## File modification plan

1. Add `frontend/i18n.py` and `frontend/translations_hi.py`; update `frontend/ui.py`, `frontend/auth.py`, `frontend/landing.py`, `frontend/pages.py`, `frontend/dashboard.py`, and `app.py` for translated interface and notices.
2. Add local assistant logic and view in `src/assistant.py` and `frontend/assistant_page.py`; integrate a candidate-only route and logout clearing.
3. Add pure offline company guidance in `src/company_guidance.py` and `frontend/guidance_page.py`; register appropriate candidate/company routes.
4. Update `.streamlit/config.toml` and `frontend/styles.css` for native light/dark appearance and responsive bilingual layouts. Do not introduce dependencies unless the environment proves one necessary.
5. Add focused regression tests in `tests/test_new_features.py` and update existing assertions only when visible translated labels make that necessary.

## Additional-improvement checklist

- [x] Scripted, non-generative assistant with topic prompts and graceful fallback.
- [x] Assistant explanation based only on the signed-in candidate's latest in-session result.
- [x] Payment, OTP/sensitive-data, suspicious-channel, evidence-preservation and reporting guidance.
- [x] India cybercrime helpline/site plus general local-reporting fallback.
- [x] Assistant chat retained only for the session and cleared at logout.
- [x] Offline email-domain/site comparison; no network requests or saving entered domains.
- [x] Company posting and candidate verification checklists.
- [x] Clear language limitation around English-trained model, shown on landing and analysis pages.
- [x] Native dual appearance theme configuration, using Streamlit's appearance settings.
- [x] Existing responsive landing, auth and dashboard layouts continue to render with Hindi labels.

## Implementation and verification results

- Added English/Hindi language selection on the landing page, auth view and signed-in navigation. The selector retains the choice across routes, unknown translations fall back to English, and option presentation uses stable English values to preserve form state and model inputs.
- Added a candidate-only scripted assistant. It uses only the current candidate session's latest result, displays the applied threshold from that result, avoids hardcoded ZIP cutoffs, and loses its chat history at sign-out.
- Added role-aware employer/posting guidance and an offline email-domain comparator. It makes no network lookups and labels a matching domain as a weak signal rather than verification.
- Added light and dark Streamlit theme variants and theme-aware CSS aliases. Users can select Light, Dark or System from Streamlit's appearance menu.
- Kept the current entry point, SQLite auth service, role checks, job-analysis pipeline, production model and threshold artifacts. No dependency was added.

**Verification performed:**

- `python -m compileall -q app.py frontend src tests` — passed.
- `python -m unittest discover -s tests -v` — 31 tests passed.
- Five pytest-style functions in `tests/test_app_inputs.py` were invoked directly using the project interpreter because `pytest` is not installed in the project environment — all five passed.
- The nine added feature tests include every candidate/company/admin page rendering in both languages, candidate form/result preservation on language switch, chat cleanup at sign-out and company guidance route behavior — passed.
- Streamlit server launched from `app.py`; local health and root requests both returned HTTP 200 (`/_stcore/health`, `/`).
- `.streamlit/config.toml` parsed successfully and contains both light and dark variants. `git diff --check` passed.
- The production model and threshold files were not modified. The final model binary and threshold configuration hashes matched the pre-implementation audit values.

`pytest` could not be run as a command because it is absent from the installed project environment. The suite was run with `unittest`, and the five pytest-style functions were executed directly. Browser-based visual inspection was not performed, consistent with the user's instruction to continue without visual inspection; page-by-page Streamlit `AppTest` rendering was performed instead.

**Audit and implementation status:** complete. The comparison above was recorded before implementation began; implementation followed the scoped plan.
