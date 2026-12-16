# NutriCare AI – Part U1: Complete ML Integration File Audit Report

## 1. Files Successfully Inspected

### Model Artifacts (`backend/deployments/`)
> **Path Note:** The prompt referenced `backend/deployment/models/`, which does not exist (`Test-Path` -> `False`). The actual received artifacts are located under `backend/deployments/`:
- `backend/deployments/model1_food/food_recommendation_model.joblib` (581,801 bytes — **not executed**)
- `backend/deployments/model1_food/model_metadata.json` (3,049 bytes)
- `backend/deployments/model2_compliance/dietary_compliance_model.joblib` (310,479 bytes — **not executed**)
- `backend/deployments/model2_compliance/model_metadata.json` (2,330 bytes)
- `backend/deployments/model3_health/health_trend_model.joblib` (1,082,020 bytes — **not executed**)
- `backend/deployments/model3_health/model_metadata.json` (3,595 bytes)

### Preprocessing Metadata (`backend/reports/deployment/preprocessing/`)
- `preprocessing_summary.json`
- `compliance_preprocessing.json`
- Present in directory (verified via listing): `food_preprocessing.json`, `health_preprocessing.json`

### Feature Engineering Metadata (`backend/reports/deployment/feature_engineering/`)
- `feature_formula_summary.json`
- `numeric_statistics_summary.json`
- `historical_feature_calculations.json`
- `feature_availability_rules.json`
- `feature_units_and_ranges.json`
- Present in directory (verified via listing): `compliance_numeric_statistics.json`, `food_numeric_statistics.json`, `health_numeric_statistics.json`, `numeric_feature_statistics.json`, `feature_formulas.json`

### API Documentation, Examples & Verification (`backend/reports/deployment/`)
- `model_verification.json`
- `api_examples/api_response_verification_summary.json`
- Present in directory (verified via listing): `combined_test_request.json`, `food_test_request.json`, `complete_categorical_values.json`, `dependency_configuration.json`, `prediction_input_schema.json`, `api_examples/api_health.json`, `api_health/models/safety/status`, `api_examples/error_responses.json`

### Model Validation & Leakage Audit (`backend/reports/deployment/model_validation/`)
- `output_label_mapping.json`
- `output_verification_summary.json`
- `health_leakage_audit_summary.json`
- `health_temporal_alignment.json`

### Integration Security Evidence (`backend/reports/deployment/integration/`)
- `deployment_integrity_report.json`
- `disabled_valid_key_verification.json`

### ML API Implementation Reference (`backend/reports/deployment/ml_api_reference/`)
- `prediction.py`
- `security.py`
- `main.py`

### Existing NutriCare Backend Files
- `backend/app/services/feature_engineering.py`
- `backend/app/services/ml_client.py`
- `backend/app/routers/ai_prediction.py`
- `backend/app/schemas/ai_prediction.py`
- `backend/app/config.py`
- `backend/scripts/synthetic_ml_fixtures.json`

---

## 2. Missing Files
- `backend/deployment/models/` (singular `deployment/` directory does not exist; artifacts were placed under `backend/deployments/`).
- No live successful cloud prediction response examples (`successful_prediction_endpoints: 0 / 4` in `api_response_verification_summary.json` because `research_predictions_enabled` is `false` on the Render server).
- Upstream training/dataset-generation scripts for 8 historical/derived features (see Section 8).

---

## 3. Model Metadata Verification

| Property | Model 1: Food Recommendation | Model 2: Dietary Compliance | Model 3: Health Trend |
|---|---|---|---|
| **Model Name** | `optimized_lightgbm` | `optimized_lightgbm` | `optimized_xgboost` |
| **Algorithm / Estimator** | `Pipeline` (`ColumnTransformer` + `LGBMClassifier`) | `Pipeline` (`ColumnTransformer` + `LGBMRegressor`) | `Pipeline` (`ColumnTransformer` + `XGBClassifier`) |
| **Task** | Binary classification (`ordered`) | Regression (`next_week_compliance`) | Multiclass classification (`next_quarter_health_trend`) |
| **Expected Features** | **28** (17 numeric, 11 categorical) | **8** (8 numeric, 0 categorical) | **14** (13 numeric, 1 categorical) |
| **Training / Val Rows** | 209,403 / 45,347 | 141,780 / 30,326 | 10,543 / 2,262 |
| **Output Classes / Range** | `[0, 1]` (`0`: `not_ordered`, `1`: `ordered`); `predict_proba` uncalibrated | Float clipped at inference to `[0.0, 1.0]` (`np.clip(raw, 0.0, 1.0)`) | `[0, 1, 2]` (`0`: `declining`, `1`: `improving`, `2`: `stable`); `predict_proba` uncalibrated |
| **Clinical / Deployment Status** | `is_synthetic: true`, `clinical_validation: false`, `deployment_ready: false`, `fresh_holdout_required: true` | `is_synthetic: true`, `clinical_validation: false`, `deployment_ready: false`, `fresh_holdout_required: true` | `is_synthetic: true`, `clinical_validation: false`, `deployment_ready: false`, `outperformed_baselines: false`, `fresh_holdout_required: true` |

