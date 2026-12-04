# Warehouse Order Delay Prediction — Model Card

## 1. Model Overview

- Model name: gradient_boosting_order_weighted
- Model version: 1.0.0
- Algorithm: Histogram Gradient Boosting Classifier
- Framework: scikit-learn 1.9.1
- Feature version: v1
- Random seed: 42
- Classification threshold: 0.67
- Calibration: Uncalibrated
- Task: Binary classification
- Dataset: Synthetic warehouse operational data

The model estimates the risk that a customer call-off will not be completely fulfilled and accepted by its required delivery deadline.

## 2. Training Dataset

The dataset was generated using an event-driven warehouse simulation representing engineering material logistics, inventory management, inbound receipts, stock control, reservations, picking, dispatch and delivery confirmation.

- Original customer orders: 6,000
- Original feature snapshots: 16,822
- Eligible matured orders: 5,951
- Eligible feature snapshots: 16,734
- Right-censored orders excluded: 49
- Delayed or incomplete orders: 5,500
- On-time orders: 451
- Order-level positive prevalence: 92.42%
- Snapshot-level positive prevalence: 96.62%

## 3. Temporal Evaluation Design

| Partition | Orders | Snapshots |
|---|---:|---:|
| Training | 3,957 | 11,204 |
| Validation | 918 | 2,539 |
| Test | 931 | 2,579 |
| Boundary exclusions | 145 | 412 |

Training period: December 2025–July 2026.

Validation period: August–September 2026.

Test period: October–November 2026.

All snapshots belonging to an individual order were assigned to the same partition. Orders whose delivery outcomes crossed partition boundaries were excluded.

Inverse snapshot-count weighting ensured that every order contributed equal aggregate weight within each evaluation partition.

## 4. Model Selection

Six candidates were evaluated:

- Order-weighted logistic regression
- Class-balanced logistic regression
- Order-weighted random forest
- Class-balanced random forest
- Order-weighted histogram gradient boosting
- Class-balanced histogram gradient boosting

Order-weighted histogram gradient boosting achieved the highest validation balanced accuracy of 98.30%.

The decision threshold was selected using validation data, maximising balanced accuracy subject to a minimum delay recall of 75%.

## 5. Final Held-Out Evaluation

| Metric | Dummy baseline | Allocation heuristic | Selected model |
|---|---:|---:|---:|
| Delay average precision | 0.9001 | 0.9976 | 0.9995 |
| On-time average precision | 0.0999 | 0.8292 | 0.9522 |
| ROC-AUC | 0.5000 | 0.9878 | 0.9953 |
| Balanced accuracy | 0.5000 | 0.9837 | 0.9772 |
| Delay recall | 1.0000 | 0.9781 | 0.9867 |
| On-time recall | 0.0000 | 0.9892 | 0.9677 |
| Macro F1 | 0.4737 | 0.9466 | 0.9593 |
| Brier score | 0.0912 | 0.1786 | 0.0134 |

Metrics are calculated using order-weighted snapshot predictions.

The selected model exceeds both original average precision and delay recall targets. However, the allocation heuristic achieves higher balanced accuracy at its validation-selected threshold.

The heuristic score is not a calibrated probability.

## 6. Early Warning Performance

| Prediction horizon | Balanced accuracy |
|---|---:|
| More than 72 hours | 98.50% |
| 24–72 hours | 96.26% |
| 6–24 hours | 91.67% |
| Within 6 hours | 50.00% |
| First snapshot per order | 98.21% |

The model demonstrates strong early-warning performance within the synthetic dataset.

Performance within six hours of the deadline is limited by poor recognition of on-time orders at the locked threshold.

## 7. Explainability

Permutation importance was calculated on validation data using ten repetitions and ROC-AUC scoring.

Leading features:

- Stock coverage ratio: 0.080850
- Hours until deadline: 0.014802
- Active line count: 0.006072
- Allocation ratio: 0.001957

The blocked picking tasks feature was constant in the training dataset and removed during preprocessing.

Feature importance reflects predictive dependence, not causal relationships.

## 8. Calibration

Sigmoid probability calibration was compared against the original model using chronological development subsets.

Calibration slightly improved Brier score but worsened log loss. The uncalibrated model was retained under the predefined selection criteria.

## 9. Intended Use

- Historical order risk assessments
- Warehouse operational decision-support demonstrations
- Early identification of potentially incomplete orders
- Evidence-supported AI agent workflows
- Prioritisation of operational investigations

The model is not intended to make autonomous safety-critical or material release decisions.

## 10. Limitations

- Training and evaluation use synthetic operational data.
- Results do not establish real-world predictive reliability.
- Severe class imbalance makes accuracy and delay average precision insufficient in isolation.
- Probability estimates are not independently calibrated for real-world use.
- Near-deadline on-time classification requires further improvement.
- The allocation heuristic outperforms the model on held-out balanced accuracy.
- Risk category boundaries other than the classification threshold are provisional.
- Historical predictions are not live inventory forecasts.
- Retrospective predictions for training-period orders are not out-of-sample estimates.
- Targeted leakage checks have passed, but complete independent temporal replay validation remains outstanding.

## 11. Reproducibility and Testing

- Dataset integrity checks: 21/21 passed
- Temporal validation checks: 17/17 passed
- ML pipeline tests: 58/58 passed
- Feature leakage tests: 5/5 passed

Model artifact: artifacts/ml/models/delay_model_candidate.joblib

SHA-256:
0c3455a2ea7cd38f8e906b065403b04a3725105a5f0b5533ab6021e608710528

Evaluation reports and plots are available under artifacts/ml/reports and artifacts/ml/plots.