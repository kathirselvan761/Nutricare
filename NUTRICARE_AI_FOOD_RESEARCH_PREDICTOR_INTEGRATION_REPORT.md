# NutriCare AI – Food Recommendation Research Predictor Integration Report

## 1. Executive Summary
Section 8 (**AI Food Recommendation Research Results**) in the NutriCare Android Doctor Portal is now fully functional and backed by the trained Food Recommendation LightGBM pipeline (`backend/deployments/model1_food/food_recommendation_model.joblib`, 28 features) using **strictly synthetic research inputs only**. Real patient survey data (`HealthSurvey`, `DietSurvey`, `PatientPreference`) is never sent to the ML model, global `ML_RESEARCH_INFERENCE_ENABLED` remains `false`, and Section 8B (Nutritional Recommendation Engine) and Section 9 (Doctor-Authored Dietary Recommendation) remain completely separate.

---

## 2. Model & Environment Audit
- **Model Artifact:** `backend/deployments/model1_food/food_recommendation_model.joblib` (581,801 bytes)
- **Model Type:** `Pipeline([('preprocessor', ColumnTransformer), ('classifier', LGBMClassifier)])` (`model_name`: `"optimized_lightgbm"`, `target`: `"ordered"`)
- **Feature Contract:** 28 features total (17 numeric features with median imputation + 11 categorical features with `OneHotEncoder`)
- **Output Classes:**
  - `Class 0` (`"not_ordered"`): Predicted synthetic ordering behaviour — not ordered
  - `Class 1` (`"ordered"`): Predicted synthetic ordering behaviour — ordered
  - `class_probabilities`: Uncalibrated probabilities `{"0": float, "1": float}`
- **Render ML Server Check:** `GET https://nutricare-new-ml-model.onrender.com/safety` returned HTTP `200` with `mode: "RESEARCH_ONLY"` and `research_predictions_enabled: false`. Therefore, synthetic-only research inference was integrated directly against the verified local `food_recommendation_model.joblib` artifact under an explicit separate flag (`ML_SYNTHETIC_FOOD_RESEARCH_ENABLED`), leaving `ML_RESEARCH_INFERENCE_ENABLED=false` untouched.

---

## 3. Backend Implementation
### Files Modified / Created
1. `backend/app/config.py`
   - Preserved `ML_RESEARCH_INFERENCE_ENABLED=false`.
   - Added `ML_SYNTHETIC_FOOD_RESEARCH_ENABLED` (boolean) and `FOOD_RECOMMENDATION_MODEL_PATH`.
2. `backend/app/services/food_research_predictor.py` (new)
   - `get_synthetic_food_catalog()`: Returns verified 58 `dish_names`, 12 `cuisine_types`, and documented training-compatible `synthetic_profiles` (`default_research_profile`, `vegetarian_weight_loss_profile`).
   - `build_synthetic_food_features(...)`: Assembles 28 synthetic features from documented profiles + selected candidate `dish_name` and `cuisine_type`, then validates all 28 features via `validate_synthetic_features("food_recommendation", ...)`.
   - `run_synthetic_food_model(features)`: Loads `food_recommendation_model.joblib` via `joblib.load` and executes `model.predict(df)` and `model.predict_proba(df)`, returning `prediction`, `predicted_label`, `class_probabilities`, `interpretation`, `synthetic_data=True`, `clinical_use_allowed=False`, and `patient_consumption_allowed=False`.
3. `backend/app/schemas/ai_prediction.py` & `backend/app/schemas/__init__.py`
   - Added `SyntheticFoodPredictionRequest`, `SyntheticFoodPredictionResponse`, and `FoodCatalogResponse`.
4. `backend/app/routers/ai_prediction.py`
   - `GET /api/ai/research/food-catalog`: Authenticated endpoint returning verified candidate dishes, cuisines, and synthetic profiles.
   - `POST /api/ai/research/food-prediction`: Enforces `ML_SYNTHETIC_FOOD_RESEARCH_ENABLED`, rejects `synthetic_data=false` with HTTP `403`, enforces patient/doctor-assignment/admin authorization, validates all 28 synthetic features (HTTP `422` on invalid dish/cuisine/profile/overrides), executes the trained model, persists `AiPrediction`, and returns structured prediction metadata without exposing `input_snapshot`.

