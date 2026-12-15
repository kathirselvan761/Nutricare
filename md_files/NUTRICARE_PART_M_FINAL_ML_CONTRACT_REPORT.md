# NutriCare AI – Part M: Final ML Metadata and Prediction Contract Report

**Project:** `C:\Mini_project\Nutricare`  
**Backend:** `C:\Mini_project\Nutricare\backend`  
**Audit Date:** 2026-12-15  
**Safety Status:** `ML_RESEARCH_INFERENCE_ENABLED=false` (unchanged; no live cloud predictions executed; no ML models modified)

---

## 1. Verified Metadata

From [ml_openapi.json](file:///C:/Mini_project/Nutricare/ml_openapi.json), [complete_categorical_values.json](file:///C:/Mini_project/Nutricare/backend/complete_categorical_values.json), and read-only `GET /models/*` & `GET /safety` inspections:
- **50 Input Feature Names & Ordering:**
  - `food_recommendation` (`LightGBM`, `classification`): 28 features (`17` numeric/binary + `11` categorical).
  - `dietary_compliance` (`LightGBM`, `regression`): 8 features (`8` numeric + `0` categorical).
  - `health_trend` (`XGBoost`, `classification`): 14 features (`13` numeric + `1` categorical).
- **12 Categorical Features (3,723 fitted entries):** All verified in `complete_categorical_values.json` (`0` duplicates, `0` empty values, `OneHotEncoder(handle_unknown="ignore")`, `manual_one_hot_encoding_required: false`).
- **Request Contracts (`additionalProperties: false`):**
  - `POST /predict/food`, `/predict/compliance`, `/predict/health` → `{"synthetic_data": bool, "features": object}` + `HTTPBearer`.
  - `POST /predict/all` → `{"synthetic_data": bool, "food": object, "compliance": object, "health": object}` + `HTTPBearer`.
- **Safety Flags (`/safety`):** `mode: "RESEARCH_ONLY"`, `clinical_deployment: "NOT APPROVED"`, `clinical_use_allowed: false`, `patient_predictions_enabled: false`, `research_predictions_enabled: false`, `research_authentication_required: true`.

---

## 2. Missing Metadata

No numeric preprocessing metadata file exists in `C:\Mini_project\Nutricare` (only `ml_openapi.json` and `complete_categorical_values.json` are present). Still missing from the ML training repository:
1. **`SimpleImputer` strategies & `statistics_`** for all 38 numeric features.
2. **Numeric scaling / transformation steps** (`StandardScaler`, `MinMaxScaler`, etc.) and exact training-time dtypes.
3. **Numeric units, bounds & formulas:**
   - `hour_sin` / `hour_cos` formula and divisor
   - `health_compliance_rate` formula and scale (`0.0–1.0` vs `0–100`)
   - `compliance_std_4weeks` (`ddof=0` vs `ddof=1`)
   - `condition_severity_change`, `nutritional_gap_score`, `bmi_change` vs `quarterly_bmi_difference`, `compliance_improvement` vs `quarterly_compliance_difference`
   - `month`, `week_of_year`, and `quarter` exact numeric encodings
   - `cuisine_preferences` score-dict serialization rule

---

## 3. Response Contract Status

- **`200` Success Responses:** In `ml_openapi.json`, `/predict/food`, `/predict/compliance`, `/predict/health`, and `/predict/all` declare empty `{}` schemas for `200`. Exact output field names (e.g., prediction key, probabilities, confidence, model version) remain **unverified**.
- **`422` Validation Errors:** Defined via `HTTPValidationError` (`{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`).
- **Backend Handling:** [ml_client.py](file:///C:/Mini_project/Nutricare/backend/app/services/ml_client.py) parses JSON `dict` responses verbatim without assuming undocumented keys; [ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/app/routers/ai_prediction.py) safely uses `.get("model_version")` and stores/returns `prediction_result` as `JSONB`/`dict[str, Any]`.

---

## 4. Class-Label Status

| Model | Task | Verified Metadata (`classes`) | Target Semantic Mapping Status |
| :--- | :--- | :--- | :--- |
| `food_recommendation` | `classification` | `[0, 1]` | **UNVERIFIED** (no training metadata mapping `0`/`1` to labels) |
| `dietary_compliance` | `regression` | `[]` | **UNVERIFIED** (output scale `0–1` vs `0–100` and target transforms unknown) |
| `health_trend` | `classification` | `[0, 1, 2]` | **UNVERIFIED** (no training metadata mapping `0`/`1`/`2` to improving/stable/declining) |

---

## 5. Target Leakage Investigation Status (`health_trend`)

- **Observation:** `health_trend` (`['declining', 'improving', 'stable']`) is listed as both the **model/target name** (`classes: [0, 1, 2]`) and **one of the 14 input features** in `GET /models/health_trend` and `complete_categorical_values.json`.
- **Action Taken:** Retained `health_trend` in `HEALTH_FEATURE_NAMES` without modifying the trained model.
- **Evidence Needed from ML Developer:** Confirm from training scripts whether the `health_trend` input column represents a strictly lagged *prior-quarter* trend (with temporal split verification) or unintended target leakage.

---

## 6. Backend Compatibility

- **Compatible as implemented:** [ml_client.py](file:///C:/Mini_project/Nutricare/backend/app/services/ml_client.py), [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py), [ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/app/routers/ai_prediction.py), and [ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/app/models/ai_prediction.py) (`AiPrediction`) already handle the `PredictionRequest`/`CombinedPredictionRequest` wrappers, Bearer auth, `complete_categorical_values.json` validation, generic `dict` response parsing, and `ML_RESEARCH_INFERENCE_ENABLED=false` gating without assuming undocumented response keys.
- **Required before real-patient assembly (no undocumented changes made):** Add numeric range/imputer validators and survey-to-ML label mappers once the ML developer supplies the missing metadata.

---

## 7. Remaining Blockers

1. Numeric `SimpleImputer` strategies/statistics, scaling metadata, and numeric units/formulas from the ML training repository.
2. Verified `200` prediction response schemas and class-label mappings (`[0, 1]`, `[0, 1, 2]`, and regression range).
3. Resolution of the `health_trend` target-leakage question.
4. `ML_API_KEY` provisioning and explicit authorization to enable `research_predictions_enabled=true` on the ML server and `ML_RESEARCH_INFERENCE_ENABLED=true` in a controlled research environment.

---

## 8. Readiness for Controlled Synthetic Inference & Test Results

- **Readiness Status:** **Backend contract, request wrappers, categorical validation, persistence, and safety gates are READY for controlled synthetic-data testing** once `ML_API_KEY` and `/safety` research flags are enabled and the remaining ML developer metadata (`SimpleImputer`, response schemas, class labels, and `health_trend` leakage check) is confirmed. **NOT READY** for real-patient or clinical inference.
- **Regression Tests:** Ran `.\venv\Scripts\python.exe -m pytest -v` in `C:\Mini_project\Nutricare\backend` → **91 passed, 0 failed** (1 unrelated Starlette `BlockingPortal` deprecation warning).
