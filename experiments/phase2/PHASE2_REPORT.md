# Phase 2 — Model Experiment Report

## 1. Phase 1 verification

Phase 1 verification passed before model experiments:

- Canonical preprocessing module and rebuilt processed dataset were present.
- 17,645 deduplicated records were available.
- Duplicate groups were isolated across train, validation, and test partitions.
- No normalized text duplicate crossed partitions.
- Raw and processed labels were aligned.
- Split proportions were approximately 70% training, 15% validation, and 15% test.
- Split generation was reproducible with seed 42.

## 2. Dataset and freeze

- Training rows: 12,351
- Validation rows: 2,647
- Reserved test rows: 2,647
- Fraudulent validation rows: 129
- Legitimate validation rows: 2,518
- Test rows were not read for model selection or metrics in this phase.
- No production model or production threshold was overwritten.
- `app.py` was not modified.

## 3. Experiment methodology

The following fixed validation-only candidates were trained:

- Linear SVM with balanced class weights
- Calibrated Linear SVM, sigmoid
- Logistic Regression with balanced/custom class weights
- Text-only word-TF-IDF Linear SVM
- Character-TF-IDF Linear SVM
- Complement Naive Bayes
- Random Forest
- XGBoost

Text features used word unigram/bigram TF-IDF or character trigram/pentagram TF-IDF. The hybrid candidates used text plus categorical metadata and engineered numeric indicators.

Hyperparameters were varied efficiently rather than with an exhaustive search:

- Linear SVM `C`: 0.5, 1.0, 2.0
- Class weights: balanced and 3:1/5:1 fraud weighting
- Logistic `C`: 0.5, 1.0, 2.0
- Random Forest: 80 trees, depth 12, minimum leaf 5
- XGBoost: 100 estimators, depth 5, learning rate 0.08

## 4. Baseline result

The project baseline architecture was a balanced hybrid Linear SVM with word unigram/bigram TF-IDF and structured features.

Validation result:

- Accuracy: 98.5644%
- Fraud precision: 89.5652%
- Fraud recall: 79.8449%
- Fraud F1: 84.4262%
- PR-AUC: 91.3950%
- ROC-AUC: 98.9185%
- Brier score: 0.011884
- Precision threshold: 0.373
- Precision at recall >=80%: 84.5528%
- Recall at that threshold: 80.6202%

The baseline did not exceed the requested recall constraint in its raw operating selection unless a threshold was chosen at the stated 80.62% recall.

## 5. Validation model comparison

| Model | Accuracy | Fraud precision | Fraud recall | Fraud F1 | PR-AUC | ROC-AUC | Precision threshold | Precision >=80 recall | Balanced threshold | High recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Text-only Linear SVM | 99.0178% | 92.5619% | 86.8217% | 89.6000% | 92.9878% | 98.9564% | 0.234 | 96.2963% | 0.102 | 90.6977% |
| Hybrid Linear SVM C=2 | 98.6022% | 91.0714% | 79.0698% | 84.6473% | 91.5589% | 98.8530% | 0.393 | 86.6667% | 0.471 | 90.6977% |
| Hybrid Linear SVM C=1 weight 5 | 98.5644% | 89.5652% | 79.8449% | 84.4262% | 91.5368% | 98.8381% | 0.399 | 87.3950% | 0.463 | 90.6977% |
| Hybrid Linear SVM C=1 weight 3 | 98.5644% | 89.5652% | 79.8449% | 84.4262% | 91.5065% | 98.8240% | 0.404 | 88.1356% | 0.463 | 90.6977% |
| Baseline hybrid Linear SVM | 98.5644% | 89.5652% | 79.8449% | 84.4262% | 91.3950% | 98.9185% | 0.373 | 84.5528% | 0.464 | 90.6977% |
| Character TF-IDF hybrid Linear SVM | 98.4889% | 92.3810% | 75.1938% | 82.9059% | 90.4563% | 98.9246% | 0.397 | 85.2459% | 0.563 | 90.6977% |
| XGBoost hybrid | 98.2622% | 81.6794% | 82.9457% | 82.3077% | 88.8850% | 98.9736% | 0.729 | 82.1705% | 0.725 | 90.6977% |
| Logistic C=2 hybrid | 98.4511% | 94.0000% | 72.8682% | 82.0961% | 89.9326% | 98.9419% | 0.629 | 77.6119% | 0.827 | 90.6977% |
| Random Forest hybrid | 97.5444% | 84.0426% | 61.2403% | 70.8520% | 80.1782% | 97.8287% | 0.539 | 43.5146% | 0.659 | 90.6977% |
| Complement Naive Bayes | 97.3177% | 73.7705% | 69.7674% | 71.7131% | 77.4121% | 96.7982% | 0.772 | 49.2890% | 0.881 | 90.6977% |

