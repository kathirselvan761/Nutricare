# NutriCare AI – P1 Synthetic Food Research Profile Fix Report

## 1. Root Cause & Fix
- **File Modified:** `backend/app/services/food_research_predictor.py`
- **Issue:** `_SYNTHETIC_PROFILES["vegetarian_weight_loss_profile"]["features"]["allergies"]` was `"none"`, which is not in `complete_categorical_values.json["models"]["food_recommendation"]["categorical_features"]["allergies"]["accepted_fitted_values"]`.
- **Verified Categorical Inspection:** Inspected `complete_categorical_values.json` for `food_recommendation`. All other categorical features in both `_SYNTHETIC_PROFILES` (`gender`, `activity_level`, `fitness_goal`, `dietary_restrictions`, `context_time_of_day`, `context_day`, `context_season`, `cuisine_preferences`) matched `accepted_fitted_values`; the exact training category for unknown/unspecified allergies is `"unknown"`.
- **Correction:** Updated `"allergies": "none"` to `"allergies": "unknown"` in `_SYNTHETIC_PROFILES["vegetarian_weight_loss_profile"]`.
- **Safety Preserved:** `ML_RESEARCH_INFERENCE_ENABLED=false` untouched; categorical validation untouched; no model artifacts or training data modified; synthetic-only enforcement (`synthetic_data=true`) preserved.

---

## 2. Automated Tests
- **File Updated:** `backend/tests/test_synthetic_food_research_predictor.py`
  - Added `test_all_synthetic_profiles_validate_and_execute_real_model` testing both `default_research_profile` and `vegetarian_weight_loss_profile` (28 features built, numeric & categorical validation, actual LightGBM model execution, class `0`/`1` and `class_probabilities` summing to `1.0`, persistence & history retrieval).
  - Added unsupported categorical override test (`{"allergies": "invalid_allergen"}` -> `422`) alongside invalid `synthetic_profile_id`, `dish_name`, `cuisine_type`, and out-of-range numeric override tests.
- **Full Backend Test Run (`pytest -v`):** **`130 passed, 0 failed`** (`2m21s`).

---

## 3. Live FastAPI & Supabase Verification
- `GET /api/ai/research/food-catalog` -> **HTTP 200**: returned both `default_research_profile` and `vegetarian_weight_loss_profile`.
- `POST /api/ai/research/food-prediction` (`default_research_profile`, `aloo gobi`, `ambiguous`) -> **HTTP 200**:
  - `predicted_class`: `0` (`not_ordered`), `class_probabilities`: `{"0": 0.518915, "1": 0.481085}`
- `POST /api/ai/research/food-prediction` (`vegetarian_weight_loss_profile`, `dal makhani`, `north_indian`) -> **HTTP 200**:
  - `predicted_class`: `0` (`not_ordered`), `class_probabilities`: `{"0": 0.541193, "1": 0.458807}`
- `GET /api/doctors/patients/{patient_id}/ai-research/food-predictions` -> **HTTP 200**: `total: 2`, `dishes: ['dal makhani', 'aloo gobi']`.

---

## 4. Android Emulator Verification (`emulator-5554`)
- Opened **Doctor Portal → My Patients → POne Live Patient → Section 8**.
- Opened Profile dropdown and confirmed both profiles selectable:
  - `Synthetic Adult (Hypertension, Lightly Active)`
  - `Synthetic Adult (Vegetarian, Weight Loss)`
- Selected `Synthetic Adult (Vegetarian, Weight Loss)` and tapped `Run Prediction` -> rendered `Latest Prediction: aloo gobi (ambiguous)` and `Class 0: NOT ORDERED (48.07%)`, refreshing research history.
- Verified **Section 8B (Nutritional Recommendation Engine)** and **Section 9 (Doctor-Authored Dietary Recommendation)** remain intact and unchanged.
- Cleaned up temporary Supabase test accounts (`CLEANED_P1_USERS: 2`).
