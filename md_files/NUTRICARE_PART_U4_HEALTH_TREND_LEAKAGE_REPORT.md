# NutriCare AI – Part U4: Health Trend Target Leakage & Model Quality Investigation Report

## 1. Sources Inspected
- `backend/reports/deployment/model_validation/health_target_leakage_audit.json`
- `backend/reports/deployment/model_validation/health_temporal_alignment.json`
- `backend/reports/deployment/model_validation/health_feature_availability.json`
- `backend/reports/deployment/model_validation/health_leakage_audit_summary.json`
- `backend/reports/deployment/model_validation/health_output_labels.json`
- `backend/deployments/model3_health/model_metadata.json`
- `backend/reports/deployment/training_evidence/15_health_feature_engineering.py`
- `backend/reports/deployment/training_evidence/16_dataset_splitting.py`
- `backend/reports/deployment/training_evidence/24_optimize_health_model.py`
- `backend/reports/deployment/training_evidence/26_evaluate_optimized_models.py`

> No models were retrained, replaced, or executed; `ML_RESEARCH_INFERENCE_ENABLED` remains `false`.

---

## 2. Feature-by-Feature Leakage Analysis (All 14 Inputs -> Target `next_quarter_health_trend`)

| # | Feature | Temporal Scope | Dataset Alignment (`health_temporal_alignment.json`) | Upstream Generation Verified? | Leakage Risk Assessment |
|---|---|---|---|---|---|
| 1 | `current_bmi` | Current quarter | PASS (`0` mismatches) | No (`UPSTREAM_FORMULA_UNAVAILABLE`) | Low temporal risk if measured at/before quarter close; aggregation basis unverified. |
| 2 | `bmi_change` | Current quarter | PASS (`0` mismatches) | No (`UPSTREAM_FORMULA_UNAVAILABLE`) | **Unverified upstream basis** (cannot confirm whether future values were excluded during CSV generation). |
| 3 | `condition_severity_change` | Current quarter | PASS (`0` mismatches) | No (`UPSTREAM_FORMULA_UNAVAILABLE`) | **Unverified upstream basis**; scoring rubric unavailable. |
| 4 | `nutritional_gap_score` | Current quarter | PASS (`0` mismatches) | No (`UPSTREAM_FORMULA_UNAVAILABLE`) | **Unverified upstream basis**; scoring formula unavailable. |
| 5 | `compliance_rate` | Current quarter | PASS (`0` mismatches) | No (`UPSTREAM_FORMULA_UNAVAILABLE`) | **Unverified upstream basis**; quarterly aggregation formula unavailable. |
| 6 | `compliance_improvement` | Current quarter | PASS (`0` mismatches) | No (`UPSTREAM_FORMULA_UNAVAILABLE`) | **Unverified upstream basis**; baseline period unverified. |
| 7 | `previous_quarter_bmi` | Quarter `t - 1` | PASS (`0` mismatches) | Yes (`15_health_feature_engineering.py`) | Safe (strictly lag-1 consecutive quarter). |
| 8 | `previous_quarter_compliance` | Quarter `t - 1` | PASS (`0` mismatches) | Yes (`15_health_feature_engineering.py`) | Safe (strictly lag-1 consecutive quarter). |
| 9 | `quarterly_bmi_difference` | `t` minus `t - 1` | PASS (`0` mismatches) | Yes (`15_health_feature_engineering.py`) | Safe if `current_bmi` is observed before cutoff. |
| 10 | `quarterly_compliance_difference` | `t` minus `t - 1` | PASS (`0` mismatches) | Yes (`15_health_feature_engineering.py`) | Safe if `compliance_rate` is observed before cutoff. |
| 11 | `bmi_rolling_2quarters` | Mean(`t`, `t - 1`) | PASS (`0` mismatches) | Yes (`15_health_feature_engineering.py`) | Safe (`rolling_window=2`, `min_periods=2`). |
| 12 | `compliance_rolling_2quarters` | Mean(`t`, `t - 1`) | PASS (`0` mismatches) | Yes (`15_health_feature_engineering.py`) | Safe (`rolling_window=2`, `min_periods=2`). |
| 13 | `quarter` | Current quarter (`1..4`) | PASS (`0` mismatches) | Yes (`15_health_feature_engineering.py`) | Safe calendar index. |
| 14 | `health_trend` | Current quarter (`declining` / `improving` / `stable`) | PASS (`0` mismatches) | **NO (`UPSTREAM_FORMULA_UNAVAILABLE`)** | **HIGH / UNRESOLVED:** `89.96%` agreement (`0.899649`) with `next_quarter_health_trend`; original label-generation criteria from `health_outcomes_cleaned.csv` are unavailable. |

---

## 3. Target-Generation Evidence (`health_trend` & `next_quarter_health_trend`)
- `15_health_feature_engineering.py` shifts `health_trend` strictly by **one consecutive calendar quarter** (`quarter_index = year * 4 + quarter - 1`, `target_quarter_index = quarter_index + 1`) per `user_id` to form `next_quarter_health_trend`.
- `health_target_leakage_audit.json` (`103/103` checks passed) confirms that `next_quarter_health_trend` is **not** directly copied into the 14 input columns and is always 1 quarter ahead (`0` mismatches across `15,052` rows).
- **However**, `15_health_feature_engineering.py` reads `health_trend` directly from `health_outcomes_prepared.csv` (from `11_prepare_health_outcomes.py` / `health_outcomes_cleaned.csv`). The original criteria that generated `health_trend` (`declining`, `improving`, `stable`) are **not** in any supplied script (`upstream_source_review_required: true`, `full_leakage_clearance: false`).

