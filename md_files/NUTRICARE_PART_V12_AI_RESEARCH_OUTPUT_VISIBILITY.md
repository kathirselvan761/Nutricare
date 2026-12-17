# NutriCare AI – Part V12: AI Research Output Visibility Improvements

**Status:** PASS (`pytest`: 118 passed, 0 failed; Android `assembleDebug testDebugUnitTest`: `BUILD SUCCESSFUL`)  
**Safety Compliance:** `ML_RESEARCH_INFERENCE_ENABLED=false` unchanged; zero Render prediction POST calls; zero model artifact edits; zero fake prediction records or fabricated cuisine weights; Section 9 doctor-authored recommendation workflow untouched.

---

## 1. Files Modified

- `backend/app/schemas/ai_prediction.py` (added optional `dish_name` and `cuisine_type` to `FoodPredictionHistoryItem`)
- `backend/app/routers/ai_prediction.py` (added `_extract_snapshot_text` and shared `build_food_prediction_history_item` helper; updated `GET /api/ai/research/predictions`)
- `backend/app/routers/doctor.py` (reused `build_food_prediction_history_item` in `GET /api/doctors/patients/{patient_id}/ai-research/food-predictions`)
- `backend/tests/test_doctor_patient_research_access.py` (added `test_food_prediction_history_extracts_candidate_dish_safely`)
- `app/src/main/java/com/example/nutricare/model/AiPredictionModels.kt` (added optional `dishName` and `cuisineType` to `FoodPredictionHistoryItem`)
- `app/src/main/java/com/example/nutricare/ui/doctor/DoctorPatientDetailsScreen.kt` (updated Section 8 research display & empty state; Section 9 preserved intact)
- `app/src/test/java/com/example/nutricare/DoctorPatientDetailsIntegrationTest.kt` (updated test for `dish_name`/`cuisine_type` present + null backward compatibility)
- `md_files/NUTRICARE_PART_V12_AI_RESEARCH_OUTPUT_VISIBILITY.md` (this report)

---

## 2. API Changes

- **`FoodPredictionHistoryItem`** (returned by both `GET /api/ai/research/predictions` and `GET /api/doctors/patients/{patient_id}/ai-research/food-predictions`):
  - Added optional `dish_name: Optional[str] = None`
  - Added optional `cuisine_type: Optional[str] = None`
- Values are extracted strictly from `row.input_snapshot.get("dish_name")` and `row.input_snapshot.get("cuisine_type")` via `_extract_snapshot_text`.
- The full `input_snapshot` (including sensitive patient health attributes such as `age`, `calculated_bmi`, or condition flags) is **never** exposed in the response.
- Backward compatible when `input_snapshot` lacks `dish_name` or `cuisine_type` (returns `null`).

---

## 3. Android UI Changes

Updated Section 8 in `DoctorPatientDetailsScreen.kt`:
- **Title:** `8. AI Food Recommendation Research Results`
- **Warning Banner:** `AI RESEARCH OUTPUT – NOT A MEDICAL RECOMMENDATION` + `"These predictions describe synthetic ordering behaviour only. They do not establish nutritional suitability, medical safety, or dietary appropriateness."`
- **Prediction Cards:** Display `Candidate Dish` (when available), `Cuisine Type` (when available), `Class 1: ORDERED – Predicted synthetic ordering behaviour.` / `Class 0: NOT ORDERED – Predicted synthetic ordering behaviour.`, `interpretation`, `Uncalibrated probability: XX.XX%`, and `Recorded` timestamp.
- **Empty State:** Displays `"No AI research predictions are currently available for this patient."`, explains `"Predictions are unavailable because research inference is currently disabled and the model requires an approved synthetic-data inference workflow."`, and provides a `Refresh AI Results` button.
- **Section 9:** Preserved completely untouched and independently usable.

---

## 4. Test Results

- **Backend (`.\venv\Scripts\python.exe -m pytest -v`):**
  - **118 passed, 0 failed** (3 Starlette/AnyIO deprecation warnings).
  - Verified `dish_name` and `cuisine_type` extraction on both doctor and patient history endpoints, `None` fallback when absent, and exclusion of `input_snapshot` and health attributes.
- **Android (`.\gradlew.bat assembleDebug testDebugUnitTest`):**
  - **BUILD SUCCESSFUL** (exit code `0`).
  - Verified `FoodPredictionHistoryItem` Gson parsing both with and without `dish_name`/`cuisine_type` alongside Section 9 recommendations.

---

## 5. Safety Checks

- `ML_RESEARCH_INFERENCE_ENABLED=false` remains unchanged.
- Zero Render prediction POST requests made.
- No trained `.joblib` model artifacts modified.
- No fabricated cuisine weights or fake prediction records created.
- No conversion or approval button between Section 8 (AI Research) and Section 9 (Doctor-Authored Recommendations).

---

## 6. Remaining Model Integration Blockers

1. **Inference Policy Gate:** `ML_RESEARCH_INFERENCE_ENABLED=false` and the ML server's `synthetic_data=true` requirement block real patient inference.
2. **`cuisine_preferences` Encoding Mismatch:** The trained `OneHotEncoder` expects 3,451 exact stringified weighted dictionaries, whereas `PatientPreference` stores unweighted `ARRAY(String)` values.
3. **Candidate-Classifier Architecture:** The Food model classifies one supplied `(dish_name, cuisine_type)` pair per call and cannot generate food names or meal plans without an authorized candidate-scoring orchestrator.
