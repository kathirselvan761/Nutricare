# NutriCare AI – Part N: Controlled Synthetic Inference Preparation

**Project:** `C:\Mini_project\Nutricare`  
**Backend:** `C:\Mini_project\Nutricare\backend`  
**Date:** 2026-12-15  
**Safety Status:** `ML_RESEARCH_INFERENCE_ENABLED=false` (unchanged; zero live prediction requests executed; no secrets exposed)

---

## 1. Configuration Audit

Inspected [config.py](file:///C:/Mini_project/Nutricare/backend/app/config.py), [.env.example](file:///C:/Mini_project/Nutricare/backend/.env.example), [ml_client.py](file:///C:/Mini_project/Nutricare/backend/app/services/ml_client.py), [ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/app/routers/ai_prediction.py), and [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py):
- **`ML_API_KEY`:** Read strictly from `os.getenv("ML_API_KEY", "").strip() or None` in `config.py`; left empty in `.env.example`; never hardcoded or logged.
- **HTTP Bearer Auth:** `MLClient._build_headers()` attaches `Authorization: Bearer <ML_API_KEY>` only when `self.api_key` is set.
- **Default Research Safety Gate:** `ML_RESEARCH_INFERENCE_ENABLED` defaults to `false` in both `config.py` and `.env.example`.

---

## 2. Synthetic Test Fixtures

Created [synthetic_ml_fixtures.json](file:///C:/Mini_project/Nutricare/backend/scripts/synthetic_ml_fixtures.json) containing independently generated synthetic-only payloads (`synthetic_data: true`, zero real patient data):
- `food_recommendation`: 28 features wrapped in `{"synthetic_data": true, "features": {...}}` using exact fitted lowercase/snake_case categories from `complete_categorical_values.json`.
- `dietary_compliance`: 8 features wrapped in `{"synthetic_data": true, "features": {...}}`.
- `health_trend`: 14 features wrapped in `{"synthetic_data": true, "features": {...}}` using exact fitted `"improving"`.
- `combined_all`: 50 features wrapped in `{"synthetic_data": true, "food": {...}, "compliance": {...}, "health": {...}}`.
- Explicit `unverified_numeric_fields_notice` embedded in the fixture file documenting that numeric ranges/units (`hour_sin`/`hour_cos`, compliance scales, quarterly formulas) remain unverified.

---

## 3. Cloud Testing Scripts

- **Read-Only Status Script:** [check_ml_status.py](file:///C:/Mini_project/Nutricare/backend/scripts/check_ml_status.py) — queries `GET /health`, `GET /models`, and `GET /safety` concurrently (`fetch_ai_health`, `fetch_ai_models`, `fetch_ai_safety`). Never calls `POST /predict/*`.
- **Guarded Synthetic Prediction Script:** [run_synthetic_prediction_check.py](file:///C:/Mini_project/Nutricare/backend/scripts/run_synthetic_prediction_check.py) — **not executed** for predictions; enforces 4 independent guards before any `POST`:
  1. Explicit `--confirm-authorized` CLI flag (verified: running without it exits with code `1` and `BLOCKED: Pass --confirm-authorized only after ML owner approval.`).
  2. `config.ML_RESEARCH_INFERENCE_ENABLED is True`.
  3. `config.ML_API_KEY` is configured (never printed).
  4. Live `GET /safety` confirms `available == True` and `research_predictions_enabled == True`.

---

## 4. Safety & Error Handling Verification

| Scenario | Verified Backend Behavior |
| :--- | :--- |
| Missing `ML_API_KEY` | `MLClient._build_headers()` omits `Authorization` header cleanly; ML server `401`/`403` maps to `502` (`MLClientError`). |
| Unauthorized ML service | `401`/`403` from ML server raises `MLClientError(502, "ML server rejected inference authentication")`; `0` DB rows saved. |
| Connection timeout | `httpx.TimeoutException` maps to `504` (`"ML inference request timed out"`); `0` DB rows saved. |
| Invalid request / features | `FeatureValidationError` or ML `422` maps to `422`; `0` DB rows saved. |
| Disabled research inference | `ML_RESEARCH_INFERENCE_ENABLED=false` or `/safety` `research_predictions_enabled=false` raises `503`; `0` DB rows saved. |
| Invalid response JSON | Non-JSON or non-dict response maps to `502`; `0` DB rows saved. |

---

## 5. Pre-Inference Checklist & Remaining Blockers

Before executing `run_synthetic_prediction_check.py --confirm-authorized`:
1. Confirm numeric `SimpleImputer` metadata, units/ranges, and `health_trend` leakage status with the ML developer.
2. Obtain `200` prediction response schemas and class-label mappings (`[0, 1]`, `[0, 1, 2]`, regression scale).
3. Obtain explicit ML owner authorization, provision `ML_API_KEY` in `.env`, enable `research_predictions_enabled=true` on the ML server, and set `ML_RESEARCH_INFERENCE_ENABLED=true` only for the authorized research run.
4. Verify `AiPrediction` (`003_ai_predictions.sql`) persistence on synthetic test outputs after authorized run.

---

## 6. Regression Test Results

Updated [test_ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/tests/test_ai_prediction.py) (`test_missing_api_key_omits_auth_header_and_synthetic_fixtures_valid`) and ran `.\venv\Scripts\python.exe -m pytest -v` in `C:\Mini_project\Nutricare\backend`:
- **92 passed, 0 failed** (1 unrelated Starlette `BlockingPortal` deprecation warning).