---

## 4. Temporal & Split Validation Results
- **User Isolation (`16_dataset_splitting.py` & `health_target_leakage_audit.json`):**
  - Split `4,712` unique users (`15,052` rows) into `3,300` train (`10,543` rows), `707` validation (`2,262` rows), and `705` test (`2,247` rows) with **0 user overlap** across train/validation/test.
  - Cross-validation in `24_optimize_health_model.py` uses `GroupKFold(n_splits=3)` grouped by `user_id`.
- **Methodological Limitation:** Splitting was performed **by `user_id` (`train_test_split(..., shuffle=True)`)**, not by chronological calendar cutoff across users. While within-user quarter shifting is leak-free, out-of-time calendar generalization across global quarters is untested.
- **Test Set Status:** `test_evaluation_completed: false` and `test_performance_evaluated: false` (held-out `test.csv` has not been evaluated).

---

## 5. Class Distribution & Balancing Methodology
From `model3_health/model_metadata.json` & `health_target_leakage_audit.json` (`10,543` training rows):
- **`stable` (class `2`):** `8,767` rows (`83.15%`)
- **`declining` (class `0`):** `1,734` rows (`16.45%`)
- **`improving` (class `1`):** `42` rows (**`0.40%`**) — **severe class imbalance warning** (`severe_class_imbalance_warning: true`).
- **Transition Matrix (`current` -> `next`):** Only `14` rows stay `improving -> improving`, `17` transition `declining -> improving`, and `11` transition `stable -> improving`.
- **Balancing Method (`24_optimize_health_model.py`):** No SMOTE, oversampling, or undersampling was used; the optimized model used `compute_sample_weight("balanced", ...)` (`weight_mode: "balanced"`).

---

## 6. Per-Class Model Performance & Baseline Comparisons

### Aggregate Validation Metrics (`model3_health/model_metadata.json`, `2,262` validation rows)
- **Original Unoptimized Model Macro F1:** `0.622748` (`outperformed_baselines: false` — below persistence baseline!)
- **Optimized XGBoost Macro F1:** `0.680141` (`baseline_passed: true`)
- **Validation Accuracy:** `0.915561`
- **Validation Balanced Accuracy:** `0.763065`
- **Validation Weighted F1:** `0.921697`
- **Dummy Majority Baseline Macro F1:** `0.304167`
- **Persistence Baseline (`next = current health_trend`) Macro F1:** `0.643316`

### Missing Per-Class Reports & Confusion Matrix
- `24_optimize_health_model.py` and `26_evaluate_optimized_models.py` write `classification_report.csv` and `confusion_matrix.csv` in the training repository, **but neither file was included in `backend/reports/deployment/`**.
- Consequently, **per-class precision, recall, F1 (especially for the 42-sample `improving` class), and confusion matrix counts cannot be verified** from the received deployment package.

---

## 7. Remaining Risks
1. **Unverified Upstream Label & Feature Generation:** `health_trend` (`89.96%` agreement with target) and 6 other current-quarter inputs have unverified upstream generation formulas (`UPSTREAM_FORMULA_UNAVAILABLE`).
2. **Severe Class Imbalance (`42` `improving` rows):** `0.40%` minority class prevalence with `probability_calibrated: false` and missing per-class precision/recall/F1 + confusion matrix artifacts.
3. **Marginal Persistence Gain & Metadata Contradiction:** Optimized Macro F1 (`0.6801`) beats persistence (`0.6433`) by only `+0.0368`, while `model_metadata.json` still carries `"outperformed_baselines": false` alongside `"baseline_passed": true`.
4. **No Test-Set or Chronological Holdout Evaluation:** `test_evaluation_completed: false`, `fresh_holdout_required: true`, and split is user-grouped random rather than calendar-time holdout.

---

## 8. Final Leakage Clearance Decision
**LEAKAGE AUDIT: UNRESOLVED (`full_leakage_clearance: false`) — NOT CLEARED FOR PRODUCTION OR UNGUARDED RESEARCH USE.**
Dataset-level quarter shifting (`103/103` checks) shows no direct future-column leakage, **but** upstream label/feature generation for `health_trend` and 6 other current-quarter inputs remains unverified, and per-class evaluation / test-set metrics are missing.

---

## 9. Required ML-Team Actions
1. Supply the upstream dataset-generation script/specification showing how `health_trend`, `bmi_change`, `condition_severity_change`, `nutritional_gap_score`, `compliance_rate`, and `compliance_improvement` were computed in `health_outcomes_cleaned.csv`.
2. Export and provide `classification_report.csv` and `confusion_matrix.csv` (including per-class precision, recall, F1 for class `1: improving`) and complete held-out evaluation on `test.csv` / a fresh chronological holdout.
3. Reconcile `"outperformed_baselines": false` vs `"baseline_passed": true` in `model3_health/model_metadata.json`.
4. Evaluate whether `improving` (`42` training samples) is statistically viable or requires additional data / recalibration before any research inference is enabled.
