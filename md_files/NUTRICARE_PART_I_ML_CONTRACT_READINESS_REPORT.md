# NutriCare AI – Part I: ML Contract Readiness Report

**Project:** `C:\Mini_project\Nutricare`  
**Backend:** `C:\Mini_project\Nutricare\backend`  
**Audit Date:** 2026-12-14  
**Readiness Status:** **READY FOR CONTROLLED SYNTHETIC-DATA CONTRACT TESTING ONLY (NOT READY FOR REAL-PATIENT OR CLINICAL INFERENCE)**

---

## 1. Inspected Artifacts

- [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py)
- [ml_client.py](file:///C:/Mini_project/Nutricare/backend/app/services/ml_client.py)
- [ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/app/routers/ai_prediction.py)
- [complete_categorical_values.json](file:///C:/Mini_project/Nutricare/backend/complete_categorical_values.json)
- [ml_openapi.json](file:///C:/Mini_project/Nutricare/ml_openapi.json)
- [NUTRICARE_PART_H_NUMERIC_METADATA_REPORT.md](file:///C:/Mini_project/Nutricare/NUTRICARE_PART_H_NUMERIC_METADATA_REPORT.md)

---

## 2. Verification Summary (Tasks 1–9)

| Check | Result | Details |
| :--- | :--- | :--- |
| **1. 50 Feature Names & Ordering** | **PASS** | `FOOD_FEATURE_NAMES` (28) + `COMPLIANCE_FEATURE_NAMES` (8) + `HEALTH_FEATURE_NAMES` (14) = **50** exact features matching deployed `/models/*`. |
| **2. 12 Categorical Features** | **PASS** | `11` (`food_recommendation`) + `0` (`dietary_compliance`) + `1` (`health_trend`) = **12** verified against `complete_categorical_values.json` (`missing_in_contract=[]`, `0` duplicates, `0` blanks, `handle_unknown="ignore"`). |
| **3. 38 Numeric Feature Types** | **PASS (Types)** / **UNVERIFIED (Ranges)** | All 38 numeric/binary features enforce `int`/`float` (rejecting `bool`, `str`, `None`) and `0`/`1` binary checks. Training-time `SimpleImputer` stats, units, and ranges remain `UNVERIFIED`. |
| **4. Missing / Incomplete Metadata** | **BLOCKER** | Missing numeric `SimpleImputer.strategy`/`statistics_`, scaling parameters, target class labels (`[0, 1]`, `[0, 1, 2]`), `dietary_compliance` output range, and `200` response schemas (`{}` in `ml_openapi.json`). |
| **5. MLClient Request Wrappers** | **PASS** | `predict_food`, `predict_compliance`, `predict_health` send `{"synthetic_data": true, "features": ...}`; `predict_all` sends `{"synthetic_data": true, "food": ..., "compliance": ..., "health": ...}` matching `ml_openapi.json` (`additionalProperties: false`). |
| **6. Bearer Auth & Secret Safety** | **PASS** | `Authorization: Bearer <ML_API_KEY>` attached in `MLClient._build_headers()`; tokens are never logged or returned in API errors/responses. |
| **7. Response Parsing Safety** | **PASS** | `MLClient._post_predict` parses JSON `dict` verbatim without assuming undocumented keys; `ai_prediction.py` safely reads optional `model_version` via `.get("model_version")` and stores/returns raw `prediction_result`. |
| **8. Persistence & Error Handling** | **PASS** | `AiPrediction` row is committed only after `MLClient` succeeds (`patient_id`, `model_name`, `model_version`, `input_snapshot`, `prediction_result`, `prediction_status="success"`, `execution_time`). Failures (`422`/`502`/`503`/`504`) persist `0` rows. |
| **9. `health_trend` Leakage Review** | **UNRESOLVED CONCERN** | `health_trend` (`['declining', 'improving', 'stable']`) is both the **model name/target** (`classes: [0, 1, 2]`) and one of its **14 input features**. Kept in `HEALTH_FEATURE_NAMES` as required; ML developer must confirm whether the input represents the prior quarter's trend or target leakage. |

---

## 3. Checklist Before Synthetic Cloud Inference

1. **ML Server Safety & Auth:**
   - Provision valid `ML_API_KEY` in backend `.env` (never commit secrets).
   - Coordinate with ML server owner to enable `research_predictions_enabled=true` on `GET /safety` for the research environment.
   - Set `ML_RESEARCH_INFERENCE_ENABLED=true` **only** in the controlled research environment (`false` remains default).
2. **Contract Confirmations Needed from ML Developer:**
   - Confirm whether `health_trend` input feature is prior-quarter trend or target leakage.
   - Obtain `SimpleImputer` strategies/statistics, numeric units/ranges (`0–1` vs `0–100`), and `hour_sin`/`hour_cos` formula.
   - Obtain `200` response schemas and human-readable mappings for `food_recommendation` (`[0, 1]`) and `health_trend` (`[0, 1, 2]`).
3. **Real-Patient Guardrail:**
   - Continue blocking real patient survey forwarding (`synthetic_data=false` or omitted `override_features` -> `422`) until historical tables, preference inputs, and clinical approvals are complete.

---

## 4. Backend Regression Test Results

Ran `.\venv\Scripts\python.exe -m pytest -v` in `C:\Mini_project\Nutricare\backend`:
- **86 passed, 0 failed** (1 unrelated Starlette `BlockingPortal` deprecation warning), including all `test_ai_prediction.py`, `test_ai_status.py`, auth, session, survey, doctor approval, doctor portal, and admin auth suites.

---

## 5. Safety Confirmation

- `ML_RESEARCH_INFERENCE_ENABLED=false` remains unchanged.
- Zero live prediction requests were sent; no model artifacts, database tables, or Android files were modified.
