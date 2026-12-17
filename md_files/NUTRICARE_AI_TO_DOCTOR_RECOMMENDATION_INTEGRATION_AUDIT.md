# NutriCare AI – AI-to-Doctor Recommendation Integration Audit

**Status:** AUDIT COMPLETE (Read-only inspection; no model artifacts modified, `ML_RESEARCH_INFERENCE_ENABLED=false` preserved, doctor/patient recommendation workflows unchanged)

---

## 1. Executive Summary

The intended workflow (`Patient surveys → AI model output → Doctor reviews AI output → Doctor independently authors recommendation → Patient receives recommendation`) is **partially implemented** today:

1. **Doctor-authored recommendations (Part V8) and Patient-facing delivery (Part V9)** are fully implemented and verified.
2. **The trained Food Recommendation model is a binary candidate-dish ordering classifier, NOT a food-name or meal-plan generator.** It requires a specific `(dish_name, cuisine_type)` pair as **input** and predicts whether a synthetic user would order that dish (`0 = not_ordered`, `1 = ordered`).
3. **Section 8 of `DoctorPatientDetailsScreen.kt` currently shows empty AI results** because:
   - Live inference is disabled by policy (`ML_RESEARCH_INFERENCE_ENABLED=false`),
   - Both the backend (`ai_prediction.py`) and external Render ML service (`prediction.py`) enforce `synthetic_data=true` and reject real patient survey data (`HTTP 422`),
   - `cuisine_preferences` in the trained `OneHotEncoder` expects 3,451 exact stringified weighted dictionaries (e.g., `"{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}"`), which cannot be derived without fabricating weights from `PatientPreference.cuisine_preferences` (`ARRAY(String)`), and
   - Even when `ai_predictions` rows exist, `FoodPredictionHistoryItem` does not yet expose `dish_name` / `cuisine_type` from `AiPrediction.input_snapshot`.

---

## 2. Actual Trained Food Recommendation Model Contract

Inspected `backend/reports/deployment/preprocessing/food_preprocessing.json`, `backend/reports/deployment/complete_categorical_values.json`, `backend/reports/deployment/ml_api_reference/prediction.py`, and `backend/reports/deployment/training_evidence/43_food_prediction_test.py`:

- **Model Type:** `sklearn.pipeline.Pipeline` (`preprocessor` `ColumnTransformer` + `classifier` `LGBMClassifier`).
- **Does it generate food names or classify supplied foods?**
  - **It classifies a single supplied `(dish_name, cuisine_type)` candidate per request.** It does **not** generate food names, recipes, or multi-meal plans.
  - Evaluating multiple candidate dishes requires iterating over verified `(dish_name, cuisine_type)` pairs from the 58 fitted `dish_name` and 12 fitted `cuisine_type` categories.
- **Exact Prediction Response (`prediction.py` lines 366–429):**
  ```json
  {
    "status": "SUCCESS",
    "model": "food_recommendation",
    "prediction": 1,
    "input_feature_count": 28,
    "mode": "RESEARCH_ONLY",
    "clinical_use_allowed": false,
    "patient_consumption_allowed": false,
    "class_probabilities": {
      "0": 0.25,
      "1": 0.75
    },
    "interpretation": "Synthetic food ordering prediction. Not nutritional suitability."
  }
  ```
- **Class Meanings (`ai_prediction.py` lines 121–124 & `prediction.py`):**
  - **Class `0` (`not_ordered`):** Model predicts the user would *not* order the supplied candidate dish in the given context.
  - **Class `1` (`ordered`):** Model predicts the user *would* order the supplied candidate dish in the given context.
- **Probabilities:** Returns uncalibrated `predict_proba` values in `class_probabilities` (`"0"` and `"1"`).

### 2.1 The 28 Required Input Features

| Category | Count | Exact Feature Names |
|---|---|---|
| **Numeric (`median` imputer)** | 17 | `age`, `calculated_bmi`, `recorded_condition_count` (nullable), `condition_status_unknown`, `has_hypertension`, `has_type2_diabetes`, `has_high_cholesterol`, `has_prediabetes`, `has_anemia`, `has_obesity`, `has_lactose_intolerance`, `has_pcos`, `has_ibs`, `has_thyroid`, `has_gluten_intolerance`, `hour_sin`, `hour_cos` |
| **Categorical (`OneHotEncoder`, `handle_unknown="ignore"` in sklearn, strict vocabulary check in `prediction.py`)** | 11 | `gender`, `activity_level`, `fitness_goal`, `dietary_restrictions` (116 combos), `allergies` (39 combos), `cuisine_preferences` (3,451 weighted dict strings), `dish_name` (58 dishes), `cuisine_type` (12 cuisines), `context_time_of_day` (`"7"`..`"23"`), `context_day` (`"0"`..`"6"`), `context_season` |

### 2.2 Feature Availability Audit

