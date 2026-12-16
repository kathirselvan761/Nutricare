# NutriCare AI – Part V3: Food Recommendation Local End-to-End Test Report

## 1. Files Inspected
- `backend/app/services/food_feature_mapper.py`
- `backend/app/services/feature_engineering.py`
- `backend/app/services/ml_client.py`
- `backend/app/routers/ai_prediction.py`
- `backend/app/schemas/ai_prediction.py`
- `backend/app/models/ai_prediction.py` (`AiPrediction`)
- `backend/app/models/historical.py` (`PatientPreference`) & `backend/app/routers/historical.py`
- `backend/app/models/health_survey.py` & `backend/app/models/diet_survey.py`
- `backend/reports/deployment/training_evidence/06_prepare_patient_features.py` & `12_patient_feature_engineering.py`
- `app/src/main/java/com/example/nutricare/ui/ai/AiPredictionScreens.kt`
- `app/src/main/java/com/example/nutricare/ui/ai/AiPredictionViewModel.kt`
- `md_files/NUTRICARE_PART_V1_FOOD_MODEL_READINESS_REPORT.md`, `md_files/NUTRICARE_PART_V1_FOOD_MODEL_INTEGRATION_REPORT.md`, `md_files/NUTRICARE_PART_V2_FOOD_FEATURE_MAPPING_REPORT.md`

---

## 2. Files Created & Modified
- **Created:**
  - `backend/tests/test_food_local_e2e.py`
  - `md_files/NUTRICARE_PART_V3_FOOD_LOCAL_E2E_TEST_REPORT.md`
- **Modified:**
  - `app/src/test/java/com/example/nutricare/AiPredictionPreparationTest.kt` (added `viewModel_foodErrorState_setsErrorMessage_andKeepsInferenceDisabled`)

---

## 3. Complete Workflow Verification

| Step | Workflow Action | Verification Result | Notes |
|---|---|---|---|
| 1 | Authenticate as a patient (`POST /api/auth/register`) | **PASS** | Bearer access token & `patient_id` issued. |
| 2 | Retrieve Health Survey (`POST` & `GET /api/health-surveys/{patient_id}`) | **PASS** | Created & retrieved verified survey. |
| 3 | Retrieve Diet Survey (`POST` & `GET /api/diet-surveys/{patient_id}`) | **PASS** | Created & retrieved verified survey. |
| 4 | Retrieve Patient Preferences (`PUT` & `GET /api/patients/me/preferences`) | **PASS** | Created & retrieved `fitness_goal` & `cuisine_preferences`. |
| 5–7 | Construct 28 features via `food_feature_mapper.py` + `select_candidate_dish()` | **PASS** | Exact 28 features & `FOOD_FEATURE_NAMES` order verified. |
| 8–10 | Construct `MLClient` request, mock ML response, parse `FoodPredictionResult` | **PASS** | Verified `{"synthetic_data": True, "features": ...}` and `parsed_food_result` (`1: ordered`, `0.82`). |
| 11 | Persist result via `AiPrediction` | **PASS** | Verified 2 persisted `AiPrediction` rows on repeated requests. |
| 12 | Retrieve prediction through authenticated API | **PARTIAL / GAP** | `POST /api/ai/research/predict/food` returns the persisted `ResearchPredictionResponse` directly; **no separate `GET /api/ai/research/predictions` history endpoint exists** in `ai_prediction.py`. |
| 13 | Display result in Android `FoodRecommendationScreen` | **PASS (Mocked)** | Verified loading state, `MOCK DATA • NOT A REAL ML PREDICTION` badge, class `0`/`1` rendering, error state, and `RESEARCH ONLY • NOT A MEDICAL RECOMMENDATION` copy via JVM unit tests. |

---

## 4. Cuisine Preference Weighting Investigation
- **Database Schema:** `PatientPreference.cuisine_preferences` (`backend/app/models/historical.py`) is `ARRAY(Text)` (unweighted list of cuisine names).
- **ML Contract:** `food_recommendation` requires stringified weighted Python dicts (3,451 fitted categories such as `"{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}"`).
- **Training Evidence (`06_prepare_patient_features.py` line 48, `12_patient_feature_engineering.py` line 188):** Both scripts pass `cuisine_preferences` straight through from `NutriRecIndia19M` `users_cleaned.csv`; **no weighting calculation formula exists** in the ML training repository.
- **Action Taken:** Kept `food_feature_mapper.py` strict (rejects unweighted `ARRAY(Text)` lists with `FeatureValidationError`, verified in `test_food_local_e2e.py`), did not modify the database schema, and did not fabricate equal weights.

---

## 5. Mocked Integration Test Coverage (`test_food_local_e2e.py` + `AiPredictionPreparationTest.kt`)
All required scenarios passed locally with mocked HTTP transport and isolated SQLite test DB:
- Complete patient workflow & repeated prediction persistence (`2` `AiPrediction` rows).
- Missing health survey, missing diet survey, missing patient preferences (`404`).
- Unsupported `cuisine_preferences` (unweighted `ARRAY(Text)` rejected), unsupported dish/cuisine rejected.
- Incomplete feature count (`422`), mocked ML timeout (`504`), mocked ML HTTP `500` (`502`), invalid JSON response (`502`).
- Unauthorized request (`401`), patient ownership enforcement (`403` when requesting another patient's UUID).
- Android `FoodRecommendationScreen` loading, mock class `0`/`1`, and error states.

---

## 6. Regression Test Results
- **Backend Pytest (`.\venv\Scripts\python.exe -m pytest -v`):** **108 passed, 0 failed, 1 warning in 25.65s**.
- **Android Build & JVM Unit Tests (`.\gradlew.bat assembleDebug testDebugUnitTest`):** **BUILD SUCCESSFUL in 3m 9s** (`45 actionable tasks: 3 executed, 42 up-to-date`).

---

## 7. Remaining Blockers & Safety Confirmations
- **Remaining Blockers:**
  1. Missing verified weighting rule for converting `PatientPreference.cuisine_preferences` (`ARRAY(Text)`) to ML weighted dictionary strings.
  2. No `GET /api/ai/research/predictions` endpoint exists yet to list historical `AiPrediction` records.
  3. External Render `research_predictions_enabled` remains `false`; live `200` cloud inference has not been tested; `clinical_validation` remains `false`.
- **Safety Confirmations:**
  - **Zero** prediction `POST` requests were sent to Render.
  - `ML_RESEARCH_INFERENCE_ENABLED` remains `false`.
  - No `.joblib` model artifacts were loaded or modified, and the 50-feature contract is untouched.
