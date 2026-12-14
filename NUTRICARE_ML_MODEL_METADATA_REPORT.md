# NutriCare ML Model Metadata Extraction Report

**Generated:** 2026-12-14  
**Workspace Inspected:** `C:\Mini_project\Nutricare`  
**External Metadata Source:** `https://nutricare-new-ml-model.onrender.com` (`/models/*`, `/safety`) and `ml_openapi.json` (`NutriCare AI API` v1.1.0)

> [!IMPORTANT]
> **Critical Finding:** Trained `.joblib`, `.pkl`, and `.pickle` model artifacts and the ML training repository are **not present** in `C:\Mini_project\Nutricare` or `C:\Mini_project`. All verified metadata below is sourced strictly from `ml_openapi.json` and read-only `GET /models/*` and `GET /safety` responses from the deployed ML server. No categorical values, imputer statistics, numeric ranges, or class label meanings have been invented.

---

## 1. Model Artifact Paths

- **Local Workspace Scan (`C:\Mini_project\Nutricare`):** `0` `.joblib`, `.pkl`, or `.pickle` files found.
- **Sibling Directory Scan (`C:\Mini_project`):** Only `.idea` and `Nutricare` exist; no ML training repository is present locally.
- **Deployed Model Identifiers (from `GET /models/*`):**
  - `food_recommendation` (`status: "LOADED"`)
  - `dietary_compliance` (`status: "LOADED"`)
  - `health_trend` (`status: "LOADED"`)
- **Action Required:** Locate and run a Joblib inspection script inside the separate ML training repository (or Render ML service repository) to obtain physical `.joblib` filenames and internal transformer attributes.

---

## 2. Pipeline Structure

Because the `.joblib` files are not in this repository, internal `sklearn.pipeline.Pipeline` step names and `ColumnTransformer` branches cannot be inspected directly. The verified top-level model metadata from `GET /models/{model_name}` is:

| Model Name | Algorithm | Task | Feature Count | Prediction Supported | Probability Supported | Clinical Use Allowed |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| `food_recommendation` | `LightGBM` | `classification` | 28 | `true` | `true` | `false` |
| `dietary_compliance` | `LightGBM` | `regression` | 8 | `true` | `false` | `false` |
| `health_trend` | `XGBoost` | `classification` | 14 | `true` | `true` | `false` |

---

## 3. Numeric Feature Metadata

Internal `SimpleImputer` / scaler / numeric range metadata is **not exposed** by `ml_openapi.json` or `/models/*`. Based on verified feature names from `/models/*`, the following numeric/derived features exist:

- **`food_recommendation` (28 features total):**
  - Numeric / binary indicators: `age`, `calculated_bmi`, `recorded_condition_count`, `condition_status_unknown`, `has_hypertension`, `has_type2_diabetes`, `has_high_cholesterol`, `has_prediabetes`, `has_anemia`, `has_obesity`, `has_lactose_intolerance`, `has_pcos`, `has_ibs`, `has_thyroid`, `has_gluten_intolerance`, `hour_sin`, `hour_cos`
- **`dietary_compliance` (8 features total):**
  - Numeric / calendar features: `health_compliance_rate`, `previous_week_compliance`, `weekly_compliance_change`, `compliance_rolling_3weeks`, `compliance_rolling_4weeks`, `compliance_std_4weeks`, `month`, `week_of_year`
- **`health_trend` (14 features total):**
  - Numeric / quarterly features: `current_bmi`, `bmi_change`, `condition_severity_change`, `nutritional_gap_score`, `compliance_rate`, `compliance_improvement`, `previous_quarter_bmi`, `previous_quarter_compliance`, `quarterly_bmi_difference`, `quarterly_compliance_difference`, `bmi_rolling_2quarters`, `compliance_rolling_2quarters`, `quarter`

**Unverifiable from this workspace:** Expected numeric units/scales (e.g., whether compliance rates are `0.0–1.0` or `0–100`, whether `quarter` is `1–4` or `YYYYQ#`, and whether `hour_sin`/`hour_cos` use 24-hour radians) and any scaling steps.

---

## 4. Categorical Feature Metadata and Complete Categories

From `/models/*`, the categorical / non-numeric-appearing feature names are:
- **`food_recommendation`:** `gender`, `activity_level`, `fitness_goal`, `dietary_restrictions`, `allergies`, `cuisine_preferences`, `dish_name`, `cuisine_type`, `context_time_of_day`, `context_day`, `context_season`
- **`dietary_compliance`:** None explicitly categorical (all 8 are compliance/calendar metrics, though `month`/`week_of_year` representation is unverified).
- **`health_trend`:** `health_trend` (present in `input_features`, type/categories unverified).

