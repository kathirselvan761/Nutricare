# NutriCare AI – Part V2: Food Survey-to-ML Feature Mapping Report

## 1. Files Inspected
- **Backend:** `backend/app/services/feature_engineering.py`, `backend/complete_categorical_values.json`, `backend/reports/deployment/food_recommendation_categorical_values.json`, `backend/reports/deployment/feature_engineering/food_numeric_statistics.json`, `backend/reports/deployment/preprocessing/food_preprocessing.json`, `backend/deployments/model1_food/model_metadata.json`, `backend/reports/deployment/ml_api_reference/prediction.py`
- **Android:** `HealthSurvey.kt`, `DietSurvey.kt`, `AiPredictionModels.kt`, `AiPredictionScreens.kt`

---

## 2. Files Created & Modified
- **Created:**
  - `backend/app/services/food_feature_mapper.py`
  - `backend/tests/test_food_feature_mapper.py`
  - `md_files/NUTRICARE_PART_V2_FOOD_FEATURE_MAPPING_REPORT.md`
- **Modified:** None to existing models, 50-feature contract, Android screens, or unrelated Patient/Doctor/Admin/Compliance/Health Trend functionality.

---

## 3. Exact Category Mappings Implemented (`food_feature_mapper.py`)

Every mapped value is validated directly against `complete_categorical_values.json` (`food_recommendation`); unsupported values raise `FeatureValidationError` (HTTP `422`) rather than being silently replaced:

| # | Feature | Fitted Count | Mapping Logic |
|---|---|---|---|
| 1 | `gender` | 3 | Trim + lowercase (`Female` -> `female`, `Male` -> `male`, `Other` -> `other`). |
| 2 | `activity_level` | 4 | Snake-case normalization (`Moderately Active` -> `moderately_active`, etc.). |
| 3 | `fitness_goal` | 5 | Snake-case normalization (`Lose Weight` -> `lose_weight`, etc.). |
| 4 | `dietary_restrictions` | 116 | Maps display tokens (`Gluten-free` -> `no_gluten`, `Dairy-free` -> `no_dairy`, `Low-Sodium` -> `low_sodium`, `Low-GI` -> `low_gi`, `Vegetarian` -> `vegetarian`, etc., including `DietSurvey.food_preference == "Vegetarian"`), then matches the exact fitted `\|`-delimited token set. |
| 5 | `allergies` | 39 | Maps allergen tokens (`Peanuts` -> `peanuts`, `Eggs` -> `eggs`, `Tree Nuts` -> `tree_nuts`, `None`/empty -> `unknown`), then matches the exact fitted `\|`-delimited token set. |
| 6 | `cuisine_preferences` | 3,451 | Accepts exact fitted stringified Python dict or matching `dict[str, float]` verified via `ast.literal_eval` against fitted entries; rejects unweighted lists. |
| 7 | `dish_name` | 58 | Verified via `select_candidate_dish()` against the 58 fitted dishes. |
| 8 | `cuisine_type` | 12 | Verified via `select_candidate_dish()` against the 12 fitted cuisines. |
| 9 | `context_time_of_day` | 17 | Validates integer hour (`7..23`) against fitted strings (`"7"`..`"23"`). |
| 10 | `context_day` | 7 | Maps `0..6` or weekday names (`Monday`..`Sunday`) to `"0"`..`"6"`. |
| 11 | `context_season` | 8 | Snake-case normalization against the 8 fitted seasons (`winter`, `winter_onset`, `summer`, etc.). |

---

## 4. Candidate Dish Selection Method
- `get_verified_candidate_catalog()` exposes the exact `58` verified `dish_name` values and `12` verified `cuisine_type` values from `complete_categorical_values.json`.
- `select_candidate_dish(dish_name, cuisine_type)` normalizes and verifies both fields against the fitted catalog, rejecting any unverified dish or cuisine. No dishes are invented, and ordering probability is never treated as nutritional suitability.

---

## 5. Numeric Feature Construction & Missing-Data Handling (17 Numeric Features)
- `age`: from `HealthSurvey.age` (positive number required).
- `calculated_bmi`: `calculate_bmi(height_cm, weight_kg)` (positive `height_cm` & `weight_kg` required).
- `recorded_condition_count`, `condition_status_unknown`, and `has_*` (11 flags): via `extract_condition_flags(health_survey.diagnosed_conditions)`. When `diagnosed_conditions is None`, **`recorded_condition_count` is preserved as `None`** (`condition_status_unknown = 1`) for the pipeline's median `SimpleImputer(add_indicator=True)`.
- `hour_sin`, `hour_cos`: computed from verified `context_time_of_day` hour (`sin(2*pi*h/24)`, `cos(2*pi*h/24)`), bounded in `[-1, 1]`.
- Final 28-feature dict is validated via `validate_synthetic_features("food_recommendation", assembled)` guaranteeing exact `FOOD_FEATURE_NAMES` count (`28`) and ordering, and matches `MLClient.predict_food()` (`{"synthetic_data": True, "features": ...}`).

---

## 6. Test Results
- **Backend Pytest (`.\venv\Scripts\python.exe -m pytest -v`):** **105 passed, 0 failed, 1 warning in 130.38s** (includes all 5 new test methods in `tests/test_food_feature_mapper.py` using local fixtures and `httpx.MockTransport` — zero live prediction calls).
- **Android Build & JVM Unit Tests (`.\gradlew.bat assembleDebug testDebugUnitTest`):** **BUILD SUCCESSFUL in 1m 57s**.

---

## 7. Safety & Remaining Blockers
- `ML_RESEARCH_INFERENCE_ENABLED` remains `false`; zero live `POST` prediction requests were sent to Render.
- **Remaining Blockers:**
  1. `PatientPreference.cuisine_preferences` in PostgreSQL is currently `ARRAY(Text)` without numeric weights; weighted `cuisine_preferences` dicts must be supplied when mapping from live user preferences.
  2. External Render `research_predictions_enabled` remains `false`; live `200` cloud inference has not been executed.
  3. Clinical deployment remains `NOT APPROVED`.