---

## 4. Android Doctor Portal Section 8 Implementation
### Files Modified
1. `app/src/main/java/com/example/nutricare/model/AiPredictionModels.kt`
   - Added `SyntheticProfileOption`, `FoodCatalogResponse`, `SyntheticFoodPredictionRequest`, and `SyntheticFoodPredictionResponse`.
2. `app/src/main/java/com/example/nutricare/data/remote/DoctorApiService.kt`
   - Added `GET api/ai/research/food-catalog` and `POST api/ai/research/food-prediction`.
3. `app/src/main/java/com/example/nutricare/data/DoctorRepository.kt`
   - Added `getSyntheticFoodCatalog()` and `runSyntheticFoodPrediction(...)`.
4. `app/src/main/java/com/example/nutricare/ui/doctor/DoctorPortalViewModel.kt`
   - Added catalog loading, dish/cuisine/profile selection state, `runSyntheticFoodPrediction(patientId)`, loading/error states, and automatic history refresh.
5. `app/src/main/java/com/example/nutricare/ui/doctor/DoctorPatientDetailsScreen.kt`
   - Updated Section 8 with:
     - Permanent warning banner: `"AI RESEARCH OUTPUT – NOT A MEDICAL RECOMMENDATION. These predictions describe synthetic food-ordering behaviour only. They do not establish nutritional suitability, medical safety, or dietary appropriateness."`
     - **Run Synthetic Research Prediction** card (synthetic profile dropdown, candidate dish dropdown, cuisine type dropdown, `Run Prediction` button with loading indicator, `Refresh AI Results` button, inline error display, and latest prediction summary).
     - **Research Prediction History** cards with `View Prediction Details` `AlertDialog`.
   - Section 8B and Section 9 remain completely unchanged and independent.

---

## 5. Automated Test Results
- **Backend (`pytest -v`):** `129 passed, 0 failed` (including 7 new tests in `backend/tests/test_synthetic_food_research_predictor.py` covering auth, catalog, real LightGBM model execution + persistence + history, unassigned doctor/cross-patient 403, `synthetic_data=false` 403 rejection, invalid dish/cuisine/profile/overrides 422, and disabled flag 503).
- **Android Build & Doctor Unit Tests:**
  - `.\gradlew.bat assembleDebug`: `BUILD SUCCESSFUL`
  - `.\gradlew.bat testDebugUnitTest --tests "com.example.nutricare.DoctorSyntheticFoodResearchTest" --tests "com.example.nutricare.DoctorPatientDetailsIntegrationTest"`: `BUILD SUCCESSFUL` (both tests passed).

---

## 6. Live End-to-End & Emulator Verification
- **Live FastAPI + Supabase PostgreSQL (`http://127.0.0.1:8000`):**
  - `POST /api/doctors/login` -> `200`
  - `GET /api/ai/research/food-catalog` -> `200` (`58` dishes, `12` cuisines)
  - `POST /api/ai/research/food-prediction` (`aloo gobi`, `ambiguous`, `synthetic_data=true`) -> `200`, `predicted_class=0` (`not_ordered`), `class_probabilities={"0": 0.518915, "1": 0.481085}`, persisted to Supabase `ai_predictions`
  - `GET /api/doctors/patients/{patient_id}/ai-research/food-predictions` -> `200` (`total: 1`)
  - `POST /api/ai/research/food-prediction` (`synthetic_data=false`) -> `403`
- **Android Emulator (`emulator-5554`):**
  - Installed updated `app-debug.apk` with `adb reverse tcp:8000 tcp:8000`.
  - Logged into Doctor Portal, opened `My Patients -> Live Synth Patient -> Section 8`.
  - Verified safety warning, profile/dish/cuisine selectors, `Run Prediction`, `Refresh AI Results`, `Latest Prediction: aloo gobi (ambiguous) / Class 0: NOT ORDERED (48.11%)`, and `Research Prediction History` rendering.
- **Cleanup:** Removed temporary test Doctor, Patient, Assignment, Session, and `AiPrediction` records from Supabase PostgreSQL (`CLEANED_USERS: 2`).
