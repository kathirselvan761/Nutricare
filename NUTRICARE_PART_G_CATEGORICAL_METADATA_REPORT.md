# NutriCare AI – Part G: Categorical Metadata Integration Audit Report

**Project:** `C:\Mini_project\Nutricare`  
**Metadata Source:** [complete_categorical_values.json](file:///C:/Mini_project/Nutricare/backend/complete_categorical_values.json) (`NutriCare AI` API v1.1.0, `source: "Actual fitted Joblib encoder.categories_"`, `manual_one_hot_encoding_required: false`)  
**Audit Date:** 2026-12-14  
**Safety Status:** `ML_RESEARCH_INFERENCE_ENABLED=false` (unchanged; no live prediction calls made)

---

## 1. Categories Extracted for Each Model

`complete_categorical_values.json` contains **3 models**, **12 categorical features**, **3,723 fitted category entries**, **0 duplicates**, and **0 empty/blank values**. Every categorical feature uses `OneHotEncoder`, `dtype: "object"`, `handle_unknown: "ignore"`, and `verification_status: "PASS"`.

### A. `food_recommendation` (11 Categorical Features, 3,720 Entries)

| Feature | Count | Exact Fitted Casing / Format | Sample / Complete Values |
| :--- | :---: | :--- | :--- |
| `gender` | 3 | lowercase | `['female', 'male', 'other']` |
| `activity_level` | 4 | lowercase snake_case | `['lightly_active', 'moderately_active', 'sedentary', 'very_active']` |
| `fitness_goal` | 5 | lowercase snake_case | `['gain_muscle', 'general_health', 'lose_weight', 'maintain', 'manage_condition']` |
| `dietary_restrictions` | 116 | lowercase pipe-delimited (`\|`) | `'halal'`, `'low_sodium'`, `'no_gluten'`, `'no_dairy\|vegetarian'`, `'low_gi\|no_gluten\|no_dairy'`, ... |
| `allergies` | 39 | lowercase pipe-delimited (`\|`) | `'eggs'`, `'eggs\|milk'`, `'fish\|gluten'`, `'gluten\|mustard'`, ... |
| `cuisine_preferences` | 3,451 | stringified Python dict of weights | `"{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}"`, ... |
| `dish_name` | 58 | lowercase dish names | `'aloo gobi'`, `'butter chicken'`, `'dosa'`, `'idli'`, `'khichdi'`, `'palak paneer'`, `'poha'`, ... |
| `cuisine_type` | 12 | lowercase snake_case | `['ambiguous', 'bengali', 'beverage', 'biryani', 'dessert', 'gujarati', 'maharashtrian', 'north_indian', 'rajasthani', 'south_indian', 'staple', 'street_food']` |
| `context_time_of_day` | 17 | stringified hour (`"7"`–`"23"`) | `['10', '11', '12', '13', '14', '15', '16', '17', '18', '19', '20', '21', '22', '23', '7', '8', '9']` |
| `context_day` | 7 | stringified day index (`"0"`–`"6"`) | `['0', '1', '2', '3', '4', '5', '6']` |
| `context_season` | 8 | lowercase snake_case | `['autumn', 'monsoon', 'monsoon_end', 'monsoon_onset', 'summer', 'summer_onset', 'winter', 'winter_onset']` |

### B. `dietary_compliance` (0 Categorical Features)
- All 8 features are numeric/calendar metrics.

### C. `health_trend` (1 Categorical Feature, 3 Entries)
- `health_trend`: `['declining', 'improving', 'stable']` (lowercase, `handle_unknown: "ignore"`).

---

## 2. Backend Comparison Results

Compared `complete_categorical_values.json` against [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py), [ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/app/routers/ai_prediction.py), [health_survey.py](file:///C:/Mini_project/Nutricare/backend/app/schemas/health_survey.py), [diet_survey.py](file:///C:/Mini_project/Nutricare/backend/app/schemas/diet_survey.py), and [user.py](file:///C:/Mini_project/Nutricare/backend/app/models/user.py):

- **Manual One-Hot Encoding:** Not performed (`manual_one_hot_encoding_required: false`). Original categorical strings are preserved.
- **Metadata-Driven Validation Added:** [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py) now loads `complete_categorical_values.json` dynamically via `load_categorical_metadata()` (no hardcoded incomplete category lists).
- **Input Handling Behavior:**
  - Exact fitted values → accepted and preserved verbatim.
  - Invalid types (e.g., `list`, `int`, `bool`, blank strings) or missing keys → rejected (`422`).
  - Case-sensitive mismatches (e.g., `"Female"` vs `"female"`, `"Improving"` vs `"improving"`) → rejected (`422`) without silently rewriting.
  - Genuine unknown strings (e.g., `"mediterranean"` for `cuisine_type`) → allowed (`200`) and preserved verbatim, matching `handle_unknown="ignore"`.

---

## 3. Missing Patient Input Fields & Context Gaps

- **Additional patient profile/preference inputs missing from current schemas:** `fitness_goal`, `cuisine_preferences`.
- **Candidate dish & context inputs missing from current schemas:** `dish_name`, `cuisine_type`, `context_time_of_day`, `context_day`, `context_season`.
- **Health trend baseline label missing from current schemas:** `health_trend` (requires historical snapshot / external scoring).

---

## 4. Invalid or Mismatched Values Found in Current Survey Conventions

| Feature | Current Survey / Android Format | Fitted ML Category Format | Issue |
| :--- | :--- | :--- | :--- |
| `gender` | `"Female"`, `"Male"` (Title Case) | `'female'`, `'male'`, `'other'` | Case mismatch (`OneHotEncoder` would ignore) |
| `activity_level` | `"Moderately Active"` (Title Case + space) | `'lightly_active'`, `'moderately_active'`, `'sedentary'`, `'very_active'` | Case + delimiter mismatch |
| `dietary_restrictions` | `["Gluten-free"]` joined with `", "` in `build_food_features()` | Pipe-delimited sorted tokens e.g. `'no_gluten'`, `'halal\|low_sodium'` | Token name + delimiter mismatch |
| `allergies` | `["Peanuts"]` joined with `", "` in `build_food_features()` | Pipe-delimited lowercase tokens e.g. `'eggs\|milk'` (`'peanuts'` not in fitted 39 entries) | Token name + delimiter mismatch |
| `cuisine_preferences` | Not collected; expected dict string | `"{'bengali': 0.41, ...}"` | Serialization format requires confirmation |
| `context_time_of_day` | Meal names (e.g. `"Lunch"`) | Hour strings `'7'`–`'23'` | Semantic/format mismatch |
| `context_day` | Weekday names (e.g. `"Monday"`) | Day index strings `'0'`–`'6'` | Semantic/format mismatch |

---

## 5. Recommended Changes

1. **Completed in this audit:** Replaced hardcoded categorical string checks in [feature_engineering.py](file:///C:/Mini_project/Nutricare/backend/app/services/feature_engineering.py) with dynamic `complete_categorical_values.json` validation that preserves original strings, blocks case-sensitive mismatches (`422`), rejects invalid types/missing fields (`422`), and respects `handle_unknown="ignore"`.
2. **Future real-patient mapping (after historical tables & formulas are approved):** Add explicit, deterministic mapping tables in `feature_engineering.py` to translate `HealthSurvey`/`DietSurvey` UI labels (e.g., `"Gluten-free"` → `"no_gluten"`, `"Moderately Active"` → `"moderately_active"`) and pipe-join sorted tokens without mutating stored survey records.

---

## 6. Tests & Results

Expanded [test_ai_prediction.py](file:///C:/Mini_project/Nutricare/backend/tests/test_ai_prediction.py) (`test_categorical_metadata_validation_casing_unknowns_and_types`) and ran `.\venv\Scripts\python.exe -m pytest -v` in `C:\Mini_project\Nutricare\backend`:
- **85 passed, 0 failed** (1 unrelated Starlette `BlockingPortal` deprecation warning), verifying:
  - Valid fitted categorical inputs (`200`)
  - Invalid categorical types (`422`)
  - Missing required categories (`422`)
  - Case-sensitive mismatches (`422`, not silently rewritten)
  - Unknown categories (`200`, preserved verbatim per `handle_unknown="ignore"`)
  - Existing patient ownership (`401`/`403`) and safety gating (`503`)

---

## 7. Remaining Metadata Blockers

1. **Numeric `SimpleImputer` strategies/statistics & valid numeric ranges** (still in ML training repo).
2. **`cuisine_preferences` stringified-dict construction rule** (exact keys, rounding, and ordering).
3. **Target class label meanings** for `food_recommendation` (`[0, 1]`), `health_trend` (`[0, 1, 2]`), and `dietary_compliance` output range.
4. **Exact `200` JSON response schemas** for `/predict/food`, `/predict/compliance`, `/predict/health`, and `/predict/all`.