---

## 4. Feature Contract Verification (All 50 Features)

- **Exact Feature Names & Ordering:** All **50 features** (28 Food + 8 Compliance + 14 Health) in `model_metadata.json`, `model_verification.json`, `feature_engineering.py`, and `scripts/synthetic_ml_fixtures.json` match **100% in name and order**.
- **Identified Contract Mismatches Between Backend (`feature_engineering.py`) and ML Reference (`prediction.py`):**
  1. **Unknown Categorical Handling Mismatch (CRITICAL for live calls):**
     - `feature_engineering.py` (`_validate_categorical_value`) allows unknown strings when `OneHotEncoder` `handle_unknown == "ignore"`.
     - However, `ml_api_reference/prediction.py` (`prepare_input`, lines 269–285) **strictly rejects any value not in `encoder.categories_`** with HTTP `422` (`{"message": "Unknown category", "feature": column}`).
  2. **Nullable Numeric Handling Mismatch:**
     - `prediction.py` explicitly allows `None` (mapped to `np.nan` for median imputation) for 12 `NULLABLE_NUMERIC_FEATURES` (`recorded_condition_count`, 5 weekly compliance history fields, 6 quarterly health history fields) plus `has_*` flags.
     - `feature_engineering.py` (`_validate_single_model_features`, line 431) currently rejects `None` for all features.
  3. **`recorded_condition_count` When Conditions Are Unknown:**
     - `feature_engineering.py` (`extract_condition_flags`) sets `recorded_condition_count = 0` when `diagnosed_conditions is None`, whereas `feature_units_and_ranges.json` shows `recorded_condition_count` had `44,932` missing (`NaN`) values in training (minimum observed non-null = `1.0`, median = `2.0`), and `prediction.py` lists it in `NULLABLE_NUMERIC_FEATURES`.
  4. **Numeric Range & Integer Validation:**
     - `prediction.py` enforces `NUMERIC_RANGES`, `INTEGER_FEATURES`, and `POSITIVE_FEATURES`; `feature_engineering.py` currently only checks `> 0` on `age` and `calculated_bmi`, binary `0/1` on `_FOOD_BINARY_FIELDS`, and numeric type on Compliance/Health.

---

## 5. Preprocessing Verification

From `preprocessing_summary.json`, `compliance_preprocessing.json`, `numeric_statistics_summary.json`, and `feature_units_and_ranges.json`:
- **Imputers:** Each of the 3 pipelines embeds 1 `SimpleImputer` (`strategy="median"`, `missing_values="nan"`, `add_indicator=true`).
- **Fitted Imputation Statistics:** Extracted and verified with **38 / 38 median matches, 0 mismatches** (`17` Food + `8` Compliance + `13` Health).
- **Scaling:** `scaler_count: 0` across all 3 models (no `StandardScaler` / `MinMaxScaler` used).
- **Categorical Encoding:** `encoder_count: 1` for Food and Health (`0` for Compliance). Although the fitted `OneHotEncoder` uses `handle_unknown="ignore"`, the ML API wrapper (`prediction.py`) enforces exact category membership before calling `model.predict()`.
- **Units & Clinical Ranges:** `feature_units_and_ranges.json` records observed training min/max/median and units (e.g., `age` in `years`, `calculated_bmi` in `kg/m^2`), with `"clinical_range_verified": false` and `"acceptable_ranges_verified": false`.

---

## 6. API Request / Response Verification

- **Outgoing Request Wrappers:** `ml_client.py` sends `{"synthetic_data": bool, "features": {...}}` for `/predict/food`, `/predict/compliance`, `/predict/health`, and `{"synthetic_data": bool, "food": ..., "compliance": ..., "health": ...}` for `/predict/all`. This matches `PredictionRequest` and `CombinedPredictionRequest` (which use `ConfigDict(extra="forbid", strict=True)`) in `prediction.py`.
- **Reconstructed Successful Cloud Response Schemas (from `prediction.py` lines 366–429 & 509–533):**
  - **Individual Endpoints (`/predict/food`, `/predict/compliance`, `/predict/health`):**
    - `status`: `"SUCCESS"`
    - `model`: `"food_recommendation"` | `"dietary_compliance"` | `"health_trend"`
    - `prediction`: `0 | 1` (Food), clipped `float` in `[0.0, 1.0]` (Compliance), `0 | 1 | 2` (Health)
    - `input_feature_count`: `28` | `8` | `14`
    - `mode`: `"RESEARCH_ONLY"`
    - `clinical_use_allowed`: `false`
    - `patient_consumption_allowed`: `false`
    - `class_probabilities`: `{"0": float, ...}` (Food and Health only; absent for Compliance)
    - `interpretation`: string disclaimer
  - **Combined Endpoint (`/predict/all`):**
    - `project`: `"NutriCare AI"`, `status`: `"SUCCESS"`, `mode`: `"RESEARCH_ONLY"`, `clinical_use_allowed`: `false`, `patient_consumption_allowed`: `false`, plus nested `food_recommendation`, `dietary_compliance`, and `health_trend` objects.
