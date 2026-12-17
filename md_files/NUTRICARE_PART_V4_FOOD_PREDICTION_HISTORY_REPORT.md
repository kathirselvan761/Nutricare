# NutriCare AI – Part V4: Food Recommendation Prediction History Report

## 1. Files Inspected
- `backend/app/models/ai_prediction.py` (`AiPrediction`)
- `backend/app/routers/ai_prediction.py`
- `backend/app/schemas/ai_prediction.py`
- `app/src/main/java/com/example/nutricare/data/AiPredictionRepository.kt`
- `app/src/main/java/com/example/nutricare/ui/ai/AiPredictionViewModel.kt`
- `app/src/main/java/com/example/nutricare/model/AiPredictionModels.kt`
- `app/src/main/java/com/example/nutricare/ui/ai/AiPredictionScreens.kt`

---

## 2. Files Created & Modified
- **Created:**
  - `backend/tests/test_food_prediction_history.py`
  - `md_files/NUTRICARE_PART_V4_FOOD_PREDICTION_HISTORY_REPORT.md`
- **Modified (Backend):**
  - `backend/app/schemas/ai_prediction.py` (added `FoodPredictionHistoryItem` and `FoodPredictionHistoryResponse`)
  - `backend/app/schemas/__init__.py` (exported new schemas)
  - `backend/app/routers/ai_prediction.py` (added `GET /api/ai/research/predictions`)
- **Modified (Android):**
  - `app/src/main/java/com/example/nutricare/model/AiPredictionModels.kt` (added `FoodPredictionHistoryItem`, `FoodPredictionHistoryResponse`, and history UI state fields)
  - `app/src/main/java/com/example/nutricare/data/remote/AiPredictionApiService.kt` (added `getFoodPredictionHistory`)
  - `app/src/main/java/com/example/nutricare/data/AiPredictionRepository.kt` (added `fetchFoodPredictionHistory`)
  - `app/src/main/java/com/example/nutricare/ui/ai/AiPredictionViewModel.kt` (added `loadFoodPredictionHistory` and `loadMoreFoodPredictionHistory`)
  - `app/src/main/java/com/example/nutricare/ui/ai/AiPredictionScreens.kt` (added `"Prediction History (Research Only)"` section on `FoodRecommendationScreen` with loading, empty, error + Retry, history cards, and `Load More` pagination)
  - `app/src/test/java/com/example/nutricare/AiPredictionPreparationTest.kt` (added `viewModel_foodHistory_handlesEmpty_successPagination_errorAndRetry`)

---

## 3. API Endpoint & Response Structure

### `GET /api/ai/research/predictions`
- **Query Parameters:** `limit` (`1..100`, default `20`), `offset` (`>= 0`, default `0`) — invalid values return HTTP `422`.
- **Filtering & Ordering:** Filters `AiPrediction.patient_id == current_user.id` and `AiPrediction.model_name == "food_recommendation"`, ordered newest first (`created_at DESC, id DESC`).
- **Response (`FoodPredictionHistoryResponse`):**
  - `items`: list of `FoodPredictionHistoryItem` (`prediction_id`, `model_name`, `prediction_status`, `predicted_class`, `predicted_label`, `prediction_probability`, `interpretation`, `research_only: true`, `clinical_use_allowed: false`, `created_at`)
  - `total`, `limit`, `offset`, `has_more`, `research_only: true`, `safety_notice`
- **Data Minimization:** `input_snapshot` is intentionally omitted from history responses.

---

## 4. Android Integration Details
- Uses existing `RetrofitClient`, `SessionManager`, `AiPredictionRepository`, `AiPredictionViewModel`, and `FoodRecommendationScreen`.
- Displays previous prediction entries (class `0: Not ordered` / `1: Ordered`, uncalibrated probability when present, `createdAt` timestamp, and `RESEARCH ONLY • NOT A MEDICAL RECOMMENDATION`).
- Supports loading, empty history, success, API error + `Retry`, and `Load More` pagination states while keeping local `MOCK DATA` preview buttons intact.

---

## 5. Security Verification
- Unauthenticated requests return HTTP `401`.
- Non-patient roles are rejected with HTTP `403`.
- Patients can retrieve only their own `food_recommendation` predictions; other patients' records and non-food models (`health_trend`, `dietary_compliance`) are excluded.

---

## 6. Test & Build Results
- **Backend Pytest (`.\venv\Scripts\python.exe -m pytest -v`):** **110 passed, 0 failed, 1 warning in 49.79s** (includes `test_food_prediction_history.py`).
- **Android Build & JVM Unit Tests (`.\gradlew.bat assembleDebug testDebugUnitTest`):** **BUILD SUCCESSFUL in 3m 9s** (`45 actionable tasks: 8 executed, 37 up-to-date`).

---

## 7. Remaining Blockers & Safety Confirmation
- **Cuisine Preference Blocker:** Weighted `cuisine_preferences` conversion from `PatientPreference.cuisine_preferences` (`ARRAY(Text)`) remains unresolved; no weights were fabricated and `food_feature_mapper.py` remains strict.
- **Safety Confirmation:**
  - `ML_RESEARCH_INFERENCE_ENABLED` remains `false`.
  - **Zero** prediction `POST` requests were sent to Render.
  - No `.joblib` model artifacts were loaded or modified, and the 50-feature contract is untouched.
