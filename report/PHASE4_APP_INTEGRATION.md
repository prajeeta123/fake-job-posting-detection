# Phase 4 — Streamlit application integration

## Frozen model verification

The application loads:

- `models/final_candidate/text_only_linear_svm_sigmoid_calibrated.joblib`
- `models/final_candidate/threshold_config.json`
- `models/final_candidate/model_metadata.json`

Before loading, the app verifies SHA-256:

`27c1673eabb09bebab9be45bf999e6c2ac8a89b80776a0c9ee2398aadcef5212`

The app also verifies the calibrated model type, class mapping `[0, 1]`, text-only TF-IDF pipeline, sigmoid calibration metadata, and threshold JSON structure.

## Detection modes

High recall is the default.

| Mode | Threshold | Test precision | Test recall |
|---|---:|---:|---:|
| Precision focused | 0.558 | 97.56% | 62.50% |
| Balanced | 0.500 | 97.70% | 66.41% |
| High recall | 0.157 | 80.62% | 81.25% |

Thresholds are read only from `threshold_config.json`. Missing or invalid thresholds stop the app without a fallback.

## Input and preprocessing

The app accepts:

- Job title
- Company name
- Company profile
- Job description
- Requirements
- Benefits

Company name is prepended to company profile text, but the model still receives only `combined_text`. It uses the canonical preprocessing implementation in `src/preprocessing.py`. HTML, URLs, emails, whitespace, and missing values are normalized consistently.

## Results and warning indicators

The UI displays:

- Potentially fraudulent or Likely legitimate
- Fraud probability
- Detection mode
- Active threshold
- Rule-based warning indicators
- Safety guidance
- Privacy and limitation information

Rule-based indicators do not change the ML probability.

## Privacy

Inference is local in the Streamlit process. The app does not call an external AI service or intentionally store submitted text.

## Testing

Added:

- `tests/test_phase4_app_services.py`
- Expanded Streamlit smoke tests in `tests/test_app_inputs.py`

Verified:

- Empty and partial input
- Text-only DataFrame shape
- HTML, URL, email, and phone preprocessing
- Three threshold values
- Invalid threshold JSON
- Missing threshold files
- Invalid model probability shape
- Checksum mismatch handling
- Warning indicator separation
- High-recall default

## Files modified

- `app.py`
- `README.md`
- `tests/test_app_inputs.py`

## Files created

- `src/app_services.py`
- `tests/test_phase4_app_services.py`
- `report/PHASE4_APP_INTEGRATION.md`

## Commands

```powershell
python -m unittest tests/test_phase4_app_services.py
python tests/test_app_inputs.py
python -m compileall -q app.py src tests
streamlit run app.py
```
