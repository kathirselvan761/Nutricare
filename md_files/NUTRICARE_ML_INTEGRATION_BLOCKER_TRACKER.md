# NutriCare AI – ML Integration Blocker Tracker

**Overall U5 Readiness:** **BLOCKED / NOT READY**  
**Research Inference Flag (`ML_RESEARCH_INFERENCE_ENABLED`):** `false`  
**Clinical Deployment:** `NOT APPROVED`  

---

| ID | Category | Requirement / Item | Status | Evidence / Notes | Blocking U5? |
|---|---|---|---|---|---|
| **B-01** | Contract | 50 input feature names & ordering (28 Food, 8 Compliance, 14 Health) | **VERIFIED** | Matches across `model_metadata.json`, `model_verification.json`, `feature_engineering.py`, and `synthetic_ml_fixtures.json`. | No |
| **B-02** | Preprocessing | Fitted `SimpleImputer(strategy="median", add_indicator=True)` statistics (38 numeric features) | **VERIFIED** | `38/38` median matches, `0` mismatches (`numeric_statistics_summary.json`). | No |
| **B-03** | Backend | Backend feature validation alignment with `prediction.py` (strict 422 categoricals, 12 `NULLABLE_NUMERIC_FEATURES`, `NUMERIC_RANGES`, `INTEGER_FEATURES`, `POSITIVE_FEATURES`) | **COMPLETE** | Implemented in `backend/app/services/feature_engineering.py`; **98 passed, 0 failed** in Pytest. | No |
| **B-04** | API Contract | Request wrappers & reconstructed response schemas | **VERIFIED** | `ml_client.py` wrappers match `prediction.py`; response schemas reconstructed from `prediction.py` source. | No |
| **B-05** | Metadata | Reconcile `outperformed_baselines: false` vs `baseline_passed: true` in `model3_health/model_metadata.json` | **VERIFIED** | Confirmed `outperformed_baselines: false` is stale from `19_train_health_model.py` (`0.6227 < 0.6433`); optimized model passed (`0.6801 > 0.6433`). | No |
| **B-06** | Historical Formulas | 42 of 50 feature formulas (Food 28, derived Compliance 7, derived Health 7) | **VERIFIED** | Verified in `feature_formula_summary.json` and `14_*/15_*` scripts. | No |
| **B-07** | Historical Formulas | Upstream formula for `health_compliance_rate` (Dietary Compliance) | **PARTIAL** | Filtering `[0, 1]` and user-week averaging verified; raw meal-log scoring formula **MISSING**. | **YES (BLOCKED)** |
| **B-08** | Historical Formulas | Upstream formulas for 7 Health Trend inputs (`current_bmi` quarterly basis, `bmi_change`, `condition_severity_change`, `nutritional_gap_score`, `compliance_rate`, `compliance_improvement`, `health_trend`) | **MISSING** | Imported pre-computed from `NutriRecIndia19M` `health_outcomes.csv`; upstream generation scripts/rubrics absent. | **YES (BLOCKED)** |
| **B-09** | Leakage Audit | Dataset-level temporal shifting (`next_quarter_health_trend` = `+1` quarter, `0` user overlap) | **VERIFIED** | `103/103` checks passed (`health_target_leakage_audit.json`). | No |
| **B-10** | Leakage Audit | Full Health Trend leakage clearance (`full_leakage_clearance`) | **BLOCKED** | `full_leakage_clearance: false`; `health_trend` has `89.96%` target agreement and upstream label criteria are **MISSING**. | **YES (BLOCKED)** |
| **B-11** | Evaluation Artifacts | `classification_report.csv` and `confusion_matrix.csv` | **MISSING** | Referenced in `24_optimize_health_model.py` & `26_evaluate_optimized_models.py`, but **0 CSV files** delivered in `backend/reports/`. | **YES (BLOCKED)** |
| **B-12** | Evaluation Results | Held-out `test.csv` evaluation & fresh chronological holdout | **MISSING** | `test_evaluation_completed: false`, `fresh_holdout_required: true`. | **YES (BLOCKED)** |
| **B-13** | Evaluation Results | Per-class precision, recall, F1 & explicit `improving`-class evaluation | **MISSING** | Only aggregate validation metrics exist in `model_metadata.json`. | **YES (BLOCKED)** |
| **B-14** | Model Quality | `improving`-class sample sufficiency (`42 / 10,543` = `0.40%`) & probability calibration (`probability_calibrated: false`) | **BLOCKED** | Severe class imbalance (`severe_class_imbalance_warning: true`); additional data collection & calibration required. | **YES (BLOCKED)** |
| **B-15** | Live Cloud Testing | Live `200` synthetic inference verification (`POST /predict/*`) | **BLOCKED** | `research_predictions_enabled: false` on Render (`403`); awaiting U4.2 resolution & explicit authorization. | **YES (BLOCKED)** |