| Source | Features Covered | Gaps / Mapping Notes |
|---|---|---|
| `HealthSurvey` | `age`, `gender`, `height_cm` + `weight_kg` -> `calculated_bmi`, `activity_level`, `diagnosed_conditions` -> 11 `has_*` + `recorded_condition_count` + `condition_status_unknown` | Available when patient completes Health Survey. |
| `DietSurvey` | `food_preference` + `dietary_restrictions` -> `dietary_restrictions`; `allergies` -> `allergies` | Combination must exist in the 116 / 39 fitted pipe-delimited vocabularies (`food_feature_mapper.py`). |
| `PatientPreference` | `fitness_goal` | `cuisine_preferences` is `ARRAY(String)`, **not** a weighted dict matching the 3,451 fitted dict strings. |
| Candidate & Context (Not in Surveys) | None | `dish_name`, `cuisine_type`, `context_time_of_day` (`hour_sin`/`hour_cos`), `context_day`, `context_season` must be supplied per candidate evaluation. |

---

## 3. Why AI Results Are Currently Empty in Section 8

Inspection of `backend/app/routers/ai_prediction.py`, `backend/app/routers/doctor.py`, `backend/app/services/food_feature_mapper.py`, and `DoctorPatientDetailsScreen.kt` identified four causes:

1. **Inference Flag Disabled (`ML_RESEARCH_INFERENCE_ENABLED=false`):** `_enforce_research_safety()` in `ai_prediction.py` blocks all prediction calls with `HTTP 503`.
2. **Real Patient Data Blocked (`synthetic_data=true` Gate):** Both `prediction.py` (`verify_research_mode`) and `ai_prediction.py` (`_run_research_prediction` lines 165–210) reject real patient survey data with `HTTP 422`. Consequently, completing patient surveys never creates `AiPrediction` records in PostgreSQL.
3. **`cuisine_preferences` Vocabulary Mismatch:** `food_feature_mapper.py` (`map_cuisine_preferences`) strictly rejects unweighted lists and requires an exact weighted dict string from the 3,451 fitted categories.
4. **Missing Candidate Dish Display in History Schema:** `DoctorPatientDetailsScreen.kt` Section 8 already calls `GET /api/doctors/patients/{patient_id}/ai-research/food-predictions` and renders loading, error+retry, empty state, warning banner (`"AI RESEARCH OUTPUT – NOT A MEDICAL RECOMMENDATION"`), class, probability, and timestamp—but `FoodPredictionHistoryItem` (`backend/app/schemas/ai_prediction.py` and `AiPredictionModels.kt`) does not currently project `dish_name` or `cuisine_type` from `AiPrediction.input_snapshot`.

---

## 4. Safe Integration Assessment & Blockers

### Can model inference be safely integrated for real patient clinical use today?
**No — not without ML-team / governance changes**, for three reasons:
1. **Clinical Safety & Policy Blocker:** The deployed Render ML server runs in `RESEARCH_ONLY` mode (`clinical_use_allowed=false`, `patient_consumption_allowed=false`, `synthetic_data=true` enforced). The Food model predicts **synthetic ordering likelihood**, not nutritional or medical suitability.
2. **Feature Contract Blocker:** `cuisine_preferences` requires weighted cuisine scores matching 3,451 exact training strings rather than unweighted `PatientPreference.cuisine_preferences`.
3. **Architecture Clarification:** Because the model is a candidate-dish classifier rather than a meal generator, any future authorized integration must evaluate a curated list of verified `(dish_name, cuisine_type)` candidates (e.g., top-N ordering likelihoods for research review), never auto-generating a clinical meal plan.

---

## 5. Required Changes for the Intended Workflow (Without Breaking Safety)

### A. Non-Breaking Improvements Possible Under Current Safety Rules
1. **Expose Candidate Dish Metadata in Research History:**
   - Add optional `dish_name: Optional[str] = None` and `cuisine_type: Optional[str] = None` to `FoodPredictionHistoryItem` (populated from `row.input_snapshot.get("dish_name")` and `row.input_snapshot.get("cuisine_type")` in `doctor.py` and `ai_prediction.py`) and mirror in Android `FoodPredictionHistoryItem`.
   - Update `DoctorPatientDetailsScreen.kt` Section 8 to render `dish_name` and `cuisine_type` when present on stored research prediction records.
2. **Keep Section 8 & Section 9 Strictly Separate:**
   - Section 8 remains read-only `"AI RESEARCH OUTPUT – NOT A MEDICAL RECOMMENDATION"` with zero approval/copy buttons.
   - Section 9 (`Create Recommendation` -> `DoctorRecommendationEditorScreen`) remains the independent doctor-authored clinical plan workflow.

### B. Future ML/Backend Changes Required Before Live Patient Research Evaluation
1. **ML Team:** Provide a non-synthetic research/clinical endpoint or documented `cuisine_preferences` aggregation rule (or retrain without stringified weighted-dict encoding) and confirm clinical validation before `clinical_use_allowed` is ever enabled.
2. **Candidate Scoring Orchestrator:** Evaluate a verified subset of `(dish_name, cuisine_type)` candidates using `food_feature_mapper.py`, store results in `ai_predictions` with `input_snapshot`, and display ranked research-only ordering scores in Section 8 for the doctor to review prior to authoring Section 9.
