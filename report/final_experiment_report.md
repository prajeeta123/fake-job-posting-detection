# Final model optimization report

## 1. Existing model and audit

The original app model is a sigmoid-calibrated hybrid pipeline with word unigram/bigram TF-IDF, one-hot metadata, scaled engineered indicators, and a balanced LinearSVC classifier. It reports `C=1.0`, 50,000 maximum iterations, tolerance `0.01`, and a balanced class weight.

Audit findings:

- The raw data contains 17,880 rows and the target has 17,014 legitimate and 866 fraudulent postings.
- Removing exact duplicate rows leaves 17,645 rows: 16,787 legitimate and 858 fraudulent.
- Normalized exact combined-text duplicates number 1,920, with no cross-label text conflicts.
- The original random 80/20 split contains 1,113 normalized duplicate-text overlaps between train and test partitions.
- Preprocessing, TF-IDF, encoders, scaling, calibration, and threshold selection must therefore not be interpreted with the original random split as a duplicate-safe test.
- The raw and processed labels and row counts were checked. The processed text differs in minor cleanup/spacing for 60 rows, so the experiment uses the processed `combined_text` for modeling and raw metadata/labels for aligned row-level features.
- The outer test set was not used for candidate selection or threshold tuning.

## 2. Experimental setup

The optimization used a `StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)` outer split, grouping by normalized `combined_text`. This prevents normalized exact-text duplicates from crossing between the outer training and test partitions. An additional stratified 80/20 inner validation partition was used for threshold selection, with `random_state=42`.

Candidates:

1. Logistic Regression, balanced, `C=1`
2. Linear SVM, balanced, `C=0.5`
3. Linear SVM, balanced, `C=1.0`
4. Linear SVM, balanced, `C=2.0`

Each candidate uses the existing hybrid feature families. Sigmoid calibration was fitted with 3-fold calibration inside the inner training fit.

## 3. Validation model comparison

| Model | PR-AUC | ROC-AUC | Precision at recall >=80% | Recall | Brier |
|---|---:|---:|---:|---:|---:|
| Linear SVM C=1 | 0.91130 | 0.98946 | 0.88710 | 0.80292 | 0.01205 |
| Linear SVM C=2 | 0.91125 | 0.98941 | 0.87402 | 0.81022 | 0.01198 |
| Linear SVM C=0.5 | 0.90818 | 0.98950 | 0.85271 | 0.80292 | 0.01237 |
| Logistic Regression C=1 | 0.84142 | 0.98431 | 0.64706 | 0.80292 | 0.01689 |

The C=1 balanced Linear SVM was selected for its highest precision at the required 80% recall level and nearly identical PR-AUC to C=2.

## 4. Operating points

The inner validation results are:

| Mode | Threshold | Fraud precision | Fraud recall | Fraud F1 |
|---|---:|---:|---:|---:|
| Precision focused | 0.42 | 0.88710 | 0.80292 | 0.84291 |
| Balanced | 0.42 | 0.88710 | 0.80292 | 0.84291 |
| High recall | 0.18 | 0.70857 | 0.90511 | 0.79487 |

The detailed threshold table is stored in `report/optimized_threshold_table.csv`.

## 5. Frozen duplicate-safe test

The duplicate-safe test partition contains 3,529 rows. The final model was evaluated exactly once after model and threshold selection.

### Precision-focused and balanced mode

- Accuracy: 98.5265%
- Fraud precision: 92.8571%
- Fraud recall: 75.5814%
- Fraud F1: 83.3333%
- ROC-AUC: 98.5702%
- PR-AUC: 90.5405%
- Balanced accuracy: 87.6418%
- Legitimate specificity: 99.7021%
- Confusion matrix: `[[3347, 10], [42, 130]]`
- False positives: 10
- False negatives: 42

### High-recall mode

- Threshold: 0.18
- Accuracy: 98.0448%
- Fraud precision: 76.9634%
- Fraud recall: 85.4651%
- Fraud F1: 80.9917%
- ROC-AUC: 98.5702%
- PR-AUC: 90.5405%
- Balanced accuracy: 92.0772%
- Legitimate specificity: 98.6893%
- Confusion matrix: `[[3313, 44], [25, 147]]`
- False positives: 44
- False negatives: 25

The exact final threshold was selected on validation data. The test recall is lower than the validation recall for the precision-focused point, which is a normal held-out estimate and does not invalidate the method.

## 6. Calibration

The final pipeline uses sigmoid calibration with 3-fold cross-validation inside the outer training partition. The validation Brier score for C=1 was `0.01205`. Calibration curves and ROC/precision-recall plots are stored in `report/optimized_calibration.png` and `report/optimized_curves.png`.

## 7. Explainability and indicators

The model remains a hybrid linear model and can be explained with TF-IDF feature coefficients and metadata coefficients. Warning indicators remain heuristic and descriptive; they are not causal proof of fraud. Remote work, missing experience, and cryptocurrency mentions remain contextual indicators rather than automatic fraud decisions.

## 8. Limitations

- Dataset performance may not generalize to recent or independently sourced postings.
- Exact-text duplicate handling does not remove every possible near-duplicate or adversarial rewrite.
- A linear model can miss complex semantic patterns.
- A precision-focused threshold trades recall for fewer false positives.
- Calibration and thresholds require periodic revalidation on newer data.

## 9. Deliverables

- Saved model: `models/fake_job_detector.joblib`
- Threshold configuration: `models/model_threshold.json`
- Model metadata: `models/fake_job_detector_metadata.json`
- Pre-optimization backups:
  - `models/fake_job_detector.pre-optimization-backup.joblib`
  - `models/model_threshold.pre-optimization-backup.json`
- Candidate comparison: `report/optimized_model_comparison.csv`
- Threshold table: `report/optimized_threshold_table.csv`
- Final test metrics: `report/final_test_metrics.json`
- Curves: `report/optimized_curves.png`
- Calibration: `report/optimized_calibration.png`
