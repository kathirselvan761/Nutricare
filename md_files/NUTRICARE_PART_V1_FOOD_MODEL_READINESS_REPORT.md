# NutriCare AI – Part V1: Food Recommendation Model Readiness Report

## 1. Files Inspected
- **Backend:** `backend/app/services/feature_engineering.py`, `backend/app/services/ml_client.py`, `backend/app/routers/ai_prediction.py`, `backend/app/schemas/ai_prediction.py`, `backend/app/models/ai_prediction.py`, `backend/app/config.py`
- **ML Reference & Artifacts:** `backend/deployments/model1_food/model_metadata.json`, `backend/reports/deployment/food_recommendation_categorical_values.json`, `backend/reports/deployment/feature_engineering/food_numeric_statistics.json`, `backend/reports/deployment/feature_engineering/feature_units_and_ranges.json`, `backend/reports/deployment/model_validation/food_output_labels.json`, `backend/reports/deployment/ml_api_reference/prediction.py`
- **Android:** `AiPredictionModels.kt`, `AiPredictionApiService.kt`, `AiPredictionRepository.kt`, `AiPredictionViewModel.kt`, `AiPredictionScreens.kt`, `RetrofitClient.kt`, `AppNavigation.kt`, `SessionManager.kt`

> Note: `backend/deployments/model1_food/food_recommendation_model.joblib` was NOT loaded or executed, and no live `POST` prediction requests were sent.

---

## 2. Food Model 28-Feature Contract & Ordering

### Numeric Features (`17` / `28`)
`age`, `calculated_bmi`, `recorded_condition_count`, `condition_status_unknown`, `has_hypertension`, `has_type2_diabetes`, `has_high_cholesterol`, `has_prediabetes`, `has_anemia`, `has_obesity`, `has_lactose_intolerance`, `has_pcos`, `has_ibs`, `has_thyroid`, `has_gluten_intolerance`, `hour_sin`, `hour_cos`.
- **Preprocessing:** `SimpleImputer(strategy="median", add_indicator=True)`, **`17/17` median statistics verified** (`0` mismatches), `scaler_count = 0`.
- **Nullable Handling:** `recorded_condition_count` (and `has_*`) supported as nullable (`None` -> `np.nan` -> median `2.0`). `extract_condition_flags(None)` returns `recorded_condition_count = None` and `condition_status_unknown = 1`.
- **Ranges & Constraints:** `recorded_condition_count` in `[0, 11]` (integer), `condition_status_unknown` in `{0, 1}` (integer), `hour_sin` & `hour_cos` in `[-1, 1]`, `age` & `calculated_bmi > 0`, `has_*` in `{0, 1}`.

### Categorical Features (`11` / `28`) & Android-to-ML Mapping Gaps
Exact fitted vocabulary counts from `food_recommendation_categorical_values.json` (strictly enforced by `prediction.py` with HTTP `422` on unknown/case-mismatched values):

| # | Feature | Fitted Categories | Android / Survey Mapping Gap Identified |
|---|---|---|---|
| 1 | `gender` | `3` (`female`, `male`, `other`) | Android `HealthSurvey` uses Title Case (`Female`, `Male`, `Other`); requires exact lowercase mapping. |
| 2 | `activity_level` | `4` (`lightly_active`, `moderately_active`, `sedentary`, `very_active`) | Android `HealthSurvey` uses display labels (`Moderately Active`); requires snake_case mapping. |
| 3 | `fitness_goal` | `5` (`gain_muscle`, `general_health`, `lose_weight`, `maintain`, `manage_condition`) | Stored in `PatientPreference.fitness_goal`; requires enum/value alignment. |
| 4 | `dietary_restrictions` | `116` pipe-delimited tokens (e.g. `low_gi\|vegetarian`) | `feature_engineering.py` `build_food_features()` joins `DietSurvey.dietary_restrictions` with `", "` instead of `\|` and survey values are display labels (`Gluten-free` vs `no_gluten`). |
| 5 | `allergies` | `39` fitted tokens/combinations | Survey uses display labels (`Peanuts`) vs fitted lowercase/pipe tokens. |
| 6 | `cuisine_preferences` | `3,451` stringified Python dicts (`"{'bengali': 0.41, ...}"`) | `PatientPreference.cuisine_preferences` is `ARRAY(Text)` without numeric weights; cannot be mapped directly without a weighted preference format. |
| 7 | `dish_name` | `58` fitted dish strings | Requires candidate dish catalog selection. |
| 8 | `cuisine_type` | `12` fitted cuisine strings | Requires candidate dish catalog selection. |
| 9 | `context_time_of_day` | `17` stringified hour ints (e.g. `"12"`) | Requires interaction timestamp hour stringification. |
| 10 | `context_day` | `7` stringified weekday ints (`"0"`–`"6"`) | Requires weekday index stringification. |
| 11 | `context_season` | `8` fitted season strings (e.g. `"winter"`) | Requires season mapping. |

---

## 3. Missing Food-Specific Formulas & Validation Evidence
- `hour_sin` / `hour_cos` exact divisor (`24` vs active hours) and `calculated_bmi` rounding/clipping (`15.0..40.91` observed) are unverified in upstream `NutriRecIndia19M` generation scripts.
- `test_evaluation_completed: false`, `fresh_holdout_required: true`, `probability_calibrated: false`, `clinical_validation: false`.

---

## 4. Output Schema & Label Verification
- **Class `0`:** `not_ordered` (Not ordered)
- **Class `1`:** `ordered` (Ordered)
- **Meaning:** Predicts synthetic **food ordering behaviour**, **NOT** nutritional suitability, allergy safety, or medical appropriateness.
- **Reconstructed Cloud Output (`prediction.py`):** `status`, `model`, `prediction` (`0` or `1`), `input_feature_count` (`28`), `mode` (`"RESEARCH_ONLY"`), `clinical_use_allowed` (`false`), `patient_consumption_allowed` (`false`), `class_probabilities` (`{"0": float, "1": float}`), `interpretation` (`"Synthetic food ordering prediction. Not nutritional suitability."`).

---

## 5. Readiness Assessment & Remaining Blockers
- **Technical Contract & Validation Readiness:** **READY** (all 28 features, validation rules, `FoodPredictionResult` schema/parser, and Android UI/mock support are prepared).
- **Remaining Blockers for Live Patient/Research Use:**
  1. Android-to-ML value normalization for `dietary_restrictions` (`\|`-joined tokens), `allergies`, `cuisine_preferences` (weighted dict format), `gender`, `activity_level`, and candidate dish catalog UI.
  2. External Render `research_predictions_enabled` is `false` (no live HTTP `200` response verified yet).
  3. `test_evaluation_completed: false`, `probability_calibrated: false`, `clinical_validation: false`.
