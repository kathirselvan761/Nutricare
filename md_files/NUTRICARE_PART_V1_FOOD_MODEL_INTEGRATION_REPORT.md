# NutriCare AI – Part V1: Food Recommendation Model Integration Report

## 1. Integration Preparation Implemented

### FastAPI Backend
- **`backend/app/schemas/ai_prediction.py` & `backend/app/schemas/__init__.py`:**
  - Added `FoodPredictionResult` (`prediction`, `predicted_label` [`"not_ordered"` / `"ordered"`], `order_probability`, `class_probabilities`, `interpretation`, `clinical_use_allowed`, `patient_consumption_allowed`).
  - Added optional `parsed_food_result: Optional[FoodPredictionResult] = None` to `ResearchPredictionResponse` (preserving `prediction_result: dict[str, Any]` and all existing schemas).
- **`backend/app/routers/ai_prediction.py`:**
  - Added `_parse_food_prediction_result()` to map `prediction` (`0` -> `"not_ordered"`, `1` -> `"ordered"`), `class_probabilities["1"]`, and `"Synthetic food ordering prediction. Not nutritional suitability."` on `POST /api/ai/research/predict/food` while preserving `AiPrediction` persistence, patient ownership, and safety gating (`ML_RESEARCH_INFERENCE_ENABLED=false`).
- **`backend/tests/test_ai_prediction.py`:**
  - Added `test_food_prediction_parsed_ordering_labels_mocked` verifying mocked `1` (`ordered`) and `0` (`not_ordered`) responses and `AiPrediction` persistence.

### Android Application
- **`app/src/main/java/com/example/nutricare/model/AiPredictionModels.kt`:**
  - Updated `AiPredictionDomain.FOOD_RECOMMENDATION` description to state accurately: *"Class 0 = Not ordered, Class 1 = Ordered. Predicts ordering behaviour, NOT nutritional suitability."*
  - Added `FoodPredictionResult` and `parsedFoodResult` to `ResearchPredictionResponse`.
- **`app/src/main/java/com/example/nutricare/ui/ai/AiPredictionScreens.kt`:**
  - Updated `FoodRecommendationScreen` output card to render `Predicted Behaviour: Class 1: Ordered` / `Class 0: Not ordered`, `Uncalibrated Order Score`, and non-clinical interpretation when a response is present, while keeping live inference button disabled (`Live Inference Disabled (Research Only)`).
- **`app/src/test/java/com/example/nutricare/AiPredictionPreparationTest.kt`:**
  - Added `repository_parsesMockedFoodOrderingResponse_whenSafetyMockEnabled` using `MockWebServer`.

---

## 2. Verification & Test Results
- **Backend Pytest (`.\venv\Scripts\python.exe -m pytest -v`):** **99 passed, 0 failed, 1 warning in 26.82s** (all mocked for ML endpoints; `ML_RESEARCH_INFERENCE_ENABLED` remained `false`).
- **Android Build & JVM Unit Tests (`.\gradlew.bat assembleDebug testDebugUnitTest`):** **BUILD SUCCESSFUL in 1m 34s** (`45 actionable tasks: 9 executed, 36 up-to-date`).

---

## 3. Explicit Status Distinction

| Stage | Status | Notes |
|---|---|---|
| **Completed Integration Preparation** | **COMPLETE** | Backend 28-feature validation, `FoodPredictionResult` schema/parser, `AiPrediction` persistence, and Android DTO/UI/Repository support are implemented without altering the 50-feature contract or existing portals. |
| **Mock Testing** | **PASSED** | Verified via mocked FastAPI `MLClient` (`test_food_prediction_parsed_ordering_labels_mocked`) and Android `MockWebServer` (`repository_parsesMockedFoodOrderingResponse_whenSafetyMockEnabled`). |
| **Actual Cloud Inference** | **NOT EXECUTED** | No live `POST /predict/food` call was sent to Render; no live HTTP `200` response has been observed from the deployed ML service. |
| **Research Authorization** | **PENDING** | `ML_RESEARCH_INFERENCE_ENABLED` remains `false`; Render `research_predictions_enabled` remains `false`. |
| **Clinical Approval** | **NOT APPROVED** | `clinical_validation: false`, `probability_calibrated: false`, `test_evaluation_completed: false`, `deployment_ready: false`. Model predicts food ordering behaviour only, not nutritional suitability. |
