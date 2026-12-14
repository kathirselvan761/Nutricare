# NutriCare AI – Part Q: ML Team Integration Handover

**Prepared By:** NutriCare Backend & Android Integration Team  
**Target Audience:** NutriCare ML Model Development Team & ML Server Owner  
**External ML Server:** `https://nutricare-new-ml-model.onrender.com`  
**Date:** 2026-12-15  
**Current Safety State:** `ML_RESEARCH_INFERENCE_ENABLED=false` (backend) | `research_predictions_enabled=false`, `clinical_use_allowed=false` (ML server)

---

## 1. Project Architecture

- **Android Client:** Kotlin + Jetpack Compose + Material 3 + MVVM + Repository Pattern (Retrofit + OkHttp + Keystore-encrypted Bearer sessions).
- **Backend API:** Python FastAPI + SQLAlchemy + Pydantic (`C:\Mini_project\Nutricare\backend`).
- **Database:** Supabase PostgreSQL (`users`, `patient_sessions`, `doctors`, `doctor_patient_assignments`, `health_surveys`, `diet_surveys`, `ai_predictions`, `patient_preferences`, `patient_food_logs`, `patient_weekly_compliance`, `patient_quarterly_health_snapshots`).
- **External ML Service:** FastAPI ML server on Render (`https://nutricare-new-ml-model.onrender.com`) hosting 3 loaded models in `RESEARCH_ONLY` mode (`clinical_deployment: "NOT APPROVED"`).

---

## 2. Completed Backend Integration