**`OneHotEncoder.categories_`, `handle_unknown`, and `OrdinalEncoder` / `LabelEncoder` mappings:**
- **Not extractable** in this repository because the `.joblib` artifacts are absent.
- Must be extracted in the ML training repository using:
  `encoder.categories_`, `encoder.handle_unknown`, and `pipeline.named_steps`.

---

## 5. Imputer Strategies and Statistics

- **Not extractable** in this repository (`0` `.joblib` files present).
- `SimpleImputer.strategy` and `SimpleImputer.statistics_` for numeric and categorical transformers must be inspected in the ML training repository.

---

## 6. Estimator Classes and Target Mappings

Verified from `GET /models/{model_name}`:
- **`food_recommendation`:**
  - `classes`: `[0, 1]`
  - Target meaning: **Unverified** (neither `/models/food_recommendation` nor `ml_openapi.json` defines whether `0`/`1` mean not recommended vs. recommended).
- **`dietary_compliance`:**
  - `task`: `"regression"`, `classes`: `[]`, `probability_supported`: `false`
  - Output range & target transformation: **Unverified** (must be checked in training scripts/artifacts).
- **`health_trend`:**
  - `classes`: `[0, 1, 2]`
  - Target meaning: **Unverified** (no class-index-to-label mapping such as improving/stable/worsening is present in `/models/health_trend` or `ml_openapi.json`).

---

## 7. Prediction Response Schemas

Inspected [ml_openapi.json](file:///C:/Mini_project/Nutricare/ml_openapi.json):
- **Request Schemas (`additionalProperties: false`):**
  - `POST /predict/food`, `POST /predict/compliance`, `POST /predict/health`: `PredictionRequest` (`{"synthetic_data": boolean, "features": object}`) with `HTTPBearer` security.
  - `POST /predict/all`: `CombinedPredictionRequest` (`{"synthetic_data": boolean, "food": object, "compliance": object, "health": object}`) with `HTTPBearer` security.
- **Success Response (`200`):**
  - In `ml_openapi.json`, all four prediction endpoints declare an empty `200` schema (`{}`). Exact output keys (e.g., prediction, probabilities, model version, confidence) are **not documented** in the OpenAPI spec and were not probed via live inference (per safety rules).
- **Error Response (`422`):**
  - `HTTPValidationError`: `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`.

---

## 8. Feature Contract Comparison

Compared the deployed `GET /models/*` `input_features` against [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py):

| Model | Expected Count | Verified Count in `/models/*` | Exact Name & Order Match in `feature_engineering.py` |
| :--- | :---: | :---: | :---: |
| `food_recommendation` | 28 | 28 | Exact match (`FOOD_FEATURE_NAMES`) |
| `dietary_compliance` | 8 | 8 | Exact match (`COMPLIANCE_FEATURE_NAMES`) |
| `health_trend` | 14 | 14 | Exact match (`HEALTH_FEATURE_NAMES`) |
| `combined_all` | 50 | 28 + 8 + 14 = 50 | Exact match |

**Mismatch Note:** Feature *names* and *counts* match 100%, while **data types, categorical vocabularies, missing-value imputation, and numeric ranges/units** remain unverified until the `.joblib` artifacts are inspected in the ML training repository.

---

## 9. Missing or Unverifiable Information

1. Physical `.joblib` model files and training/preprocessing source code (located in a separate ML training repository).
2. `SimpleImputer` strategies and `statistics_` per model.
3. `OneHotEncoder.categories_`, `handle_unknown` behavior, and any scaler (`StandardScaler`, `MinMaxScaler`) parameters.
4. Numeric units and valid ranges (especially `0–1` vs `0–100` for compliance metrics, `quarter` format, `nutritional_gap_score`, `condition_severity_change`).
5. Exact semantic labels for `food_recommendation` `classes: [0, 1]` and `health_trend` `classes: [0, 1, 2]`.
6. Exact `200` JSON response keys for `/predict/food`, `/predict/compliance`, `/predict/health`, and `/predict/all`.

---

## 10. Recommendations for FastAPI Integration

1. **Run Joblib extraction in the ML training repository:** Inspect each `.joblib` pipeline (`named_steps`, `ColumnTransformer.transformers_`, `SimpleImputer.statistics_`, `OneHotEncoder.categories_`, `classes_`) and export a verified JSON schema/dictionary back into this repo.
2. **Document `200` response models on the ML server:** Add Pydantic `response_model` definitions to `/predict/*` in the ML server so `ml_openapi.json` exposes exact output fields.
3. **Keep research safety gates active:** Keep `ML_RESEARCH_INFERENCE_ENABLED=false` by default in [config.py](file:///C:/Mini_project/Nutricare/backend/app/config.py) and continue blocking real patient survey forwarding to `synthetic_data=true` endpoints.
4. **Update `feature_engineering.py` only after Joblib verification:** Once `encoder.categories_` and numeric units are confirmed, add strict enum/range validators and explicit longitudinal history schemas before any real-patient testing.
