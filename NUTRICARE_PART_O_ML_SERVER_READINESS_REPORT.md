# NutriCare AI – Part O: External ML Server Readiness Report

**External ML Server:** `https://nutricare-new-ml-model.onrender.com`  
**Verification Script:** [check_ml_status.py](file:///C:/Mini_project/Nutricare/backend/scripts/check_ml_status.py)  
**Audit Date:** 2026-12-15  
**Safety Status:** Read-only inspection only (`ML_RESEARCH_INFERENCE_ENABLED=false`; zero `POST /predict/*` calls executed; no Render settings modified; no `ML_API_KEY` exposed)

---

## 1. Server Health (`GET /health`)

- **Initial attempt:** Timed out after `AI_READ_TIMEOUT_SECONDS=25.0` due to Render cold start (`"error": "ML server request timed out"`).
- **Warm check (immediately following):**
  - `available`: `true`
  - `status`: `"healthy"`
  - `project`: `"NutriCare AI"`
  - `total_models`: `3`
  - `loaded_models`: `3`
  - `failed_models`: `0`
  - `clinical_use_allowed`: `false`

---

## 2. Model Availability (`GET /models`)

`total_models: 3`, `loaded_models: 3`, `total_input_features: 50`, `clinical_use_allowed: false`:

| Model | Status | Algorithm | Task | Feature Count | Clinical Use Allowed |
| :--- | :--- | :--- | :--- | :---: | :---: |
| `food_recommendation` | `LOADED` | `LightGBM` | `classification` | 28 | `false` |
| `dietary_compliance` | `LOADED` | `LightGBM` | `regression` | 8 | `false` |
| `health_trend` | `LOADED` | `XGBoost` | `classification` | 14 | `false` |

---

## 3. Safety Configuration (`GET /safety`)

- `mode`: `"RESEARCH_ONLY"`
- `clinical_deployment`: `"NOT APPROVED"`
- `clinical_use_allowed`: `false`
- `patient_predictions_enabled`: `false`
- `patient_consumption_allowed`: `false`
- `research_predictions_enabled`: `false`
- `research_authentication_required`: `true`
- Verification flags: `nutrition_verification: "PENDING"`, `allergen_verification: "PENDING"`, `doctor_approval: "PENDING"`, `clinical_validation: "PENDING"`, `fresh_independent_holdout: "PENDING"`
- `message`: `"This system is a research prototype. Do not use predictions to prescribe diets or medical treatment."`

---

## 4. Authentication Configuration Status

- **`ML_API_KEY` configured in backend environment:** `True` (verified via boolean check without displaying the secret).
- **Header construction:** Verified in [ml_client.py](file:///C:/Mini_project/Nutricare/backend/app/services/ml_client.py) (`Authorization: Bearer <ML_API_KEY>`), with zero token logging.
- **Local research gate:** `ML_RESEARCH_INFERENCE_ENABLED` remains `False`.

---

## 5. Remaining Blockers

1. **External `/safety` Gate Closed:** `research_predictions_enabled` is `false` on `https://nutricare-new-ml-model.onrender.com`.
2. **Local Research Gate Closed:** `ML_RESEARCH_INFERENCE_ENABLED` is `false` in the NutriCare backend.
3. **Cold-Start Latency:** Render free-tier cold start exceeded `AI_READ_TIMEOUT_SECONDS=25.0` on the first request; callers should warm `/health` or expect occasional cold-start timeouts.
4. **Unresolved Contract Details:** Numeric `SimpleImputer` metadata, `200` response schemas, class-label semantics (`[0, 1]`, `[0, 1, 2]`), and the `health_trend` input-feature leakage question remain pending from the ML developer.

---

## 6. Can Authorized Synthetic Inference Testing Begin?

**No — blocked until explicit authorization and gate activation:**
- Even though the ML server is healthy (`3/3` models `LOADED`), `ML_API_KEY` is configured, and synthetic fixtures/scripts are ready, both the external ML server (`research_predictions_enabled: false`) and the local backend (`ML_RESEARCH_INFERENCE_ENABLED=false`) currently block inference.
- Authorized synthetic testing can begin only after the ML owner enables `research_predictions_enabled: true` on Render and explicitly authorizes setting `ML_RESEARCH_INFERENCE_ENABLED=true` for a controlled synthetic-only test run.
