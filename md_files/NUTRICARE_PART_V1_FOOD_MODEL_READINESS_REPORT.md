# NutriCare AI – Part V1: Food Recommendation Model Readiness Report

## 1. Model Identity & Scope
- **Model:** `food_recommendation` (`optimized_lightgbm`, `LGBMClassifier` inside `Pipeline` with `ColumnTransformer`)
- **Artifact:** `backend/deployments/model1_food/food_recommendation_model.joblib` (unchanged, not executed)
- **Metadata:** `backend/deployments/model1_food/model_metadata.json`
- **Task:** Synthetic food ordering preference ranking (`target: ordered`)
- **Output Interpretation:**
  - **Class `0`:** `not_ordered` (Not ordered)
  - **Class `1`:** `ordered` (Ordered)
  - **CRITICAL:** This model predicts **food ordering behaviour**, **NOT** nutritional suitability or medical advice.

---

## 2. 28-Feature Contract Verification

### Numeric Features (`17` / `28`)
`age`, `calculated_bmi`, `recorded_condition_count`, `condition_status_unknown`, `has_hypertension`, `has_type2_diabetes`, `has_high_cholesterol`, `has_prediabetes`, `has_anemia`, `has_obesity`, `has_lactose_intolerance`, `has_pcos`, `has_ibs`, `has_thyroid`, `has_gluten_intolerance`, `hour_sin`, `hour_cos`.
- **Preprocessing:** `SimpleImputer(strategy="median", add_indicator=True)`, `17/17` median statistics verified (`0` mismatches), `scaler_count = 0`.
- **Nullability:** `recorded_condition_count` (and `has_*`) supported as nullable (`None` -> `np.nan` -> median `2.0`).
- **Ranges & Constraints:** `recorded_condition_count` in `[0, 11]` (integer), `condition_status_unknown` in `{0, 1}` (integer), `hour_sin` & `hour_cos` in `[-1, 1]`, `age` & `calculated_bmi > 0`, `has_*` in `{0, 1}`.

### Categorical Features (`11` / `28`)
`gender`, `activity_level`, `fitness_goal`, `dietary_restrictions`, `allergies`, `cuisine_preferences`, `dish_name`, `cuisine_type`, `context_time_of_day`, `context_day`, `context_season`.
- **Validation:** Exact fitted category strings from `complete_categorical_values.json` enforced strictly (case-sensitive + HTTP `422` on unknown categories, matching `prediction.py`).

---

## 3. Output Schema & Metrics
- **Training / Validation Rows:** `209,403` / `45,347` (class distribution: `0`: `92.57%`, `1`: `7.43%`).
- **Validation Average Precision:** `0.089874` vs baseline `0.074492` (`outperformed_baseline: true`).
- **Reconstructed Cloud Output (`prediction.py`):** `status`, `model`, `prediction` (`0` or `1`), `input_feature_count` (`28`), `mode` (`"RESEARCH_ONLY"`), `clinical_use_allowed` (`false`), `patient_consumption_allowed` (`false`), `class_probabilities` (`{"0": float, "1": float}`), `interpretation` (`"Synthetic food ordering prediction. Not nutritional suitability."`).

---

## 4. Food-Specific Gaps & Distinctions
- **Completed Integration Preparation:** All 28 features, validation rules, typed backend/Android models (`FoodPredictionResult`), response persistence (`AiPrediction`), and non-clinical UI copy are prepared.
- **Mock Testing:** Verified via mocked FastAPI `MLClient` and Android `MockWebServer` tests.
- **Actual Cloud Inference:** **NOT EXECUTED** (`ML_RESEARCH_INFERENCE_ENABLED=false`; Render `research_predictions_enabled=false`).
- **Research Authorization:** **PENDING** (awaiting explicit authorization to test `/predict/food` with synthetic payloads).
- **Clinical Approval:** **NOT APPROVED** (`clinical_validation: false`, `probability_calibrated: false`, `test_evaluation_completed: false`, `fresh_holdout_required: true`, `deployment_ready: false`).