- **Phase 1 AI Status Integration ([ai.py](file:///C:/Mini_project/Nutricare/backend/app/routers/ai.py), [ai_service.py](file:///C:/Mini_project/Nutricare/backend/app/services/ai_service.py)):** Async `httpx` integration for `/health`, `/models`, `/safety`, and `/api/ai/status`.
- **Phase 2 ML Client & Safety Gates ([ml_client.py](file:///C:/Mini_project/Nutricare/backend/app/services/ml_client.py), [ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/app/routers/ai_prediction.py)):**
  - Request wrappers match `ml_openapi.json` (`{"synthetic_data": true, "features": ...}` and `{"synthetic_data": true, "food": ..., "compliance": ..., "health": ...}`).
  - `Authorization: Bearer <ML_API_KEY>` attached from environment config without logging secrets.
  - Double safety gate (`ML_RESEARCH_INFERENCE_ENABLED` + live `GET /safety` `research_predictions_enabled`).
  - Real patient survey forwarding to `synthetic_data=true` endpoints blocked (`422`).
- **Categorical Contract ([complete_categorical_values.json](file:///C:/Mini_project/Nutricare/backend/complete_categorical_values.json), [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py)):** All 12 categorical features (3,723 entries) validated dynamically with `handle_unknown="ignore"` and no manual one-hot encoding.
- **Database & Persistence:** `003_ai_predictions.sql` and `004_historical_data.sql` verified in Supabase PostgreSQL; `AiPrediction` records commit only on successful inference (`0` rows saved on failure).
- **Controlled Synthetic Test Assets:** [synthetic_ml_fixtures.json](file:///C:/Mini_project/Nutricare/backend/scripts/synthetic_ml_fixtures.json), [check_ml_status.py](file:///C:/Mini_project/Nutricare/backend/scripts/check_ml_status.py), [run_synthetic_prediction_check.py](file:///C:/Mini_project/Nutricare/backend/scripts/run_synthetic_prediction_check.py).

---

## 3. Model Feature Requirements (50 Total Features Verified)

- **`food_recommendation` (`LightGBM`, classification, 28 features):** 11 categorical (`OneHotEncoder`, `handle_unknown="ignore"`) + 17 numeric/binary.
- **`dietary_compliance` (`LightGBM`, regression, 8 features):** 0 categorical + 8 numeric.
- **`health_trend` (`XGBoost`, classification, 14 features):** 1 categorical (`health_trend`: `['declining', 'improving', 'stable']`) + 13 numeric.

---

## 4. Missing Numeric Metadata (ML Team Action Required)

Please fill in the missing columns for all **38 numeric features** directly from your `.joblib` pipelines (`SimpleImputer`, scalers, and training scripts). Do not omit units or ranges.

| # | Model Name | Feature Name | Data Type | Unit | Expected Min / Max | `SimpleImputer` Strategy | `SimpleImputer` Statistic | Scaling Method | Transformation Formula | Feature Calculation Formula | Actual Training Data Source |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `food_recommendation` | `age` | *TBD* | *TBD (years?)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 2 | `food_recommendation` | `calculated_bmi` | *TBD* | *TBD ($\text{kg/m}^2$?)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 3 | `food_recommendation` | `recorded_condition_count` | *TBD* | *TBD (count)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 4 | `food_recommendation` | `condition_status_unknown` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 5 | `food_recommendation` | `has_hypertension` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 6 | `food_recommendation` | `has_type2_diabetes` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 7 | `food_recommendation` | `has_high_cholesterol` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 8 | `food_recommendation` | `has_prediabetes` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 9 | `food_recommendation` | `has_anemia` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 10 | `food_recommendation` | `has_obesity` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 11 | `food_recommendation` | `has_lactose_intolerance` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 12 | `food_recommendation` | `has_pcos` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 13 | `food_recommendation` | `has_ibs` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 14 | `food_recommendation` | `has_thyroid` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 15 | `food_recommendation` | `has_gluten_intolerance` | *TBD* | *TBD (0/1)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 16 | `food_recommendation` | `hour_sin` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 17 | `food_recommendation` | `hour_cos` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 18 | `dietary_compliance` | `health_compliance_rate` | *TBD* | *TBD (0–1 vs 0–100)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 19 | `dietary_compliance` | `previous_week_compliance` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 20 | `dietary_compliance` | `weekly_compliance_change` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 21 | `dietary_compliance` | `compliance_rolling_3weeks` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 22 | `dietary_compliance` | `compliance_rolling_4weeks` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 23 | `dietary_compliance` | `compliance_std_4weeks` | *TBD* | *TBD (ddof=0 vs 1?)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 24 | `dietary_compliance` | `month` | *TBD* | *TBD (1–12?)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 25 | `dietary_compliance` | `week_of_year` | *TBD* | *TBD (1–53?)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 26 | `health_trend` | `current_bmi` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 27 | `health_trend` | `bmi_change` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 28 | `health_trend` | `condition_severity_change` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 29 | `health_trend` | `nutritional_gap_score` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 30 | `health_trend` | `compliance_rate` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 31 | `health_trend` | `compliance_improvement` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 32 | `health_trend` | `previous_quarter_bmi` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 33 | `health_trend` | `previous_quarter_compliance` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 34 | `health_trend` | `quarterly_bmi_difference` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 35 | `health_trend` | `quarterly_compliance_difference` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 36 | `health_trend` | `bmi_rolling_2quarters` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 37 | `health_trend` | `compliance_rolling_2quarters` | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 38 | `health_trend` | `quarter` | *TBD* | *TBD (1–4 vs YYYYQ#)* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |

*(Also please confirm the exact serialization rule for `cuisine_preferences` stringified score dicts.)*

---

## 5. Prediction Response Requirements

In `ml_openapi.json`, `200` responses for all four prediction endpoints are currently empty (`{}`). Please provide exact Pydantic response schemas and verified JSON examples for:
1. `POST /predict/food`
2. `POST /predict/compliance`
3. `POST /predict/health`
4. `POST /predict/all`

For each endpoint, specify:
- Prediction field name(s) and output data type(s)
- Probability / confidence field name(s) (if returned)
- Nullability of each field
- Error response schemas (`401`, `403`, `422`, `503`)
- Example successful `200` JSON response

---

## 6. Class-Label Confirmation (Training Pipeline Evidence Required)

Please provide verified mappings from training code/artifacts for:
- **`food_recommendation` (`classes: [0, 1]`):** Exact semantic meaning of `0` and `1` + whether probabilities correspond to `[P(class=0), P(class=1)]`.
- **`health_trend` (`classes: [0, 1, 2]`):** Exact semantic meaning of `0`, `1`, and `2` + probability ordering.
- **`dietary_compliance` (regression):** Expected output unit/range (e.g., `0.0–1.0` vs `0–100`) and whether any target transform/inverse transform is applied.

---

## 7. Target Leakage Investigation (`health_trend` Input Feature)

`health_trend` (`['declining', 'improving', 'stable']`) is both the model/target name and one of the 14 input features. Please provide:
- Training dataset feature construction code showing how the `health_trend` input column is computed
- Target variable definition
- Train/test splitting method (e.g., chronological/patient-grouped vs random split)
- Pipeline evidence confirming whether it is strictly lagged from the prior quarter
- ML developer's final decision (keep as lagged input vs. retrain/remove leakage in ML repo)

---

## 8. Deployment Authorization Checklist (For ML Server Owner)

Before controlled synthetic inference testing can begin, the ML server owner must explicitly confirm all items below:
- [ ] Research inference is permitted (`research_predictions_enabled: true` on `GET /safety`)
- [ ] Synthetic-only testing (`synthetic_data: true`) is permitted
- [ ] HTTP Bearer authentication requirements confirmed for `POST /predict/*`
- [ ] Approved test endpoints listed (`POST /predict/food`, `/predict/compliance`, `/predict/health`, `/predict/all`)
- [ ] Confirmation that `clinical_deployment` remains `"NOT APPROVED"`, `clinical_use_allowed` remains `false`, and `patient_predictions_enabled` / `patient_consumption_allowed` remain `false`

---

## 9. Final Sign-Off Checklist

- [ ] 38-feature numeric preprocessing table completed by ML team
- [ ] `200` JSON response schemas & examples added/supplied for all 4 `/predict/*` endpoints
- [ ] Class-label mappings (`[0, 1]`, `[0, 1, 2]`, regression scale) verified from training code
- [ ] `health_trend` target-leakage investigation signed off
- [ ] ML server owner authorization checklist signed off
- [ ] Controlled synthetic test run (`run_synthetic_prediction_check.py --confirm-authorized`) executed and verified against `ai_predictions`

**Latest Backend Regression Test Result:** `92 passed, 0 failed` (`.\venv\Scripts\python.exe -m pytest -v`).
