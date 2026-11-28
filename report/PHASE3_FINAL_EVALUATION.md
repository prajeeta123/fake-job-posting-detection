# Phase 3 — Final Test Evaluation

## Freeze and verification
- The Phase 2 winner was verified as a sigmoid-calibrated text-only TF-IDF Linear SVM.
- The model classes are `[0, 1]` and calibration components are fitted.
- Validation metrics were reproduced before test evaluation.
- The test partition was evaluated exactly once after the frozen model and thresholds were written.

## Threshold provenance
- Precision-focused threshold: 0.558
- Balanced threshold: 0.500
- High-recall threshold: 0.157
- All thresholds were selected from validation data only.

## Validation reproduction
- Precision-focused: precision 96.3303%; recall 81.3953%; F1 88.2353%
- PR-AUC: 93.3765%
- ROC-AUC: 99.1171%
- Brier score: 0.009483

## Final test metrics
### precision_focused
- Accuracy: 98.1111%
- Fraud precision: 97.5610%
- Fraud recall: 62.5000%
- Fraud F1: 76.1905%
- PR-AUC: 86.5571%
- ROC-AUC: 96.7668%
- Brier score: 0.014625
- Confusion matrix: [[2517, 2], [48, 80]]
- TP: 80; TN: 2517; FP: 2; FN: 48

### balanced
- Accuracy: 98.3000%
- Fraud precision: 97.7011%
- Fraud recall: 66.4062%
- Fraud F1: 79.0698%
- PR-AUC: 86.5571%
- ROC-AUC: 96.7668%
- Brier score: 0.014625
- Confusion matrix: [[2517, 2], [43, 85]]
- TP: 85; TN: 2517; FP: 2; FN: 43

### high_recall
- Accuracy: 98.1488%
- Fraud precision: 80.6202%
- Fraud recall: 81.2500%
- Fraud F1: 80.9339%
- PR-AUC: 86.5571%
- ROC-AUC: 96.7668%
- Brier score: 0.014625
- Confusion matrix: [[2494, 25], [24, 104]]
- TP: 104; TN: 2494; FP: 25; FN: 24

## Generalization
The validation and test metrics above should be compared directly. Test results were not used to change thresholds or retrain the model.

| Operating point | Validation precision | Test precision | Validation recall | Test recall | Validation F1 | Test F1 | Validation PR-AUC | Test PR-AUC | Validation Brier | Test Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Precision | 96.3303% | 97.5610% | 81.3953% | 62.5000% | 88.2353% | 76.1905% | 93.3765% | 86.5571% | 0.009483 | 0.014625 |
| Balanced | 95.6140% | 97.7011% | 84.4961% | 66.4062% | 89.7119% | 79.0698% | 93.3765% | 86.5571% | 0.009483 | 0.014625 |
| High recall | 74.5223% | 80.6202% | 90.6977% | 81.2500% | 81.8182% | 80.9339% | 93.3765% | 86.5571% | 0.009483 | 0.014625 |

The precision and balanced points generalize poorly in recall: test recall drops substantially despite strong precision and few false positives. The high-recall point preserves recall near 81% and therefore comes closest to the recall constraint on test data, while accepting 25 false positives.

## Phase 1 and Phase 2 summary
- Phase 1 removed 235 exact duplicate raw rows and created a 70/15/15 duplicate-group split.
- The final test partition contains 2,647 rows and was reserved before model experiments.
- Phase 2 selected a text-only sigmoid-calibrated Linear SVM because it had the strongest validation precision/PR-AUC/F1 candidate results.
- Sigmoid calibration had lower Brier score than isotonic calibration.

## Why text-only won
The text-only candidate outperformed the hybrid baseline on validation: 92.5619% versus 89.5652% balanced precision and 86.8217% versus 79.8449% balanced recall. This suggests metadata and manual indicators did not improve this split and may add noise.

## Industry and category patterns
- Both false positives had missing industry values.
- False negatives were concentrated in missing industry values (12), Hospital & Health Care (5), Accounting (5), and several smaller industry categories.
- This is descriptive only and was not used to alter thresholds or retrain.

## Error analysis
- Precision-mode false positives: {'count': 2, 'missing_company_profile': 1, 'remote_work': 2, 'no_experience': 0, 'fee_or_payment_language': 1, 'short_description': 0}
- Precision-mode false negatives: {'count': 48, 'missing_company_profile': 39, 'remote_work': 3, 'no_experience': 2, 'fee_or_payment_language': 10, 'short_description': 3}

## Artifacts
- Frozen model: `models\final_candidate\text_only_linear_svm_sigmoid_calibrated.joblib`
- Threshold configuration: `models/final_candidate/threshold_config.json`
- Model metadata: `models/final_candidate/model_metadata.json`
- Test metrics: `report/final_test_metrics.json`
- Test predictions: `report/final_test_predictions.csv`

## Limitations
- Results describe the fixed EMSCAD corpus partition, not real-world deployment performance.
- Test error patterns are descriptive and were not used to tune the model.
- `app.py` and production model/threshold files were not modified.

## Commands executed
- `python src/verify_phase1_data.py`
- `python src/run_phase3_final_evaluation.py`
- `python -m compileall -q src/run_phase3_final_evaluation.py`

## Reproducibility
- Random seed: 42
- Split: Phase 1 duplicate-group 70/15/15 partition
- Frozen model SHA-256: `27c1673eabb09bebab9be45bf999e6c2ac8a89b80776a0c9ee2398aadcef5212`
- Python: 3.14.7
- scikit-learn: 1.9.1
