# NutriCare AI – Part R: Android AI Prediction Integration Preparation Report

**Project:** `C:\Mini_project\Nutricare`  
**Date:** 2026-12-15  
**Integration Status:** **UI & MVVM ARCHITECTURE PREPARED — LIVE ML MODEL INTEGRATION NOT COMPLETE / NOT ENABLED**

---

## 1. Files Created and Modified

### Created
- [AiPredictionModels.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/model/AiPredictionModels.kt) — `AiPredictionDomain`, `ResearchPredictionRequest`, `ResearchPredictionResponse` (with `predictionResult` inner keys explicitly documented as pending ML team verification), and `AiPredictionUiState`.
- [AiPredictionApiService.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/data/remote/AiPredictionApiService.kt) — prepared Retrofit interface for `/api/ai/research/predict/{food,compliance,health,all}` (gated; not executed).
- [AiPredictionRepository.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/data/AiPredictionRepository.kt) — reuses `SessionManager`, `AiRepository`, and `AiPredictionApiService`; enforces patient session check and live `/api/ai/status` safety check before allowing any prediction `POST`.
- [AiPredictionViewModel.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/ai/AiPredictionViewModel.kt) — manages `AiPredictionUiState`, loading/error/empty/disabled states without fabricating predictions.
- [AiPredictionScreens.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/ui/ai/AiPredictionScreens.kt) — Material 3 development UI screens `FoodRecommendationScreen`, `DietaryComplianceScreen`, and `HealthTrendScreen`.
- [AiPredictionPreparationTest.kt](file:///C:/Mini_project/Nutricare/app/src/test/java/com/example/nutricare/AiPredictionPreparationTest.kt) — unit tests verifying disabled safety blocking (`MockWebServer`) and zero fabricated predictions.

### Modified
- [RetrofitClient.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/data/remote/RetrofitClient.kt) — added `getAiPredictionRepository(context)` reusing the existing `Retrofit` singleton and `AuthInterceptor`.
- [AppNavigation.kt](file:///C:/Mini_project/Nutricare/app/src/main/java/com/example/nutricare/navigation/AppNavigation.kt) — registered `AI_FOOD_RECOMMENDATION`, `AI_DIETARY_COMPLIANCE`, and `AI_HEALTH_TREND` routes while preserving all existing patient, survey, doctor, and admin routes untouched.

---

## 2. Architecture

Follows NutriCare's existing **MVVM + Repository Pattern**:
`AiPredictionScreens` (Compose Material 3) → `AiPredictionViewModel` (`AiPredictionUiState`) → `AiPredictionRepository` (reusing `SessionManager` + `AiRepository` + `AiPredictionApiService`) → `RetrofitClient` singleton (`AuthInterceptor` + `SafeLogger`). No duplicate Retrofit client or `ML_API_KEY` is present on Android.

---

## 3. Screens Prepared

1. **`FoodRecommendationScreen`** (`food_recommendation`, 28 features)
2. **`DietaryComplianceScreen`** (`dietary_compliance`, 8 features)
3. **`HealthTrendScreen`** (`health_trend`, 14 features)

Each screen uses `LightGreenBg`, `DarkGreen`, `BadgeBg`, `FormCard`, and `FormSectionHeader`, handles loading, error (+ Retry), empty, and safety-status states, displays **RESEARCH ONLY • NOT CLINICAL ADVICE** and **LIVE INFERENCE CURRENTLY DISABLED**, and disables the prediction button without fabricating values.

---

## 4. API Integration Status & Safety Safeguards

- **Read-only status check (`GET /api/ai/status`):** Active via `AiRepository`.
- **Prediction endpoints (`POST /api/ai/research/predict/*`):** Defined in `AiPredictionApiService` matching FastAPI's `ResearchPredictionRequest` / `ResearchPredictionResponse` envelope, but **blocked** by `AiPredictionRepository` whenever `research_predictions_enabled` and `patient_predictions_enabled` are `false`, and gated on FastAPI by `ML_RESEARCH_INFERENCE_ENABLED=false`.
- **Zero `POST /predict/*` requests were executed.**

---

## 5. Build & Test Results

- **Android Build & Unit Tests (`.\gradlew.bat assembleDebug testDebugUnitTest`):** **`BUILD SUCCESSFUL`** (all unit tests including `AiPredictionPreparationTest` passed).
- **Backend Regression Tests (`.\venv\Scripts\python.exe -m pytest -v`):** **`92 passed, 0 failed`** (1 unrelated Starlette `BlockingPortal` deprecation warning).

---

## 6. Remaining Dependencies Before Live Model Integration

1. Completion of the Part Q ML team handover (numeric `SimpleImputer` metadata, `200` response schemas, class-label mappings, and `health_trend` leakage resolution).
2. ML server owner enabling `research_predictions_enabled: true` and backend `ML_RESEARCH_INFERENCE_ENABLED=true` for authorized research testing.
3. Wiring inner `predictionResult` fields into `ResearchPredictionResponse` and `AiPredictionScreens` once response schemas are verified.