- **Note:** Live cloud response examples could not be executed because `research_predictions_enabled` is `false` (all 4 endpoints return HTTP `403`), but the exact response JSON structure is fully reconstructible from `prediction.py`.
- **Backend Compatibility:** `ai_prediction.py` stores `prediction_result: dict[str, Any]`, so it can store these responses without schema breakage, though typed parsing/mapping for Android is not yet implemented.

---

## 7. Health Trend Leakage Audit Status: **UNRESOLVED**

- Per `health_leakage_audit_summary.json`:
  - `status`: `"PASS_DATASET_TEMPORAL_CHECKS_UPSTREAM_REVIEW_REQUIRED"`
  - `leakage_result`: `"NO_DIRECT_OR_TESTED_TEMPORAL_LEAKAGE_DETECTED"` (`103/103` dataset temporal checks passed; `0` user overlaps across train/val/test)
  - `full_leakage_clearance`: `false`
  - `upstream_review_required`: `true`
  - `severe_class_imbalance_warning`: `true` (only `42` `improving` rows out of `10,543` training rows; `0.40%`)
- **Conclusion:** Because the upstream generation criteria for the current-quarter `health_trend` input feature are unavailable in the supplied scripts (`UPSTREAM_FORMULA_UNAVAILABLE`), the Health Trend leakage audit remains **UNRESOLVED**. The feature has **not** been removed or modified.

---

## 8. Historical Feature Formulas Verification

Per `feature_formula_summary.json` and `historical_feature_calculations.json`:
- **Verified (`42` / `50` features):**
  - `10` direct source field mappings (`SOURCE_FIELD_MAPPING_VERIFIED`)
  - `32` source transformations (`SOURCE_TRANSFORMATION_VERIFIED`), including rolling/lagged compliance & health differences (e.g., `weekly_compliance_change`, `compliance_rolling_3weeks`, `compliance_rolling_4weeks`, `compliance_std_4weeks` with `ddof=1`, `quarterly_bmi_difference`, `bmi_rolling_2quarters`, `quarter_index = year * 4 + quarter - 1`).
- **Unresolved (`8` / `50` features — `all_upstream_formulas_verified: false`):**
  - **Dietary Compliance (`1`):** `health_compliance_rate` (`TRANSFORMATION_VERIFIED_UPSTREAM_PENDING` — original score-generation formula missing).
  - **Health Trend (`7`):** `current_bmi`, `bmi_change`, `condition_severity_change`, `nutritional_gap_score`, `compliance_rate`, `compliance_improvement`, `health_trend` (`UPSTREAM_FORMULA_UNAVAILABLE`).

---

## 9. Security Verification

- `ML_RESEARCH_INFERENCE_ENABLED` in `backend/app/config.py` defaults to `false`.
- `ML_API_KEY` is read from environment (`os.getenv("ML_API_KEY")`), never logged or printed.
- External ML server `research_predictions_enabled` remains `false` (`disabled_valid_key_verification.json`: `4/4` endpoints returned `403`).
- `deployment_integrity_report.json`: SHA-256 hashes of all 3 `.joblib` models and `model_metadata.json` files are unchanged.
- No prediction `POST` endpoints were executed, and no `.joblib` files were executed.

---

## 10. Backend Regression Test Results

Executed `.\venv\Scripts\python.exe -m pytest -v` in `C:\Mini_project\Nutricare\backend`:
- **Result:** **96 passed, 0 failed, 1 warning in 24.74s** (all 96 collected tests in `tests/` passed).

---

## 11. Integration Readiness Decision & Remaining Blockers

### Decision: **NOT READY FOR PRODUCTION OR REAL-PATIENT INFERENCE** (Ready only for controlled backend contract alignment & authorized synthetic-only testing once blockers are resolved)

### Exact Remaining Blockers
1. **Unresolved Upstream Formulas (8 features):** `health_compliance_rate` plus 7 `health_trend` upstream definitions (`condition_severity_change`, `nutritional_gap_score`, etc.) are missing, preventing live patient feature construction.
2. **Health Trend Leakage & Class Imbalance:** `full_leakage_clearance: false` (upstream `health_trend` criteria unverified) and severe imbalance (`42` `improving` rows; `outperformed_baselines: false` in `model3_health/model_metadata.json`).
3. **Backend-to-ML Validation Mismatches:** `feature_engineering.py` must be aligned with `prediction.py` on strict categorical rejection (422 on unknown categories), `NULLABLE_NUMERIC_FEATURES`, `recorded_condition_count` nullability, and numeric range bounds before live synthetic calls.
4. **Live Synthetic Cloud Verification Pending:** `research_predictions_enabled` is `false` on Render; authorized synthetic-only end-to-end tests (`POST /predict/*`) have not yet returned `200`.
5. **Clinical Validation Not Approved:** All 3 models have `clinical_validation: false`, `test_evaluation_completed: false`, `probability_calibrated: false`, and `deployment_ready: false`.
