# ScamLens_AI — Fake Job Posting Detection

A professional Streamlit cybersecurity dashboard for detecting potentially fraudulent online job postings using a frozen text-only TF-IDF Linear SVM with sigmoid calibration. The interface provides secure role-based accounts, multiple detection modes, rule-based warning indicators, private account history, model insights, and local-only inference.

## 1. Project overview

This academic project combines posting text, structured job details, and manually engineered indicators to estimate whether an online job posting resembles fraudulent examples in its training data. The Streamlit application runs the saved model locally.

## 2. Problem statement

Online recruitment scams can imitate legitimate job advertisements. Reviewing every posting manually is difficult, while simple keyword rules can miss new wording or flag harmless phrases. This project explores a hybrid model that combines text and structured signals to support an initial review.

## 3. Objectives

- Inspect and preprocess job-posting data.
- Compare text-only baseline classifiers with models using text, metadata, and engineered indicators.
- Evaluate results with metrics suited to an imbalanced binary classification problem.
- Provide a local interface that presents a risk estimate and detected indicators.
- Use model explanations to explore learned feature associations.

## 4. Dataset description

The project includes `data/raw/DataSet.zip`, containing the dataset of 17,880 postings and 18 columns. It contains five text fields (`title`, `company_profile`, `description`, `requirements`, and `benefits`), job metadata, three binary posting fields, the `fraudulent` target (`t` for fraudulent and `f` for legitimate), and `in_balanced_dataset`. The latter is excluded from model features. The bundled copy replaces one email-shaped value in a job title with `redacted@example.invalid`; preprocessing still converts that value to the same `EMAIL` token.