The text-only model was notably stronger on validation PR-AUC and fraud F1. It also had only 4 false positives at the precision operating threshold in the candidate summary.

## 6. Calibration

The selected text-only candidate was evaluated with sigmoid and isotonic calibration using three-fold `StratifiedGroupKFold` inside training:

| Calibration | Brier | Precision threshold | Precision | Recall | F1 | Balanced threshold | High-recall threshold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sigmoid | 0.009483 | 0.558 | 96.3303% | 81.3953% | 88.2353% | 0.500 | 0.157 |
| Isotonic | 0.009918 | 0.570 | 97.1963% | 80.6202% | 88.1356% | 0.330 | 0.209 |

Sigmoid calibration had the lower Brier score. Isotonic calibration had slightly higher precision but also used a small-data adaptive fit and a larger risk of overfitting. Sigmoid is the preferred validation-supported choice.

Calibration plots:

- `sigmoid_calibration.png`
- `isotonic_calibration.png`

## 7. Thresholds

For the text-only Linear SVM candidate:

- Precision-focused validation threshold: 0.234 in the candidate probability table
- Precision: 96.2963%
- Recall: 80.6202%
- False positives: 4
- False negatives: 25
- Balanced threshold: 0.102
- Balanced precision: 92.5619%
- Balanced recall: 86.8217%
- Balanced F1: 89.6000%
- High-recall threshold: 90.6977% recall

For sigmoid-calibrated winner analysis:

- Precision threshold: 0.558
- Precision: 96.3303%
- Recall: 81.3953%
- F1: 88.2353%

## 8. Feature ablation

The text-only model outperformed the hybrid Linear SVM baseline on validation:

- PR-AUC: 92.9878% versus 91.3950%
- Balanced fraud precision: 92.5619% versus 89.5652%
- Balanced fraud recall: 86.8217% versus 79.8449%
- Balanced fraud F1: 89.6000% versus 84.4262%

This evidence suggests that metadata and manually engineered indicators did not improve this validation split and may have introduced noise. The hybrid model without engineered indicators was worse on recall and had a lower PR-AUC than the text-only model.

## 9. Overfitting analysis

Several linear candidates showed very high training scores close to 100%, while validation scores were substantially lower. This gap indicates memorization risk, especially given historical and repeated job-posting text.

The text-only model is simpler than the hybrid candidate but still showed training near perfection. This means validation performance should be treated cautiously until an untouched test evaluation is permitted.

Tree and ensemble results were weaker or had lower validation precision than the linear candidate.

## 10. Winning model

Candidate: text-only calibrated Linear SVM.

Rationale:

- Highest validation precision among candidates satisfying the recall >=80% constraint.
- Highest candidate validation PR-AUC among tested candidates.
- Strong validation fraud F1.
- Lower complexity than hybrid tree/boosting candidates.
- Compatible with a scikit-learn Joblib pipeline.
- Sigmoid calibration produced the lower Brier score.

The uncalibrated text-only threshold table was replaced conceptually by the separate sigmoid-calibrated candidate analysis. The threshold 0.558 belongs to the sigmoid-calibrated winner artifact.

## 11. Error analysis

The text-only candidate at its candidate precision threshold recorded 4 false positives and 25 false negatives on validation.

No test-set false-positive or false-negative analysis was performed.

Remaining work should examine:

- Short and sparse descriptions
- Industry or role distributions
- Salary and experience categories
- Legitimate postings that resemble remote-work or no-experience patterns
- Fraudulent posts with little suspicious language

## 12. Artifacts

Candidate and threshold artifacts are stored in:

`experiments/phase2/`

Important files:

- `model_comparison.csv`
- `experiment_results.json`
- `text_only_linear_svm_sigmoid_calibrated.joblib`
- `text_only_linear_svm_isotonic_calibrated.joblib`
- `sigmoid_calibration.png`
- `isotonic_calibration.png`

No production model or threshold file was overwritten.

## 13. Commands executed

- `python src/verify_phase1_data.py`
- `python src/run_phase2_experiments.py`
- `python -m compileall -q src/run_phase2_experiments.py`

## 14. Errors and limitations

- One early Windows filename issue was found and fixed by sanitizing artifact names.
- An initial calibration API routing error was found and corrected with explicit `StratifiedGroupKFold`.
- The process did not use a complete randomized cross-validated hyperparameter search.
- The text-only candidate artifact retained a threshold table in the first run that is not used for calibrated probability decisions.
- Test metrics were intentionally not generated.
- Real-world generalization remains unknown.

## 15. Recommended next step

Review these validation results, then authorize a final frozen-model evaluation on the untouched test partition. Do not promote or deploy the candidate until test metrics have been inspected.
