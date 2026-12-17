# NutriCare AI – Part P: ML Metadata Completion Audit Report

**Project:** `C:\Mini_project\Nutricare`  
**Backend:** `C:\Mini_project\Nutricare\backend`  
**Audit Date:** 2026-12-15  
**Safety Status:** `ML_RESEARCH_INFERENCE_ENABLED=false` (unchanged; zero `POST /predict/*` calls executed; no Render settings modified; no `ML_API_KEY` exposed)

---

## 1. Verified Information (With Evidence Sources)

| Area | Verified Fact | Evidence / Source |
| :--- | :--- | :--- |
| **Feature Names & Ordering (50)** | `food_recommendation` (28), `dietary_compliance` (8), `health_trend` (14) | `GET /models/*` (`input_features`) & [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py) |
| **Categorical Features (12)** | 3,723 fitted entries across `11` food + `0` compliance + `1` health trend; `OneHotEncoder(handle_unknown="ignore")`, `manual_one_hot_encoding_required: false` | [complete_categorical_values.json](file:///C:/Mini_project/Nutricare/backend/complete_categorical_values.json) |
| **Request Schemas** | Individual `POST /predict/{food,compliance,health}` → `PredictionRequest` (`synthetic_data`, `features`); `POST /predict/all` → `CombinedPredictionRequest` (`synthetic_data`, `food`, `compliance`, `health`); both `additionalProperties: false`, `HTTPBearer` | [ml_openapi.json](file:///C:/Mini_project/Nutricare/ml_openapi.json) & [ml_client.py](file:///C:/Mini_project/Nutricare/backend/app/services/ml_client.py) |
| **Model Loading & Safety** | All 3 models `LOADED` on Render; `mode: "RESEARCH_ONLY"`, `clinical_deployment: "NOT APPROVED"`, `research_predictions_enabled: false`, `research_authentication_required: true` | Live `GET /health`, `/models`, `/safety` via [check_ml_status.py](file:///C:/Mini_project/Nutricare/backend/scripts/check_ml_status.py) |
| **Historical DB & Persistence** | `ai_predictions` (`003`) & `patient_preferences`, `patient_food_logs`, `patient_weekly_compliance`, `patient_quarterly_health_snapshots` (`004`) verified in Supabase | Live read-only PostgreSQL `information_schema` checks (Parts D & L) |

---

## 2. Numeric Preprocessing Metadata (All 38 Numeric Features)

No `.joblib` artifacts or numeric preprocessing JSON files exist in `C:\Mini_project\Nutricare`. Therefore, **imputation strategy, imputation statistics, and scaling/transformation steps are `UNVERIFIED` for all 38 numeric features**.

### A. `food_recommendation` (17 Numeric Features)

| Feature | Type | Unit | Expected Range | Imputation Strategy / Stat | Scaling / Transform | Source / Formula |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `age` | `int` | years | `1..120` (survey); ML clip `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | `HealthSurvey.age` |
| `calculated_bmi` | `float` | $\text{kg/m}^2$ | `> 0` (upper/lower `UNVERIFIED`) | `UNVERIFIED` | `UNVERIFIED` | `round(weight_kg / ((height_cm / 100) ** 2), 2)` |
| `recorded_condition_count` | `int` | count | `>= 0` (`UNVERIFIED` max) | `UNVERIFIED` | `UNVERIFIED` | `extract_condition_flags(HealthSurvey.diagnosed_conditions)` |
| `condition_status_unknown` | `int` | binary | `{0, 1}` | `UNVERIFIED` | `UNVERIFIED` | `1` if `diagnosed_conditions is None`, else `0` |
| 11 `has_*` condition flags | `int` | binary | `{0, 1}` | `UNVERIFIED` | `UNVERIFIED` | Alias match in `HealthSurvey.diagnosed_conditions` |
| `hour_sin`, `hour_cos` | `float` | radians (`UNVERIFIED`) | `[-1.0, 1.0]` (`UNVERIFIED`) | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` (missing context) |

### B. `dietary_compliance` (8 Numeric Features)

| Feature | Type | Unit | Expected Range | Imputation Strategy / Stat | Scaling / Transform | Source / Formula |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `health_compliance_rate`, `previous_week_compliance`, `weekly_compliance_change`, `compliance_rolling_3weeks`, `compliance_rolling_4weeks`, `compliance_std_4weeks` | `float` (`UNVERIFIED`) | `UNVERIFIED` (`0–1` vs `0–100`) | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | `patient_weekly_compliance` (formula `UNVERIFIED`) |
| `month`, `week_of_year` | `int` (`UNVERIFIED`) | calendar / ISO week | `UNVERIFIED` (`1–12`, `1–53`) | `UNVERIFIED` | `UNVERIFIED` | `patient_weekly_compliance` |

### C. `health_trend` (13 Numeric Features)

| Feature | Type | Unit | Expected Range | Imputation Strategy / Stat | Scaling / Transform | Source / Formula |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `current_bmi` | `float` | $\text{kg/m}^2$ | `> 0` (`UNVERIFIED` bounds) | `UNVERIFIED` | `UNVERIFIED` | `calculate_bmi()` / `patient_quarterly_health_snapshots` |
| `bmi_change`, `previous_quarter_bmi`, `quarterly_bmi_difference`, `bmi_rolling_2quarters` | `float` (`UNVERIFIED`) | $\text{kg/m}^2$ (`UNVERIFIED`) | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | `patient_quarterly_health_snapshots` (`bmi_change` vs `quarterly_bmi_difference` `UNVERIFIED`) |
| `compliance_rate`, `compliance_improvement`, `previous_quarter_compliance`, `quarterly_compliance_difference`, `compliance_rolling_2quarters` | `float` (`UNVERIFIED`) | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | `patient_quarterly_health_snapshots` (`UNVERIFIED`) |
| `condition_severity_change`, `nutritional_gap_score` | `float` (`UNVERIFIED`) | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` | `UNVERIFIED` (external scoring required) |
| `quarter` | `int` (`UNVERIFIED`) | quarter index | `UNVERIFIED` (`1–4` vs `YYYYQ#`) | `UNVERIFIED` | `UNVERIFIED` | `patient_quarterly_health_snapshots` |

---

## 3. Prediction Response Contracts & Output Interpretation

- **`ml_openapi.json` Status:** `POST /predict/food`, `/predict/compliance`, `/predict/health`, and `/predict/all` all define empty `{}` schemas for `200` responses (`422` uses `HTTPValidationError`). Exact `200` JSON response keys are **undocumented / unavailable**.
- **Model Output Interpretation (Evidence: `GET /models/*`):**
  - `food_recommendation`: `classification`, `classes: [0, 1]`, `prediction_supported: true`, `probability_supported: true` — semantic meaning of `0` vs `1` is **UNVERIFIED**.
  - `dietary_compliance`: `regression`, `classes: []`, `prediction_supported: true`, `probability_supported: false` — output range/unit (`0–1` vs `0–100`) and target transforms are **UNVERIFIED**.
  - `health_trend`: `classification`, `classes: [0, 1, 2]`, `prediction_supported: true`, `probability_supported: true` — semantic meaning of `0`/`1`/`2` is **UNVERIFIED**.

---

## 4. Health Trend Leakage Investigation

- **Status:** **`UNRESOLVED`** (training pipeline source code is not in this repository).
- **Evidence Observed:** `health_trend` (`['declining', 'improving', 'stable']`) is listed as an input feature in `GET /models/health_trend` and `complete_categorical_values.json`, while the model itself predicts `health_trend` (`classes: [0, 1, 2]`).
- **Required Evidence:** Training-pipeline code confirming whether the `health_trend` input column is strictly lagged from the previous quarter or represents target leakage. Feature contract was not modified.

---

## 5. Feature Engineering & Android/Backend vs. ML Mismatches

Reviewed [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py), [ml_client.py](file:///C:/Mini_project/Nutricare/backend/app/services/ml_client.py), [complete_categorical_values.json](file:///C:/Mini_project/Nutricare/backend/complete_categorical_values.json), [synthetic_ml_fixtures.json](file:///C:/Mini_project/Nutricare/backend/scripts/synthetic_ml_fixtures.json), and [test_ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/tests/test_ai_prediction.py):
1. **Casing & Token Mismatches:** Surveys/Android store Title Case (`"Female"`, `"Moderately Active"`, `"Gluten-free"`, `"Peanuts"`), whereas the ML encoders expect lowercase snake_case / pipe-delimited tokens (`"female"`, `"moderately_active"`, `"no_gluten"`, `"eggs|milk"`). `build_food_features()` currently joins `dietary_restrictions` and `allergies` with `", "` instead of `"|"`.
2. **Context & Preference Encoding:** `context_time_of_day` (`"7"`..`"23"`), `context_day` (`"0"`..`"6"`), `cuisine_preferences` (stringified Python dict of weights), and `hour_sin`/`hour_cos` are not yet captured or serialized in Android/backend survey flows.
3. **Historical Scoring Formulas:** `health_compliance_rate`, `condition_severity_change`, `nutritional_gap_score`, and `health_trend` have database columns (`004_historical_data.sql`) but lack approved calculation formulas.

---

## 6. Required Information from ML Teammates

1. Export numeric `SimpleImputer.strategy`, `SimpleImputer.statistics_`, and any scaler parameters from the 3 `.joblib` pipelines.
2. Document exact `200` JSON response schemas for all 4 `/predict/*` endpoints in `ml_openapi.json`.
3. Provide verified class-label mappings for `food_recommendation` (`[0, 1]`), `health_trend` (`[0, 1, 2]`), and `dietary_compliance` output range.
4. Provide training-pipeline evidence resolving the `health_trend` target-leakage question.
5. Confirm formulas/units for `hour_sin`/`hour_cos`, compliance rate & std dev, `condition_severity_change`, `nutritional_gap_score`, and `cuisine_preferences` serialization.

---

## 7. Readiness Decision & Regression Test Results

- **Readiness Decision:** **Ready for controlled synthetic-data testing ONLY once the ML owner enables `research_predictions_enabled: true` on Render, authorizes `ML_RESEARCH_INFERENCE_ENABLED=true`, and supplies the missing numeric/output/leakage metadata.** Not ready for real-patient or clinical inference.
- **Backend Regression Tests:** Ran `.\venv\Scripts\python.exe -m pytest -v` in `C:\Mini_project\Nutricare\backend` → **92 passed, 0 failed** (1 unrelated Starlette `BlockingPortal` deprecation warning).