The inspection found 17,014 legitimate and 866 fraudulent raw rows. Removing 235 exact duplicate rows leaves 17,645 rows: 16,787 legitimate and 858 fraudulent. Optional fields have missing values; the fitted pipeline handles them. The source CSV is bundled in a compressed ZIP; the 83.9 MB processed CSV is stored with Git LFS. The dataset source is listed as CC0 on [Kaggle](https://www.kaggle.com/datasets/amruthjithrajvr/recruitment-scam). See [the dataset report](report/06_dataset_description.md) and [the cited dataset paper](https://doi.org/10.3390/fi9010006) for context and attribution.

## 5. Technologies used

- Python, pandas, NumPy, SciPy
- scikit-learn and XGBoost
- TF-IDF, one-hot encoded metadata, and scaled engineered features
- Matplotlib, Seaborn, and SHAP
- Joblib, Jupyter, IPython, and Streamlit

## 6. Project workflow

1. `notebooks/01_dataset_inspection.ipynb` inspects the dataset and label distribution.
2. `notebooks/02_preprocessing_and_features.ipynb` cleans text and creates engineered features.
3. `notebooks/03_baseline_models.ipynb` compares text-only classifiers.
4. `notebooks/04_hybrid_model.ipynb` compares hybrid classifiers and selects a model using training-only validation.
5. `notebooks/06_model_verification.ipynb` evaluates the saved model on the held-out test partition.
6. `notebooks/07_error_analysis.ipynb` reviews errors; `notebooks/08_threshold_optimization.ipynb` selects a threshold on training-only validation; and `notebooks/09_explainability.ipynb` explores SHAP explanations.
7. `src/fit_app_calibrator.py` fits the calibrated app pipeline using training data only.
8. `app.py` accepts a posting, creates its input features, and displays the model-based estimate.

The held-out test partition is reserved for final evaluation. It is not used for model selection, calibration, or threshold selection.

## 7. System architecture

```text
Posting text
            |
            v
Canonical text cleanup
            |
            v
Saved text-only pipeline: TF-IDF + sigmoid-calibrated Linear SVM
            |
            v
Estimated fraud risk -> validation-selected threshold -> Streamlit result
```

The app loads `models/final_candidate/text_only_linear_svm_sigmoid_calibrated.joblib`, `models/final_candidate/threshold_config.json`, and `models/final_candidate/model_metadata.json`. Rule-based warning indicators are separate and do not alter the ML probability.

## 8. Folder structure

```text
fake-job-detector/
├── app.py
├── frontend/
│   ├── ui.py
│   ├── components.py
│   ├── dashboard.py
│   ├── pages.py
│   └── styles.css
├── assets/
│   └── logo/
│       ├── scamlens_logo.svg
│       └── scamlens_icon.svg
├── .streamlit/
│   └── config.toml
├── data/
│   ├── raw/
│   │   └── DataSet.zip      # Sanitized source dataset archive
│   └── processed/
│       └── processed_job_postings.csv  # Stored with Git LFS
├── models/                  # Saved models and JSON metadata/configuration
├── notebooks/               # Inspection, preprocessing, modeling, and analysis
├── report/                  # Project chapters, metrics, charts, and analysis
├── src/                     # Model calibration script
├── tests/                   # Streamlit input scenarios
├── .gitattributes           # Git LFS rule for the processed dataset
├── .gitignore
├── README.md
└── requirements.txt
```

## 9. Installation instructions

Create a GitHub repository named `fake-job-posting-detection`, then replace `<repository-url>` below with its HTTPS URL.

### Windows Command Prompt

```powershell
git lfs install
git clone <repository-url>
cd fake-job-posting-detection
git lfs pull
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

In Windows PowerShell, activate the environment with `.\venv\Scripts\Activate.ps1`.

### Linux/macOS

```bash
git lfs install
git clone <repository-url>
cd fake-job-posting-detection
git lfs pull
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Install [Git LFS](https://git-lfs.com/) first if the `git lfs` command is unavailable. `git lfs pull` downloads the processed CSV tracked outside ordinary Git history.

The saved model was verified in the current Python 3.14 environment. Use a recent Python version supported by the listed packages. Loading scikit-learn models across incompatible scikit-learn versions is not guaranteed; if deserialization fails, recreate the environment with a compatible scikit-learn version or regenerate the model from the notebooks.

## 10. How to run the Streamlit application

From the repository root, with the virtual environment active:

```bash
streamlit run app.py
```

The app needs the three frozen files under `models/final_candidate/`. Enter at least one posting detail and select **Analyze posting**. The app displays an estimated fraud risk, the active threshold and mode, separate warning indicators, and safety suggestions.

## 11. Account sign-in and roles

The first screen is the Streamlit sign-in view. Candidate and Company users can register there; Admin registration is disabled. Selecting Admin on the sign-in form does not grant access: every login checks the selected role against the role stored for that email in the SQLite account database.

This single-script Streamlit app does not define a custom `/signin` URL. Sign-in is the app's root view until an authenticated account session is established. The SQLite file defaults to `data/scamlens_auth.sqlite3`; deployments may set `SCAMLENS_AUTH_DB` to choose another local database path.

Passwords are stored as salted scrypt hashes. The app stores only a random, revocable session token in Streamlit session state and verifies it against the active SQLite account on each rerun. Sessions expire after 12 hours. The existing database at `data/scamlens_auth.sqlite3` is retained and upgraded in place with additive, versioned schema migrations; existing account and analysis records are preserved. The database is ignored by Git.

Analysis history stores the submitted posting fields, exact prediction probability and label, selected mode and threshold, warning indicators, model identifier, and timestamp. This can include the full job description and contact details entered in the form. Inference and storage remain local; no job text is sent to an external AI service. Each signed-in user can only retrieve or clear their own analysis and chatbot history. Admin pages show aggregate analysis statistics and account information, not private posting text. Candidate profile information is limited to account name/email. Company accounts store basic and extended company profile fields and own `job_listings` records.

Candidates can search, filter, sort, and page through **My Analysis History**, open the original stored prediction details, bookmark reports in **Saved Reports**, and download a multipage PDF. Report details and exports use the saved analysis record; they do not rerun the model. Bookmarks are owner-scoped and cascade with their analysis if the candidate explicitly clears history.

The scripted Candidate assistant stores the question and its response in that Candidate's account-scoped history, limited to the latest 20 exchanges. **Clear chat** deletes the saved exchanges. Do not enter passwords, one-time codes, or banking details.

The SQLite schema is maintained by `utils/auth_service.py`:

- `users`: unique email, salted password hash, role/status, account and company profile fields, registration/update times, and last login.
- `auth_sessions`: hashed revocable tokens with creation and expiration timestamps.
- `analyses`: account-owned prediction results, threshold/mode, model identifier, warning indicators, timestamps, and JSON-encoded submitted form fields.
- `analysis_bookmarks`: candidate-owned bookmarks with a unique user/analysis pair and a composite foreign key enforcing analysis ownership.
- `chat_messages`: account-owned scripted question/response exchanges with timestamps.
- `schema_migrations`: applied schema version history.

Candidate profile fields remain account-level. Company profile details are additive fields on `users`, while company-created jobs are stored in the separate `job_listings` table with a `company_id` foreign key.

### Database backup and restore

Create a consistent SQLite snapshot while the app is running with the SQLite online-backup API:

```powershell
python -c "from utils.auth_service import create_database_backup; print(create_database_backup())"
```

The snapshot is saved under the ignored `backups/` directory. If `SCAMLENS_AUTH_DB` points to a different file, set that environment variable before running the command. Keep backups private because they contain password hashes, account records, posting details, and chat history. To restore, stop Streamlit, preserve a copy of the current database, then copy the chosen snapshot over the configured database file and restart the app. Do not delete the database to apply updates; startup migrations are additive.

### Initialize the first administrator

Before the first app start, set `SCAMLENS_ADMIN_EMAIL` and `SCAMLENS_ADMIN_PASSWORD` in the process environment. For PowerShell, the following prompts for the password without echoing it:

```powershell
$env:SCAMLENS_ADMIN_EMAIL = Read-Host "Administrator email"
$securePassword = Read-Host "Initial administrator password" -AsSecureString
$env:SCAMLENS_ADMIN_PASSWORD = [System.Net.NetworkCredential]::new("", $securePassword).Password
streamlit run app.py
Remove-Item Env:SCAMLENS_ADMIN_PASSWORD
```

Use a unique password of at least 12 characters. On startup, the app creates an administrator only if the database has no admin account. Later restarts do not create duplicate administrators. Remove the password environment variable after provisioning; the email may remain configured. If the account database is lost, provision a new admin through the same environment setup.

Candidate and Company accounts can be created through **Create account**. Company accounts include a basic company profile. Admins can review accounts and deactivate or reactivate them; deactivation revokes the account's active sessions. Company registration does not imply that ScamLens_AI has verified the company.

### Optional local demo accounts

Demo access is disabled by default. To enable it for a local development session or college demonstration, set `SCAMLENS_DEMO_MODE=true` in the same process environment before starting the app:

```powershell
$env:SCAMLENS_DEMO_MODE = "true"
streamlit run app.py
```

With demo mode enabled, the sign-in page shows Candidate, Company, and Admin autofill buttons. They fill the normal sign-in form; selecting a demo still requires the standard password and database-role authentication. Missing demo accounts are initialized once in the configured SQLite database with salted scrypt password hashes. Existing accounts at those email addresses are left unchanged. Demo email addresses are rejected by the authentication service when demo mode is off, including if their records remain in the database. The fixed demo credentials are intentionally suitable only for local development and college demonstrations. Never enable demo mode or use these accounts in production. To disable demo access, remove the environment variable or set it to `false`; the app will hide the buttons and will not initialize demo accounts.

## 12. Dashboard layout and scrolling

The page header stays in normal document flow with sticky positioning, so the content below it begins at the header's natural height and needs no hard-coded offset. The main content shell has automatic height and overflow, allowing forms and cards to extend the page and scroll naturally. The Streamlit sidebar remains pinned without an extra nested viewport scrollbar.

## 13. How to reproduce the model

The source dataset archive is included at `data/raw/DataSet.zip`. Use the existing preprocessing and phase scripts for historical study only; the final app must load the frozen candidate under `models/final_candidate/`. The app and frozen artifacts must not be retrained or recalibrated during normal use.

## 14. Model evaluation metrics

The project reports accuracy, fraud precision, fraud recall, fraud F1, ROC-AUC, PR-AUC, and confusion matrices. PR-AUC and class-specific precision/recall are useful alongside accuracy because fraudulent examples are a small share of this dataset.

## 15. Results summary

The frozen text-only sigmoid-calibrated Linear SVM was selected using the Phase 2 validation partition.

Final untouched-test metrics:

| Mode | Threshold | Precision | Recall | F1 | PR-AUC | ROC-AUC |
|---|---:|---:|---:|---:|---:|---:|
| Precision focused | 0.558 | 97.56% | 62.50% | 76.19% | 86.56% | 96.77% |
| Balanced | 0.500 | 97.70% | 66.41% | 79.07% | 86.56% | 96.77% |
| High recall | 0.157 | 80.62% | 81.25% | 80.93% | 86.56% | 96.77% |

The precision-focused and balanced test points do not maintain 80% recall. The high-recall test point does.

## 16. Explainability

The SHAP notebook explains sampled model outputs and summarizes feature contributions. For the calibrated Linear SVM, the reported SHAP values describe contributions to the underlying SVM decision margin, not percentage points of calibrated probability. Feature associations are not causes and do not establish that an individual posting is fraudulent or legitimate. See [the explainability report](report/explainability_report.md).

## 17. Limitations

- The data is imbalanced and may not represent current postings, all locations, industries, languages, or hiring practices.
- False positives and false negatives are possible.
- Handwritten indicators are pattern-based and can miss variants or flag harmless context. Remote work and entry-level language are not inherently suspicious.
- A model explanation describes learned associations, not proof or causality.
- Dataset metrics describe the documented split and are not a guarantee of performance on new postings.

## 18. Future scope

- Evaluate on newer, independently sourced postings and monitor performance over time.
- Assess performance across relevant industries, locations, and groups.
- Review indicator patterns with human feedback and expand language coverage.
- Document model versions, privacy-conscious feedback, and retraining procedures.

## 19. Disclaimer

**The prediction is a model-based risk estimate and not a final decision.** It does not verify an employer or prove that a posting is fraudulent or legitimate. Independently confirm job openings through trusted employer channels. Do not pay fees to obtain a job, and protect personal, identity, and financial information.

## 20. References

- Vidros, S., Kolias, C., Kambourakis, G., & Akoglu, L. (2017). “Automatic detection of online recruitment frauds: Characteristics, methods, and a public dataset.” *Future Internet*, 9(1), 6. [https://doi.org/10.3390/fi9010006](https://doi.org/10.3390/fi9010006).
- Additional literature and project-specific sources are listed in [report/13_references.md](report/13_references.md).
- Project metrics and dataset details are documented in the files under `report/`.

## 21. Phase 4 application integration

The application now includes Company account management and job listings:

- Company overview with live listing totals.
- Editable company profile.
- Job posting creation and validation.
- Job search, filtering, status management, editing, closing, and safe deletion.
- Job analytics based on database records.
- Candidate-owned analysis history and saved reports remain separated from company accounts.
- Applications are not claimed unless an application system exists; the current interface
  explicitly identifies application tracking as unavailable.

## 22. Deployment

Use Python 3.12 and the pinned dependencies in `requirements.txt`.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

The health endpoint is `/_stcore/health`. For container deployment:

```powershell
docker build -t scamlens-ai .
docker run --rm -p 8501:8501 scamlens-ai
```

See [Deployment Guide](docs/DEPLOYMENT_GUIDE.md).

SQLite is the current local database. It is suitable for local or demonstrator
deployment, but the filesystem may not survive Streamlit Community Cloud or container
redeployment. Use persistent storage or migrate to a persistent database service before
relying on deployed account data.

## 23. Documentation

- [User Manual](docs/USER_MANUAL.md)
- [Demonstration Script](docs/DEMO_SCRIPT.md)
- [Viva Question Bank](docs/VIVA_QUESTIONS.md)
- [Deployment Guide](docs/DEPLOYMENT_GUIDE.md)
- [System Architecture](docs/architecture/SYSTEM_ARCHITECTURE.md)
- [Workflow Diagrams](docs/architecture/WORKFLOWS.md)
- [Final Project Report](docs/FINAL_PROJECT_REPORT.md)
- [Phase 5 Audit](PHASE5_AUDIT_REPORT.md)
- [Phase 5 Tests](PHASE5_TEST_REPORT.md)
- [Phase 5 Security](PHASE5_SECURITY_REPORT.md)

The application uses the frozen sigmoid-calibrated text-only TF-IDF Linear SVM:

`models/final_candidate/text_only_linear_svm_sigmoid_calibrated.joblib`

The frozen model SHA-256 is:

`27c1673eabb09bebab9be45bf999e6c2ac8a89b80776a0c9ee2398aadcef5212`

The app verifies this checksum and the threshold/model metadata before loading. It does not use the older hybrid production model.

### Detection modes

| Mode | Threshold | Validation precision | Validation recall | Test precision | Test recall |
|---|---:|---:|---:|---:|---:|
| Precision focused | 0.558 | 96.33% | 81.40% | 97.56% | 62.50% |
| Balanced | 0.500 | 95.61% | 84.50% | 97.70% | 66.41% |
| High recall | 0.157 | 74.52% | 90.70% | 80.62% | 81.25% |

High recall is the default. Validation and test metrics describe the fixed academic dataset partition; they are not guarantees of real-world performance.

### Text input

The model accepts one `combined_text` DataFrame column produced by `src/app_services.py` and `src/preprocessing.py`. Company name is prepended to company profile text when supplied. The app does not invent or pass hybrid metadata fields to the text-only model.

### Privacy

Inference runs locally in the Streamlit process. Submitted posting fields are persisted in the local SQLite database for account history and are not sent to an external AI service. Database queries scope analysis and chat history to the signed-in account; admin analytics use aggregate data without exposing posting text. Rule-based warning indicators are separate and do not alter ML probability.

### Run the app

```powershell
cd "D:\Prajeeta\major project vscode\fake-job-detector"
venv\Scripts\Activate.ps1
streamlit run app.py
```

## 22. Author information

- **Author:** Prajeeta Pathare
- **Institution / department:** MITAOE
- **Course / supervisor:** Mrs.Gauri Thithe
- **Contact:** [Your preferred public contact]
